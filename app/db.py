"""SQLite storage for producers' products and visitor activity counters."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    producer TEXT NOT NULL,
    source_text TEXT,
    name_en TEXT, name_ar TEXT,
    description_en TEXT, description_ar TEXT,
    price_aed REAL,
    unit TEXT,
    category TEXT NOT NULL,
    photo TEXT,
    status TEXT NOT NULL,
    views INTEGER DEFAULT 0,
    scans INTEGER DEFAULT 0,
    order_clicks INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sellers (
    contact TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    shop TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
);
CREATE TABLE IF NOT EXISTS accounts (
    contact TEXT PRIMARY KEY,
    pw_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    shop TEXT,
    created_at TEXT NOT NULL,
    failed INTEGER NOT NULL DEFAULT 0,
    locked_until REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS resets (
    contact TEXT PRIMARY KEY,
    code_hash TEXT NOT NULL,
    expires_at REAL NOT NULL,
    tries INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    contact TEXT NOT NULL,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    reason TEXT NOT NULL,
    reporter TEXT NOT NULL,
    created_at TEXT NOT NULL,
    open INTEGER NOT NULL DEFAULT 1,
    UNIQUE (product_id, reporter)
);
"""

FIELDS = ("name_en", "name_ar", "description_en", "description_ar", "price_aed",
          "unit", "category")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    path = os.getenv("DATABASE_PATH", "data/souq.db")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        # added for the installable app: seller's WhatsApp number, and extra photos (JSON list)
        for column in ("contact TEXT", "photos TEXT", "shop TEXT", "story TEXT", "tip_ar TEXT",
                       "tip_en TEXT", "avail TEXT", "shop_en TEXT"):
            try:
                conn.execute(f"ALTER TABLE products ADD COLUMN {column}")
            except sqlite3.OperationalError:
                pass
        try:
            conn.execute("ALTER TABLE accounts ADD COLUMN name TEXT")   # seller's own name, from sign up
        except sqlite3.OperationalError:
            pass
        yield conn
        conn.commit()
    finally:
        conn.close()


def create_draft(producer: str, text: str, listing: dict) -> int:
    with connect() as c:
        cur = c.execute(
            f"INSERT INTO products (created_at, producer, source_text, {', '.join(FIELDS)},"
            " status) VALUES (?,?,?,?,?,?,?,?,?,?, 'draft')",
            (now(), producer, text, *[listing[f] for f in FIELDS]))
        return cur.lastrowid


def update_draft(product_id: int, text: str, listing: dict) -> None:
    sets = ", ".join(f"{f}=?" for f in FIELDS)
    with connect() as c:
        c.execute(f"UPDATE products SET source_text=?, {sets} WHERE id=?",
                  (text, *[listing[f] for f in FIELDS], product_id))


def set_photo(product_id: int, photo: str) -> None:
    with connect() as c:
        c.execute("UPDATE products SET photo=? WHERE id=?", (photo, product_id))


def set_photos(product_id: int, photos: list[str]) -> None:
    """First photo is the main one; all of them are shown on the product page."""
    with connect() as c:
        c.execute("UPDATE products SET photo=?, photos=? WHERE id=?",
                  (photos[0] if photos else None, json.dumps(photos), product_id))


def photo_list(p) -> list[str]:
    try:
        photos = json.loads(p["photos"] or "[]") if "photos" in p.keys() else []
    except (TypeError, ValueError):
        photos = []
    if not photos and p["photo"]:
        photos = [p["photo"]]
    return [x for x in photos if isinstance(x, str)]


def latest_draft(producer: str):
    with connect() as c:
        return c.execute("SELECT * FROM products WHERE producer=? AND status='draft'"
                         " ORDER BY id DESC LIMIT 1", (producer,)).fetchone()


def set_status(product_id: int, status: str, producer: str | None = None) -> bool:
    query, args = "UPDATE products SET status=? WHERE id=?", [status, product_id]
    if producer:
        query += " AND producer=?"
        args.append(producer)
    with connect() as c:
        return c.execute(query, args).rowcount == 1


def get(product_id: int):
    with connect() as c:
        return c.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()


def producer_products(producer: str, waiting: bool = False) -> list:
    """A seller's live products; with waiting=True also those awaiting approval or review."""
    states = "('live','pending','review')" if waiting else "('live')"
    with connect() as c:
        return c.execute(f"SELECT * FROM products WHERE producer=? AND status IN {states}"
                         " ORDER BY id", (producer,)).fetchall()


def live_products(category: str | None = None) -> list:
    query, args = "SELECT * FROM products WHERE status='live'", []
    if category:
        query += " AND category=?"
        args.append(category)
    with connect() as c:
        return c.execute(query + " ORDER BY id DESC", args).fetchall()


def bump(product_id: int, column: str) -> None:
    if column not in ("views", "scans", "order_clicks"):
        raise ValueError(column)
    with connect() as c:
        c.execute(f"UPDATE products SET {column}={column}+1 WHERE id=?", (product_id,))


def stats() -> dict:
    with connect() as c:
        row = c.execute(
            "SELECT COUNT(*) products, COUNT(DISTINCT producer) producers,"
            " COALESCE(SUM(views),0) views, COALESCE(SUM(scans),0) scans,"
            " COALESCE(SUM(order_clicks),0) order_clicks FROM products"
            " WHERE status='live'").fetchone()
    return dict(row)


def seller_id(seller_key: str) -> str:
    """Web sellers are identified by a secret key kept on their phone, stored hashed."""
    import hashlib
    salt = os.getenv("SELLER_SALT", "dhafra-souq")
    return "seller:" + hashlib.sha256(f"{salt}:{seller_key}".encode()).hexdigest()[:24]


def publish(product_id: int, producer: str, fields: dict, contact: str, shop: str = "",
            status: str = "live") -> bool:
    sets = ", ".join(f"{f}=?" for f in FIELDS)
    with connect() as c:
        cur = c.execute(
            f"UPDATE products SET {sets}, contact=?, shop=?, status=? WHERE id=? AND producer=?"
            " AND status IN ('draft','live','pending')",
            (*[fields[f] for f in FIELDS], contact, shop or None, status, product_id, producer))
        return cur.rowcount == 1


EXTRAS = ("story", "tip_ar", "tip_en", "avail", "shop_en")
AVAIL = ("pickup", "delivery", "both")


def set_extras(product_id: int, values: dict) -> None:
    """Story of the farm/family, a quick usage tip, and when it can be ordered."""
    keys = [k for k in EXTRAS if k in values]
    if not keys:
        return
    with connect() as c:
        c.execute(f"UPDATE products SET {', '.join(f'{k}=?' for k in keys)} WHERE id=?",
                  (*[values[k] for k in keys], product_id))


def avail_of(p) -> str:
    value = p["avail"] if "avail" in p.keys() else None
    return value if value in AVAIL else "pickup"   # older rows said "festival"


def price_hint(category: str, exclude_id: int | None = None) -> dict:
    """Real prices of similar live products in the souq (facts, not advice)."""
    with connect() as c:
        rows = c.execute("SELECT price_aed FROM products WHERE status='live' AND category=? "
                         "AND price_aed IS NOT NULL AND id != ?", (category, exclude_id or -1)).fetchall()
    prices = sorted(r["price_aed"] for r in rows)
    if len(prices) < 2:
        return {"count": len(prices)}
    mid = len(prices) // 2
    median = prices[mid] if len(prices) % 2 else (prices[mid - 1] + prices[mid]) / 2
    clean = lambda v: int(v) if float(v).is_integer() else round(v, 1)
    return {"count": len(prices), "min": clean(prices[0]), "median": clean(median), "max": clean(prices[-1])}


def seller_slug(producer: str) -> str:
    """Public id for a seller's profile page; does not reveal their key or number."""
    import hashlib
    return hashlib.sha256(f"profile:{producer}".encode()).hexdigest()[:12]


def seller_products(slug: str) -> list:
    return [p for p in live_products() if seller_slug(p["producer"]) == slug]


# ---- Trust & safety: seller approval, blocking and buyer reports -------------------------

SELLER_STATES = ("pending", "approved", "blocked")
REPORT_REASONS = ("scam", "wrong", "not_owner", "offensive")
REPORTS_TO_HIDE = 3


def seller_status(contact: str):
    with connect() as c:
        row = c.execute("SELECT status FROM sellers WHERE contact=?", (contact,)).fetchone()
    return row["status"] if row else None


def note_seller(contact: str, shop: str = "") -> str:
    """Remember a new seller as pending; returns the seller's current status."""
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO sellers (contact, status, shop, created_at) VALUES (?,?,?,?)",
                  (contact, "pending", shop or None, now()))
        if shop:
            c.execute("UPDATE sellers SET shop=? WHERE contact=?", (shop, contact))
        return c.execute("SELECT status FROM sellers WHERE contact=?", (contact,)).fetchone()["status"]


def decide_seller(contact: str, status: str) -> int:
    """Approve (pending products go live) or block (their products are taken down)."""
    if status not in SELLER_STATES:
        raise ValueError(status)
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO sellers (contact, status, created_at) VALUES (?,?,?)",
                  (contact, status, now()))
        c.execute("UPDATE sellers SET status=?, decided_at=? WHERE contact=?", (status, now(), contact))
        if status == "approved":
            return c.execute("UPDATE products SET status='live' WHERE contact=? AND status IN ('pending','blocked')",
                             (contact,)).rowcount
        if status == "blocked":
            return c.execute("UPDATE products SET status='blocked' WHERE contact=? AND status IN ('live','pending','review')",
                             (contact,)).rowcount
        return 0


def sellers(status: str | None = None) -> list:
    query = ("SELECT s.*, (SELECT COUNT(*) FROM products p WHERE p.contact=s.contact AND p.status='live') live,"
             " (SELECT COUNT(*) FROM products p WHERE p.contact=s.contact AND p.status='pending') waiting,"
             " (SELECT COUNT(*) FROM accounts a WHERE a.contact=s.contact) account,"
             " (SELECT a.name FROM accounts a WHERE a.contact=s.contact) name"
             " FROM sellers s")
    args = []
    if status:
        query += " WHERE s.status=?"
        args.append(status)
    with connect() as c:
        return c.execute(query + " ORDER BY s.created_at DESC", args).fetchall()


def products_with_status(*statuses: str) -> list:
    marks = ",".join("?" * len(statuses))
    with connect() as c:
        return c.execute(f"SELECT * FROM products WHERE status IN ({marks}) ORDER BY id DESC", statuses).fetchall()


def add_report(product_id: int, reason: str, reporter: str) -> dict:
    """One report per person per product. Enough reports take the product down for review."""
    with connect() as c:
        added = c.execute("INSERT OR IGNORE INTO reports (product_id, reason, reporter, created_at) VALUES (?,?,?,?)",
                          (product_id, reason, reporter, now())).rowcount == 1
        count = c.execute("SELECT COUNT(*) n FROM reports WHERE product_id=? AND open=1", (product_id,)).fetchone()["n"]
        hidden = False
        if count >= REPORTS_TO_HIDE:
            hidden = c.execute("UPDATE products SET status='review' WHERE id=? AND status='live'",
                               (product_id,)).rowcount == 1
    return {"added": added, "count": count, "hidden": hidden}


def reported_products() -> list:
    with connect() as c:
        return c.execute(
            "SELECT p.*, COUNT(r.id) reports, GROUP_CONCAT(r.reason) reasons FROM reports r"
            " JOIN products p ON p.id=r.product_id WHERE r.open=1 GROUP BY p.id ORDER BY reports DESC").fetchall()


def close_reports(product_id: int, restore: bool) -> None:
    with connect() as c:
        c.execute("UPDATE reports SET open=0 WHERE product_id=?", (product_id,))
        c.execute("UPDATE products SET status=? WHERE id=? AND status IN ('review','live')",
                  ("live" if restore else "hidden", product_id))


# ---- Seller accounts: phone number + password, sessions by cookie -----------------------

import hashlib as _hl
import hmac as _hmac
import secrets as _secrets
import time as _time

SESSION_DAYS = 30
MAX_FAILS = 5
LOCK_SECONDS = 15 * 60


def _hash_pw(password: str, salt: str) -> str:
    return _hl.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32).hex()


def _token_hash(token: str) -> str:
    return _hl.sha256(token.encode()).hexdigest()


def account(contact: str):
    with connect() as c:
        return c.execute("SELECT contact, name, shop, created_at FROM accounts WHERE contact=?", (contact,)).fetchone()


def create_account(contact: str, password: str, shop: str = "", name: str = "") -> bool:
    salt = _secrets.token_hex(16)
    with connect() as c:
        return c.execute("INSERT OR IGNORE INTO accounts (contact, pw_hash, salt, shop, name, created_at) VALUES (?,?,?,?,?,?)",
                         (contact, _hash_pw(password, salt), salt, shop or None, name or None, now())).rowcount == 1


def check_password(contact: str, password: str) -> str:
    """'ok', 'wrong' or 'locked'. Five wrong tries lock the account for 15 minutes."""
    with connect() as c:
        row = c.execute("SELECT * FROM accounts WHERE contact=?", (contact,)).fetchone()
        if row is None:
            _hash_pw(password, "00" * 16)          # same work either way, so timing reveals nothing
            return "wrong"
        if row["locked_until"] > _time.time():
            return "locked"
        if _hmac.compare_digest(_hash_pw(password, row["salt"]), row["pw_hash"]):
            c.execute("UPDATE accounts SET failed=0, locked_until=0 WHERE contact=?", (contact,))
            return "ok"
        failed = row["failed"] + 1
        lock = _time.time() + LOCK_SECONDS if failed >= MAX_FAILS else 0
        c.execute("UPDATE accounts SET failed=?, locked_until=? WHERE contact=?",
                  (0 if lock else failed, lock, contact))
        return "locked" if lock else "wrong"


def set_password(contact: str, password: str) -> bool:
    salt = _secrets.token_hex(16)
    with connect() as c:
        changed = c.execute("UPDATE accounts SET pw_hash=?, salt=?, failed=0, locked_until=0 WHERE contact=?",
                            (_hash_pw(password, salt), salt, contact)).rowcount == 1
        c.execute("UPDATE sessions SET expires_at=0 WHERE contact=?", (contact,))   # sign out everywhere
        return changed


# The sign-in cookie is signed, so a seller stays signed in when the free server restarts with an
# empty database (Render's free plan keeps no disk). A row in `sessions` is still kept, for sign-out.
_SECRET = None


def _session_secret() -> bytes:
    global _SECRET
    if _SECRET is None:
        base = os.getenv("SESSION_SECRET") or (("souq-session:" + os.getenv("OPENAI_API_KEY", "")) if os.getenv("OPENAI_API_KEY") else "")
        _SECRET = _hl.sha256(base.encode()).digest() if base else _secrets.token_bytes(32)
    return _SECRET


def _sign(payload: str) -> str:
    return _hmac.new(_session_secret(), payload.encode(), _hl.sha256).hexdigest()[:32]


def new_session(contact: str) -> str:
    exp = int(_time.time() + SESSION_DAYS * 86400)
    payload = f"{contact}|{exp}|{_secrets.token_hex(6)}"
    token = "v1." + _b64e(payload) + "." + _sign(payload)
    with connect() as c:
        c.execute("DELETE FROM sessions WHERE expires_at < ? AND expires_at > 0", (_time.time(),))
        c.execute("INSERT INTO sessions (token_hash, contact, expires_at) VALUES (?,?,?)",
                  (_token_hash(token), contact, _time.time() + SESSION_DAYS * 86400))
    return token


def session_contact(token: str):
    if not token or len(token) > 200:
        return None
    with connect() as c:
        row = c.execute("SELECT contact, expires_at FROM sessions WHERE token_hash=?", (_token_hash(token),)).fetchone()
        if row:                                    # known here: valid until it expires or is signed out (0)
            return row["contact"] if row["expires_at"] > _time.time() else None
        if not token.startswith("v1."):
            return None
        try:
            _, body, sig = token.split(".")
            payload = _b64d(body)
            contact, exp, _nonce = payload.split("|")
        except ValueError:
            return None
        if not _hmac.compare_digest(sig, _sign(payload)) or int(exp) < _time.time():
            return None
        # Signed but unknown here: fine only if the server lost its data (account gone too).
        # If the account exists, this cookie was signed out or the password was changed.
        if c.execute("SELECT 1 FROM accounts WHERE contact=?", (contact,)).fetchone():
            return None
        c.execute("INSERT OR IGNORE INTO sessions (token_hash, contact, expires_at) VALUES (?,?,?)",
                  (_token_hash(token), contact, float(exp)))
        return contact


def _b64e(s: str) -> str:
    import base64
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


def _b64d(s: str) -> str:
    import base64
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode()


def end_session(token: str) -> None:
    """Sign out: the cookie is remembered as ended, so even a signed cookie can't come back."""
    if not token:
        return
    with connect() as c:
        c.execute("INSERT INTO sessions (token_hash, contact, expires_at) VALUES (?, '', 0) "
                  "ON CONFLICT(token_hash) DO UPDATE SET expires_at=0", (_token_hash(token),))


def account_producer(contact: str) -> str:
    return "acct:" + contact


def adopt_device_products(device_producer: str, contact: str) -> int:
    """Products made on this phone before the seller had an account move into the account."""
    with connect() as c:
        return c.execute("UPDATE products SET producer=? WHERE producer=? AND status IN ('draft','live','pending','hidden')",
                         (account_producer(contact), device_producer)).rowcount



# ---- Forgot password: a 6-digit code, sent on WhatsApp or given by the souq team -------------
RESET_MINUTES = 15
RESET_TRIES = 5


def has_account(contact: str) -> bool:
    with connect() as c:
        return c.execute("SELECT 1 FROM accounts WHERE contact=?", (contact,)).fetchone() is not None


def new_reset_code(contact: str) -> str | None:
    """A fresh code for an existing account (the old one stops working). None if there is no account."""
    if not has_account(contact):
        return None
    code = f"{_secrets.randbelow(10 ** 6):06d}"
    with connect() as c:
        c.execute("INSERT INTO resets (contact, code_hash, expires_at, tries) VALUES (?,?,?,0) "
                  "ON CONFLICT(contact) DO UPDATE SET code_hash=excluded.code_hash, expires_at=excluded.expires_at, tries=0",
                  (contact, _token_hash(contact + ":" + code), _time.time() + RESET_MINUTES * 60))
    return code


def use_reset_code(contact: str, code: str) -> str:
    """'ok', 'wrong', 'expired' or 'locked'. A used code can't be used again."""
    code = "".join(ch for ch in str(code or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")) if ch.isdigit())
    with connect() as c:
        row = c.execute("SELECT * FROM resets WHERE contact=?", (contact,)).fetchone()
        if row is None or row["expires_at"] < _time.time():
            return "expired"
        if row["tries"] >= RESET_TRIES:
            return "locked"
        if not _hmac.compare_digest(_token_hash(contact + ":" + code), row["code_hash"]):
            c.execute("UPDATE resets SET tries=tries+1 WHERE contact=?", (contact,))
            return "wrong"
        c.execute("DELETE FROM resets WHERE contact=?", (contact,))
        return "ok"
