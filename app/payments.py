"""Card and Apple Pay checkout through Stripe, in TEST MODE only.

No real money moves: the souq refuses live keys, so this shows the paying experience
without the souq holding anyone's money. Set STRIPE_SECRET_KEY to a key that starts
with sk_test_."""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.stripe.com/v1"
log = logging.getLogger(__name__)


def enabled() -> bool:
    return os.getenv("STRIPE_SECRET_KEY", "").startswith("sk_test_")


def _call(method: str, path: str, data: dict | None = None) -> dict:
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(API + path, data=body, method=method)
    req.add_header("Authorization", "Bearer " + os.environ["STRIPE_SECRET_KEY"])
    if body:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())


def create_checkout(name: str, unit_aed: float, qty: int, success_url: str, cancel_url: str,
                    metadata: dict) -> str:
    """Returns the Stripe-hosted checkout page (cards, Apple Pay, Google Pay)."""
    data = {
        "mode": "payment",
        "line_items[0][price_data][currency]": "aed",
        "line_items[0][price_data][product_data][name]": name[:120],
        "line_items[0][price_data][unit_amount]": str(int(round(unit_aed * 100))),
        "line_items[0][quantity]": str(qty),
        "success_url": success_url,
        "cancel_url": cancel_url,
        "locale": "auto",
    }
    for k, v in metadata.items():
        data[f"metadata[{k}]"] = str(v)
    return _call("POST", "/checkout/sessions", data)["url"]


def get_session(session_id: str) -> dict | None:
    if not session_id.startswith("cs_test_") or len(session_id) > 200:
        return None
    try:
        return _call("GET", "/checkout/sessions/" + urllib.parse.quote(session_id, safe=""))
    except (urllib.error.URLError, ValueError) as exc:
        log.warning("Stripe lookup failed: %s", exc)
        return None
