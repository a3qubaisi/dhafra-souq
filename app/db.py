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
                       "tip_en TEXT", "avail TEXT"):
            try:
                conn.execute(f"ALTER TABLE products ADD COLUMN {column}")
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


def producer_products(producer: str) -> list:
    with connect() as c:
        return c.execute("SELECT * FROM products WHERE producer=? AND status='live'"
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


def publish(product_id: int, producer: str, fields: dict, contact: str, shop: str = "") -> bool:
    sets = ", ".join(f"{f}=?" for f in FIELDS)
    with connect() as c:
        cur = c.execute(
            f"UPDATE products SET {sets}, contact=?, shop=?, status='live' WHERE id=? AND producer=?"
            " AND status IN ('draft','live')",
            (*[fields[f] for f in FIELDS], contact, shop or None, product_id, producer))
        return cur.rowcount == 1


EXTRAS = ("story", "tip_ar", "tip_en", "avail")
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
