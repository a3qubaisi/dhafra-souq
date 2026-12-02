"""WhatsApp helpers for the Twilio WhatsApp API (sandbox or production)."""
import base64
import hashlib
import hmac
import logging
import os
from xml.sax.saxutils import escape

import httpx

log = logging.getLogger(__name__)


def twiml(message: str) -> str:
    """Build a TwiML reply that Twilio sends back to the user on WhatsApp."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<Response><Message>{escape(message)}</Message></Response>"
    )


def valid_signature(url: str, params: dict, signature: str, auth_token: str) -> bool:
    """Check Twilio's X-Twilio-Signature so only Twilio can call our webhook."""
    data = url + "".join(k + params[k] for k in sorted(params))
    digest = hmac.new(auth_token.encode(), data.encode(), hashlib.sha1).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, signature or "")


def fetch_media(url: str) -> bytes:
    """Download a photo or voice note that a user sent (Twilio media needs auth)."""
    sid = os.getenv("TWILIO_ACCOUNT_SID")
    token = os.getenv("TWILIO_AUTH_TOKEN")
    auth = (sid, token) if sid and token else None
    resp = httpx.get(url, auth=auth, follow_redirects=True, timeout=30)
    resp.raise_for_status()
    return resp.content


def send_message(to: str, body: str) -> bool:
    """Send a WhatsApp message. Without Twilio settings it only logs (demo mode)."""
    sid = os.getenv("TWILIO_ACCOUNT_SID")
    token = os.getenv("TWILIO_AUTH_TOKEN")
    sender = os.getenv("TWILIO_WHATSAPP_FROM")  # e.g. whatsapp:+17372212163
    if not (sid and token and sender):
        log.info("Demo mode, message not sent to %s: %s", to, body)
        return False
    try:
        resp = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            data={"From": sender, "To": to, "Body": body},
            auth=(sid, token),
            timeout=30,
        )
        resp.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        log.warning("WhatsApp send failed: %s", exc)
        return False
