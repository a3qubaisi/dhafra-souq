"""Telegram Bot API helpers (free channel that needs no business verification)."""
import hashlib
import hmac
import logging
import os

import httpx

log = logging.getLogger(__name__)
API = "https://api.telegram.org"
_username_cache: dict[str, str] = {}

LOCATION_KEYBOARD = {
    "keyboard": [[{"text": "📍 Share location · شارك الموقع", "request_location": True}]],
    "resize_keyboard": True,
    "one_time_keyboard": True,
}


def token() -> str:
    return os.getenv("TELEGRAM_BOT_TOKEN", "")


def secret() -> str:
    """Secret Telegram sends back in a header, so only Telegram can call our webhook."""
    t = token()
    return hashlib.sha256(f"tg-webhook:{t}".encode()).hexdigest()[:48] if t else ""


def valid_secret(header: str) -> bool:
    expected = secret()
    return bool(expected) and hmac.compare_digest(expected, header or "")


def _call(method: str, **data) -> dict:
    resp = httpx.post(f"{API}/bot{token()}/{method}", json=data, timeout=30)
    resp.raise_for_status()
    return resp.json()


def send_message(chat_id, text: str, ask_location: bool = False) -> bool:
    if not token():
        log.info("Demo mode, Telegram message not sent to %s: %s", chat_id, text)
        return False
    data = {"chat_id": chat_id, "text": text[:4096]}
    data["reply_markup"] = LOCATION_KEYBOARD if ask_location else {"remove_keyboard": True}
    try:
        _call("sendMessage", **data)
        return True
    except httpx.HTTPError as exc:
        log.warning("Telegram send failed: %s", exc)
        return False


def download(file_id: str) -> bytes:
    info = _call("getFile", file_id=file_id)
    path = info["result"]["file_path"]
    resp = httpx.get(f"{API}/file/bot{token()}/{path}", timeout=60)
    resp.raise_for_status()
    return resp.content


def bot_username() -> str:
    t = token()
    if not t:
        return ""
    if t not in _username_cache:
        try:
            _username_cache[t] = _call("getMe")["result"]["username"]
        except (httpx.HTTPError, KeyError) as exc:
            log.warning("Telegram getMe failed: %s", exc)
            return ""
    return _username_cache[t]


def set_webhook(url: str) -> bool:
    """Point the bot at our /telegram endpoint (called automatically on startup)."""
    if not token() or not url.startswith("https://"):
        return False
    try:
        _call("setWebhook", url=url, secret_token=secret(),
              allowed_updates=["message"], drop_pending_updates=False)
        log.info("Telegram webhook set to %s", url)
        return True
    except httpx.HTTPError as exc:
        log.warning("Telegram setWebhook failed: %s", exc)
        return False


def parse_message(update: dict):
    """Return (chat_id, text, file_id, content_type, lat, lon, user) or None."""
    msg = update.get("message") or update.get("edited_message")
    if not msg or "chat" not in msg:
        return None
    text = msg.get("text") or msg.get("caption") or ""
    file_id, ctype = None, ""
    if msg.get("photo"):
        file_id, ctype = msg["photo"][-1]["file_id"], "image/jpeg"
    elif msg.get("document", {}).get("mime_type", "").startswith("image"):
        file_id, ctype = msg["document"]["file_id"], msg["document"]["mime_type"]
    elif msg.get("voice") or msg.get("audio"):
        audio = msg.get("voice") or msg.get("audio")
        file_id, ctype = audio["file_id"], audio.get("mime_type", "audio/ogg")
    loc = msg.get("location") or {}
    return (msg["chat"]["id"], text, file_id, ctype,
            loc.get("latitude"), loc.get("longitude"), msg.get("from") or {})
