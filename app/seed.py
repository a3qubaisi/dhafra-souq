"""Sample products for the public demo, so the souq is never empty for visitors and testers.

Render's free plan starts each instance with a fresh disk, so the sample listings are loaded
whenever the product table is empty. Real sellers' products are added on top of them.
Set SEED_CONTACT to the WhatsApp number that should receive orders for the samples."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from . import db

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"


def wanted() -> bool:
    default = "1" if os.getenv("RENDER") else "0"
    return os.getenv("SEED_DEMO", default) == "1"


def load(media_dir: Path) -> int:
    """Adds the sample products when the souq has none. Returns how many were added."""
    if not wanted():
        return 0
    with db.connect() as c:
        if c.execute("SELECT COUNT(*) n FROM products").fetchone()["n"]:
            return 0
    items = json.loads((SEED_DIR / "products.json").read_text(encoding="utf-8"))
    contact = os.getenv("SEED_CONTACT") or None
    added = 0
    with db.connect() as c:
        for p in items:
            photo = p["photo"]
            src = SEED_DIR / "media" / photo
            if src.is_file():
                shutil.copyfile(src, media_dir / photo)
            phone = contact or p["contact"]
            c.execute(
                "INSERT INTO products (created_at, producer, source_text, name_en, name_ar, description_en, description_ar,"
                " price_aed, unit, category, photo, photos, status, views, scans, order_clicks, contact, shop, tip_ar, tip_en, avail, shop_en)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?, 'live', ?, 0, ?, ?, ?, ?, ?, ?, ?)",
                (db.now(), p["producer"], p["source_text"], p["name_en"], p["name_ar"], p["description_en"],
                 p["description_ar"], p["price_aed"], p["unit"], p["category"], photo, json.dumps([photo]),
                 p["views"], p["order_clicks"], phone, p["shop"], p["tip_ar"], p["tip_en"], p["avail"], p.get("shop_en")))
            c.execute("INSERT OR IGNORE INTO sellers (contact, status, shop, created_at) VALUES (?, 'approved', ?, ?)",
                      (phone, p["shop"], db.now()))
            added += 1
    return added


OLD_DEMO_CONTACT = "+971501112233"


def move_demo_contact() -> int:
    """Moves the sample products already saved on the live site from the old demo number to the owner's number."""
    if not wanted():
        return 0
    new = os.getenv("SEED_CONTACT") or "+971561005557"
    with db.connect() as c:
        n = c.execute("UPDATE products SET contact = ? WHERE contact = ?", (new, OLD_DEMO_CONTACT)).rowcount
        c.execute("UPDATE OR IGNORE sellers SET contact = ? WHERE contact = ?", (new, OLD_DEMO_CONTACT))
        c.execute("INSERT OR IGNORE INTO sellers (contact, status, shop, created_at) "
                  "SELECT ?, 'approved', shop, ? FROM products WHERE contact = ? LIMIT 1", (new, db.now(), new))
    return n
