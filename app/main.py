"""Dhafra Souq: helps Al Dhafra farms and family businesses sell online.

Seller flow on WhatsApp: send a photo + voice note or message -> AI writes a bilingual
listing -> seller replies YES -> live product page + QR code poster. Visitors scan the QR
and order straight from the seller on WhatsApp.
"""
import hashlib
import hmac
import io
import logging
import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

import qrcode
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from fastapi.concurrency import run_in_threadpool

from . import admin_page, ai, db, pages, pwa, telegram, whatsapp
from .sell_page import SELL_HTML

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Dhafra Souq")
pwa.register(app, name="Dhafra Souq · سوق الظفرة", short="Dhafra Souq",
             description="Buy directly from Al Dhafra's farms and family businesses.",
             color="#7a3e1d", background="#f6eddc", start_url="/", shell=["/", "/sell"], version="v2")

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
    if request.url.path.startswith(("/admin", "/api/admin", "/api/my", "/api/listing")):
        response.headers["Cache-Control"] = "no-store"
    return response


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return (forwarded.split(",")[0].strip() if forwarded else "") or (request.client.host if request.client else "?")


class Limiter:
    """Small in-memory rate limit per visitor: at most `count` actions every `seconds`."""

    def __init__(self, count: int, seconds: int):
        self.count, self.seconds, self.hits, self.lock = count, seconds, defaultdict(deque), threading.Lock()

    def check(self, key: str) -> None:
        if os.getenv("RATE_LIMITS", "on") == "off":
            return
        now = time.monotonic()
        with self.lock:
            hits = self.hits[key]
            while hits and now - hits[0] > self.seconds:
                hits.popleft()
            if len(hits) >= self.count:
                raise HTTPException(status_code=429, detail="Too many requests, please wait a few minutes")
            hits.append(now)


LIMIT_LISTING = Limiter(120, 600)     # AI listing drafts
LIMIT_ASK = Limiter(300, 600)         # assistant questions
LIMIT_REPORT = Limiter(6, 600)        # buyer reports
LIMIT_ADMIN = Limiter(10, 600)        # wrong admin keys


def approval_on() -> bool:
    """New sellers wait for the market admin once an ADMIN_KEY is configured."""
    return bool(os.getenv("ADMIN_KEY"))


def gate(contact: str, shop: str = "") -> str:
    """Status for a seller's new product: live, pending (new seller) or refused (blocked)."""
    status = db.note_seller(contact, shop)
    if status == "blocked":
        raise HTTPException(status_code=403, detail="This seller can't publish on the souq")
    if status == "approved" or not approval_on():
        return "live"
    return "pending"


MAX_PHOTO = 10 * 1024 * 1024
MAX_PHOTOS = 6
MAX_AUDIO = 10 * 1024 * 1024

HELP_TEXT = (
    "Dhafra Souq 🌴 sell your products to customers across the UAE.\n"
    "1) Send a photo of your product with a voice note or message (name, price, details).\n"
    "2) Check the listing and reply YES to publish.\n"
    "MY = your products and visits · REMOVE 3 = hide product 3 · CANCEL = drop the draft\n\n"
    "سوق الظفرة 🌴 اعرض منتجاتك لزبائن من كل الإمارات.\n"
    "١) أرسل صورة منتجك مع رسالة صوتية أو نص (الاسم، السعر، التفاصيل).\n"
    "٢) راجع الإعلان وأرسل نعم للنشر.\n"
    "منتجاتي = منتجاتك وزياراتها · حذف 3 = إخفاء المنتج 3 · إلغاء = حذف المسودة"
)

YES = {"YES", "Y", "OK", "نعم", "اي", "إي", "ايوه", "نشر", "تمام"}


def base_url() -> str:
    return os.getenv("PUBLIC_BASE_URL", "").rstrip("/")


def media_dir() -> Path:
    path = Path(os.getenv("MEDIA_DIR", "data/media"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def xml(message: str) -> Response:
    return Response(content=whatsapp.twiml(message), media_type="application/xml")


def preview(p) -> str:
    price = (pages._price(p) if p["price_aed"] is not None
             else "No price yet: send it, e.g. 45 AED · ما في سعر: أرسله مثل 45 درهم")
    return (f"📝 Draft #{p['id']}\n{p['name_en']}\n{p['name_ar']}\n{price}\n"
            f"{p['description_en']}\n{p['description_ar']}\n\n"
            + CONSENT[p["producer"].startswith("telegram:")])


CONSENT = {
    False: ("Reply YES to publish, or send corrections. Your WhatsApp number will be on the "
            "page so visitors can order from you.\n"
            "أرسل نعم للنشر، أو أرسل التعديلات. سيظهر رقم واتسابك في الصفحة ليطلب منك الزوار."),
    True: ("Reply YES to publish, or send corrections. Visitors' order requests will come to "
           "you here on Telegram with their name.\n"
           "أرسل نعم للنشر، أو أرسل التعديلات. بتوصلك طلبات الزوار هنا في تيليجرام مع أسمائهم."),
}


async def check_signature(request: Request) -> None:
    token = os.getenv("TWILIO_AUTH_TOKEN")
    if not token or os.getenv("VALIDATE_TWILIO_SIGNATURE", "1") == "0" or not base_url():
        return
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}
    if not whatsapp.valid_signature(base_url() + "/whatsapp", params,
                                    request.headers.get("X-Twilio-Signature", ""), token):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")


def clean_image(data: bytes, cut: bool = False) -> tuple[bytes, str] | None:
    """Only real photos get stored. Re-saving drops hidden data such as the GPS location
    phones put in photos, and keeps transparent backgrounds. With cut=True a plain background
    (white, grey, black) is removed so the product sits on the page like the others."""
    try:
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im)
            im.thumbnail((1600, 1600))
            out = io.BytesIO()
            if cut and im.mode not in ("RGBA", "LA") and os.getenv("CUTOUT", "on") != "off":
                from .cutout import cutout
                cutimg, _info = cutout(im)
                if cutimg is not None:
                    im = cutimg
            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                im = im.convert("RGBA")
                box = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
                if box:                                   # trim empty transparent margins, keep a small gap
                    pad = max(4, round(max(im.size) * 0.02))
                    im = im.crop((max(0, box[0] - pad), max(0, box[1] - pad),
                                  min(im.width, box[2] + pad), min(im.height, box[3] + pad)))
                im.save(out, "WEBP", quality=90, method=4)
                return out.getvalue(), "webp"
            im.convert("RGB").save(out, "JPEG", quality=88)
            return out.getvalue(), "jpg"
    except Exception:
        pass
    if data[:3] == b"\xff\xd8\xff" or data[:2] == b"\xff\xd8":
        return data, "jpg"
    if data[:4] == b"\x89PNG":
        return data, "png"
    return None


def save_photo(product_id: int, image: bytes, image_type: str) -> None:
    cleaned = clean_image(image, cut=True)      # WhatsApp / Telegram photos
    if cleaned is None:
        return
    data, ext = cleaned
    name = f"{product_id}.{ext}"
    (media_dir() / name).write_bytes(data)
    db.set_photo(product_id, name)


def process(sender: str, text: str = "", media: bytes = b"", ctype: str = "") -> str:
    """Handle one seller message from any channel and return the reply text."""
    text = (text or "").strip()
    command = text.upper().lstrip("/")
    words = command.split()

    if command in ("SELL", "HELP", "HI", "HELLO", "START", "بيع", "مساعدة", "مرحبا",
                   "السلام عليكم"):
        return HELP_TEXT

    if command in YES:
        draft = db.latest_draft(sender)
        if draft is None:
            return ("No draft to publish. Send a photo and description first.\n"
                    "ما في مسودة. أرسل صورة ووصف المنتج أولاً.")
        contact = draft["contact"] or (sender.split(":", 1)[1] if sender.startswith("whatsapp:") else sender)
        try:
            status = gate(contact)
        except HTTPException:
            return "Sorry, this number can't publish on Dhafra Souq.\nعذراً، هذا الرقم ما يقدر ينشر في سوق الظفرة."
        db.set_status(draft["id"], status)
        if status == "pending":
            return ("✅ Received! Your product will appear after a quick check by the souq team.\n"
                    "✅ وصلنا منتجك! بينزل في السوق بعد مراجعة سريعة من إدارة السوق.")
        link = f"{base_url()}/p/{draft['id']}"
        return (f"🎉 Published! Your page: {link}\nQR poster to print: {link}/poster\n\n"
                f"🎉 تم النشر! صفحتك: {link}\nملصق QR للطباعة: {link}/poster")

    if command in ("CANCEL", "إلغاء", "الغاء"):
        draft = db.latest_draft(sender)
        if draft is not None:
            db.set_status(draft["id"], "cancelled")
        return "Draft deleted.\nتم حذف المسودة."

    if command in ("MY", "منتجاتي"):
        items = db.producer_products(sender)
        if not items:
            return "You have no live products yet.\nما عندك منتجات منشورة بعد."
        lines = [f"#{p['id']} {p['name_en']} · 👀 {p['views']} · 📷 {p['scans']} · "
                 f"🛒 {p['order_clicks']}\n{base_url()}/p/{p['id']}" for p in items]
        return ("Your products (views · QR scans · order requests):\n"
                "منتجاتك (مشاهدات · مسح · طلبات):\n" + "\n".join(lines))

    if len(words) == 2 and words[0] in ("REMOVE", "حذف") and words[1].isdigit():
        if db.set_status(int(words[1]), "hidden", producer=sender):
            return f"Product #{words[1]} hidden.\nتم إخفاء المنتج رقم {words[1]}."
        return "That product isn't yours or doesn't exist.\nالمنتج غير موجود أو ليس لك."

    image, image_type = None, "image/jpeg"
    if media:
        if ctype.startswith("audio"):
            text = f"{text} {ai.transcribe(media, ctype)}".strip()
        elif ctype.startswith("image"):
            image, image_type = media, ctype

    if not text and image is None:
        return HELP_TEXT

    draft = db.latest_draft(sender)
    if draft is not None and image is not None and not text:
        save_photo(draft["id"], image, image_type)  # photo sent after the description
    elif draft is not None and image is None:
        combined = f"{draft['source_text'] or ''}\n{text}".strip()  # a correction
        db.update_draft(draft["id"], combined, ai.make_listing(combined))
    else:
        if draft is not None:
            db.set_status(draft["id"], "cancelled")
        new_id = db.create_draft(sender, text, ai.make_listing(text, image, image_type))
        if image is not None:
            save_photo(new_id, image, image_type)
        draft = {"id": new_id}
    return preview(db.get(draft["id"]))


@app.post("/whatsapp")
async def incoming(
    request: Request,
    From: str = Form(...),
    Body: str = Form(""),
    NumMedia: int = Form(0),
    MediaUrl0: str = Form(None),
    MediaContentType0: str = Form(None),
):
    await check_signature(request)
    media = b""
    if NumMedia and MediaUrl0:
        try:
            media = await run_in_threadpool(whatsapp.fetch_media, MediaUrl0)
        except Exception as exc:
            logging.warning("Could not download media: %s", exc)
    return xml(await run_in_threadpool(process, From, Body, media, MediaContentType0 or ""))


def order_request(visitor: dict, product_id: int) -> str:
    """A visitor tapped Order on a Telegram seller's product: tell the seller."""
    p = db.get(product_id)
    if p is None or p["status"] != "live" or not p["producer"].startswith("telegram:"):
        return "This product is no longer available.\nهذا المنتج غير متوفر حالياً."
    name = " ".join(filter(None, [visitor.get("first_name"), visitor.get("last_name")])) or "A visitor"
    handle = f"@{visitor['username']}" if visitor.get("username") else f"tg://user?id={visitor.get('id')}"
    telegram.send_message(
        p["producer"].split(":", 1)[1],
        f"🛒 New order request for #{p['id']} {p['name_en']} / {p['name_ar']}\n"
        f"From: {name} ({handle})\n\nطلب جديد للمنتج: {p['name_ar']}\nمن: {name} ({handle})")
    return ("✅ Your order request was sent to the seller. They will message you here on "
            "Telegram.\nWe shared your Telegram name with the seller.\n\n"
            "✅ تم إرسال طلبك للبائع، وبيتواصل معك هنا في تيليجرام.\nتمت مشاركة اسمك في تيليجرام مع البائع.")


@app.post("/telegram")
async def telegram_update(request: Request):
    if not telegram.valid_secret(request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")):
        raise HTTPException(status_code=403, detail="Invalid Telegram secret")
    parsed = telegram.parse_message(await request.json())
    if parsed is None:
        return {"ok": True}
    chat_id, text, file_id, ctype, _lat, _lon, user = parsed
    parts = (text or "").split()
    if len(parts) == 2 and parts[0] == "/start" and parts[1].startswith("order_") \
            and parts[1][6:].isdigit():
        reply = await run_in_threadpool(order_request, user, int(parts[1][6:]))
    else:
        media = b""
        if file_id:
            try:
                media = await run_in_threadpool(telegram.download, file_id)
            except Exception as exc:
                logging.warning("Could not download Telegram file: %s", exc)
        reply = await run_in_threadpool(process, f"telegram:{chat_id}", text, media, ctype)
    await run_in_threadpool(telegram.send_message, chat_id, reply)
    return {"ok": True}


@app.on_event("startup")
def restore_saved_copy() -> None:
    """Runs first: on a fresh disk, bring back the database and photos from the saved copy."""
    from . import backup
    backup.restore("souq", Path(os.getenv("DATABASE_PATH", "data/souq.db")), media_dir())


@app.on_event("startup")
def load_samples() -> None:
    from . import seed
    added = seed.load(media_dir())
    if added:
        logging.info("Loaded %s sample products", added)


@app.on_event("startup")
def move_sample_contact() -> None:
    from . import seed
    moved = seed.move_demo_contact()
    if moved:
        logging.info("Moved %s sample products to the owner's number", moved)


@app.on_event("startup")
def connect_telegram() -> None:
    if base_url():
        telegram.set_webhook(base_url() + "/telegram")


def normalize_phone(raw: str) -> str | None:
    """Turn '050 123 4567', '+971501234567' or '00971…' into '+971501234567'."""
    digits = "".join(ch for ch in (raw or "") if ch.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("05") and len(digits) == 10:
        digits = "971" + digits[1:]
    elif digits.startswith("5") and len(digits) == 9:
        digits = "971" + digits
    return f"+{digits}" if 9 <= len(digits) <= 15 else None


SESSION_COOKIE = "souq_session"


def signed_in(request: Request):
    """Phone number of the signed-in seller, or None."""
    return db.session_contact(request.cookies.get(SESSION_COOKIE, ""))


def seller(request: Request, seller_key=None) -> str:
    """Who is selling: the signed-in account. Old device keys work only when ALLOW_DEVICE_KEYS=1."""
    contact = signed_in(request)
    if contact:
        return db.account_producer(contact)
    if os.getenv("ALLOW_DEVICE_KEYS") == "1" and seller_key:
        return check_key(seller_key)
    raise HTTPException(status_code=401, detail="Please sign in to sell")


def check_key(seller_key) -> str:
    key = str(seller_key or "")
    if not 8 <= len(key) <= 64:
        raise HTTPException(status_code=400, detail="Invalid seller key")
    return db.seller_id(key)


def public_fields(p) -> dict:
    fields = {k: p[k] for k in p.keys() if k not in ("producer", "source_text", "contact")}
    fields["photos"] = db.photo_list(p)
    fields["seller"] = db.seller_slug(p["producer"])
    fields["avail"] = db.avail_of(p)
    return fields


@app.get("/sell", response_class=HTMLResponse)
def sell_page():
    return SELL_HTML


@app.post("/api/listing")
async def api_listing(
    request: Request,
    seller_key: str = Form(""),
    text: str = Form(""),
    photo: UploadFile | None = File(None),
    photos: list[UploadFile] | None = File(None),
    audio: UploadFile | None = File(None),
):
    LIMIT_LISTING.check(client_ip(request))
    producer = seller(request, seller_key)
    uploads = ([photo] if photo is not None else []) + list(photos or [])
    if len(uploads) > MAX_PHOTOS:
        raise HTTPException(status_code=400, detail=f"Up to {MAX_PHOTOS} photos")
    images = []
    for upload in uploads:
        data = await upload.read(MAX_PHOTO + 1)
        if len(data) > MAX_PHOTO:
            raise HTTPException(status_code=413, detail="Photo too large")
        kind = upload.content_type or "image/jpeg"
        if not kind.startswith("image"):
            raise HTTPException(status_code=400, detail="Photo must be an image")
        if data:
            cleaned = clean_image(data)
            if cleaned is None:
                raise HTTPException(status_code=400, detail="Photo must be an image")
            images.append((cleaned[0], {"png": "image/png", "webp": "image/webp"}.get(cleaned[1], "image/jpeg")))
    image, image_type = images[0] if images else (None, "image/jpeg")
    text = (text or "").strip()[:1500]
    if audio is not None:
        sound = await audio.read(MAX_AUDIO + 1)
        if len(sound) > MAX_AUDIO:
            raise HTTPException(status_code=413, detail="Voice note too long")
        if sound:
            spoken = await run_in_threadpool(ai.transcribe, sound, audio.content_type or "audio/webm")
            text = f"{text} {spoken}".strip()
    if not text and not image:
        raise HTTPException(status_code=400, detail="Send a photo, voice note or description")
    listing = await run_in_threadpool(ai.make_listing, text, image, image_type)
    product_id = db.create_draft(producer, text, listing)
    db.set_extras(product_id, {"tip_ar": listing.get("tip_ar", ""), "tip_en": listing.get("tip_en", "")})
    if images:
        names = []
        for n, (data, kind) in enumerate(images):
            ext = "png" if "png" in kind else "webp" if "webp" in kind else "jpg"
            name = f"{product_id}{'' if n == 0 else f'-{n}'}.{ext}"
            (media_dir() / name).write_bytes(data)
            names.append(name)
        db.set_photos(product_id, names)
    return public_fields(db.get(product_id))


@app.post("/api/listing/{product_id}/publish")
async def api_publish(product_id: int, request: Request):
    body = await request.json()
    producer = seller(request, body.get("seller_key"))
    if body.get("consent") is not True:
        raise HTTPException(status_code=400, detail="Please agree to show your number")
    account_phone = signed_in(request)
    contact = account_phone or normalize_phone(str(body.get("whatsapp", "")))   # account sellers use their own number
    if contact is None:
        raise HTTPException(status_code=400, detail="Enter a valid WhatsApp number")
    fields = {}
    for f in ("name_en", "name_ar", "description_en", "description_ar", "unit"):
        fields[f] = str(body.get(f) or "").strip()[:400]
    if not (fields["name_ar"] or fields["name_en"]):
        raise HTTPException(status_code=400, detail="Add a product name")
    fields["name_ar"] = fields["name_ar"] or fields["name_en"]
    fields["name_en"] = fields["name_en"] or fields["name_ar"]
    category = body.get("category")
    fields["category"] = category if category in ai.CATEGORIES else "other"
    pickup = body.get("pickup", body.get("at_festival", True)) is not False
    delivers = body.get("delivery") is True
    if not (pickup or delivers):
        raise HTTPException(status_code=400, detail="Choose pickup, home delivery, or both")
    avail = "both" if pickup and delivers else ("delivery" if delivers else "pickup")
    story = " ".join(str(body.get("story") or "").split())[:400]
    price = body.get("price_aed")
    try:
        price = float(price) if price not in (None, "") else None
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid price")
    if price is not None and not 0 < price <= 100000:
        raise HTTPException(status_code=400, detail="Invalid price")
    fields["price_aed"] = int(price) if price is not None and price.is_integer() else price
    shop = " ".join(str(body.get("shop") or "").split())[:60]
    status = gate(contact, shop)
    if not db.publish(product_id, producer, fields, contact, shop, status):
        raise HTTPException(status_code=404, detail="Listing not found")
    extras = {"story": story or None, "avail": avail,
              "shop_en": await run_in_threadpool(ai.shop_english, shop) if shop else None}
    for key in ("tip_ar", "tip_en"):
        if key in body:
            extras[key] = str(body.get(key) or "").strip()[:200]
    db.set_extras(product_id, extras)
    base = base_url() or str(request.base_url).rstrip("/")
    url = f"{base}/p/{product_id}"
    return {"id": product_id, "url": url, "poster": f"{url}/poster", "qr": f"/p/{product_id}/qr.png",
            "status": status}


LIMIT_LOGIN = Limiter(20, 600)        # sign-in and sign-up tries per visitor


def set_session(response: Response, request: Request, contact: str) -> None:
    response.set_cookie(SESSION_COOKIE, db.new_session(contact), max_age=db.SESSION_DAYS * 86400, httponly=True,
                        samesite="lax", secure=request.url.scheme == "https" or base_url().startswith("https"), path="/")


def check_password_rules(password: str) -> str:
    password = str(password or "")
    if not 8 <= len(password) <= 128:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    return password


def me(contact: str) -> dict:
    a = db.account(contact)
    return {"phone": contact, "name": a["name"] if a else None, "shop": a["shop"] if a else None, "status": db.seller_status(contact) or "pending",
            "approval": approval_on()}


@app.post("/api/auth/signup")
async def signup(request: Request):
    LIMIT_LOGIN.check(client_ip(request))
    body = await request.json()
    contact = normalize_phone(str(body.get("phone", "")))
    if contact is None:
        raise HTTPException(status_code=400, detail="Enter a valid WhatsApp number")
    name = " ".join(str(body.get("name") or "").split())[:60]
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Enter your name")
    password = check_password_rules(body.get("password"))
    shop = " ".join(str(body.get("shop") or "").split())[:60]
    if db.seller_status(contact) == "blocked":
        raise HTTPException(status_code=403, detail="This seller can't publish on the souq")
    if not db.create_account(contact, password, shop, name):
        raise HTTPException(status_code=409, detail="This number already has an account — sign in")
    db.note_seller(contact, shop)
    response = Response(content=__import__("json").dumps(me(contact)), media_type="application/json")
    set_session(response, request, contact)
    return response


@app.post("/api/auth/login")
async def login(request: Request):
    LIMIT_LOGIN.check(client_ip(request))
    body = await request.json()
    contact = normalize_phone(str(body.get("phone", "")))
    result = db.check_password(contact, str(body.get("password") or "")) if contact else "wrong"
    if result == "wrong" and contact and not db.has_account(contact):
        raise HTTPException(status_code=404, detail="No account with this number")
    if result == "locked":
        raise HTTPException(status_code=429, detail="Too many wrong tries — wait 15 minutes")
    if result != "ok":
        raise HTTPException(status_code=401, detail="Wrong number or password")
    response = Response(content=__import__("json").dumps(me(contact)), media_type="application/json")
    set_session(response, request, contact)
    return response


@app.post("/api/auth/logout")
def logout(request: Request):
    db.end_session(request.cookies.get(SESSION_COOKIE, ""))
    response = Response(content='{"ok": true}', media_type="application/json")
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@app.get("/api/auth/me")
def auth_me(request: Request):
    contact = signed_in(request)
    if not contact:
        raise HTTPException(status_code=401, detail="Not signed in")
    return me(contact)


LIMIT_RESET = Limiter(8, 900)          # forgot-password requests and code tries per visitor


@app.post("/api/auth/forgot")
async def forgot_password(request: Request):
    """Send a reset code on WhatsApp if the souq can send messages; otherwise the souq team gives it."""
    LIMIT_RESET.check(client_ip(request))
    body = await request.json()
    contact = normalize_phone(str(body.get("phone", "")))
    if contact is None:
        raise HTTPException(status_code=400, detail="Enter a valid WhatsApp number")
    if not db.has_account(contact):
        raise HTTPException(status_code=404, detail="No account with this number")
    code = db.new_reset_code(contact)
    text = (f"رمز تغيير كلمة السر في سوق الظفرة: {code}\nينتهي بعد {db.RESET_MINUTES} دقيقة. لا تعطيه لأحد.\n\n"
            f"Dhafra Souq password reset code: {code} (valid {db.RESET_MINUTES} minutes). Don't share it.")
    sent = await run_in_threadpool(whatsapp.send_message, "whatsapp:" + contact, text)
    return {"sent": bool(sent)}


@app.post("/api/auth/reset")
async def reset_password(request: Request):
    LIMIT_RESET.check(client_ip(request))
    body = await request.json()
    contact = normalize_phone(str(body.get("phone", "")))
    if contact is None:
        raise HTTPException(status_code=400, detail="Enter a valid WhatsApp number")
    new = check_password_rules(body.get("new"))
    result = db.use_reset_code(contact, str(body.get("code") or ""))
    if result != "ok":
        raise HTTPException(status_code=429 if result == "locked" else 400,
                            detail={"wrong": "Wrong code", "expired": "Code expired — ask for a new one",
                                    "locked": "Too many wrong codes — ask for a new one"}[result])
    db.set_password(contact, new)
    response = Response(content=__import__("json").dumps(me(contact)), media_type="application/json")
    set_session(response, request, contact)
    return response


@app.post("/api/admin/reset-code")
async def admin_reset_code(request: Request):
    """For the souq team: a code to send to a seller who forgot the password."""
    require_admin(request)
    body = await request.json()
    contact = normalize_phone(str(body.get("phone", "")))
    if contact is None:
        raise HTTPException(status_code=400, detail="Enter a valid WhatsApp number")
    code = db.new_reset_code(contact)
    if code is None:
        raise HTTPException(status_code=404, detail="No account with this number")
    return {"phone": contact, "code": code, "minutes": db.RESET_MINUTES}


@app.post("/api/auth/password")
async def change_password(request: Request):
    contact = signed_in(request)
    if not contact:
        raise HTTPException(status_code=401, detail="Not signed in")
    body = await request.json()
    if db.check_password(contact, str(body.get("old") or "")) != "ok":
        raise HTTPException(status_code=401, detail="Wrong password")
    db.set_password(contact, check_password_rules(body.get("new")))
    response = Response(content=__import__("json").dumps(me(contact)), media_type="application/json")
    set_session(response, request, contact)
    return response


@app.post("/api/auth/link")
async def link_device(request: Request):
    """Bring products made on this phone before signing up into the account."""
    contact = signed_in(request)
    if not contact:
        raise HTTPException(status_code=401, detail="Not signed in")
    key = (await request.json()).get("seller_key")
    try:
        device = check_key(key)
    except HTTPException:
        return {"moved": 0}
    return {"moved": db.adopt_device_products(device, contact)}


@app.post("/api/my")
async def api_my(request: Request):
    producer = seller(request, (await request.json()).get("seller_key"))
    return [public_fields(p) for p in db.producer_products(producer, waiting=True)]


@app.post("/api/listing/{product_id}/hide")
async def api_hide(product_id: int, request: Request):
    producer = seller(request, (await request.json()).get("seller_key"))
    if not db.set_status(product_id, "hidden", producer=producer):
        raise HTTPException(status_code=404, detail="Listing not found")
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def home(category: str | None = None, avail: str | None = None):
    if category not in ai.CATEGORIES:
        category = None
    products = db.live_products(category)
    if avail == "delivery":
        products = [p for p in products if db.avail_of(p) in ("delivery", "both")]
    else:
        avail = None
    return pages.catalog(products, db.stats(), category, lambda x: db.seller_slug(x['producer']),
                         avail=avail, catalog_json=catalog_json())


def catalog_json() -> list[dict]:
    """Small public copy of all live products, for the assistant's offline fallback."""
    keep = ("id", "name_ar", "name_en", "price_aed", "unit", "category", "shop", "shop_en", "description_ar", "description_en")
    out = []
    for p in db.live_products(None):
        item = {k: p[k] for k in keep}
        item["avail"], item["seller"] = db.avail_of(p), db.seller_slug(p["producer"])
        photos = db.photo_list(p)
        item["photo"] = photos[0] if photos else None
        out.append(item)
    return out


@app.post("/api/ask")
async def api_ask(request: Request, q: str = Form(""), lang: str = Form("ar"),
                  audio: UploadFile | None = File(None), history: str = Form(""), voice: str = Form("")):
    """AI Support: the shopping assistant. Answers only from the souq's own products."""
    LIMIT_ASK.check(client_ip(request))
    question = (q or "").strip()[:500]
    if audio is not None:
        sound = await audio.read(MAX_AUDIO + 1)
        if len(sound) > MAX_AUDIO:
            raise HTTPException(status_code=413, detail="Voice note too long")
        if sound:
            question = f"{question} {await run_in_threadpool(ai.transcribe, sound, audio.content_type or 'audio/webm')}".strip()
    if not question:
        raise HTTPException(status_code=400, detail="Ask a question")
    lang = "en" if lang == "en" else "ar"
    products = catalog_json()
    try:
        past = __import__("json").loads(history) if history else []
    except ValueError:
        past = []
    result = await run_in_threadpool(ai.ask, question, products, lang, past if isinstance(past, list) else [], voice == "1")
    by_id = {p["id"]: p for p in products}
    bundle = [by_id[i] for i in result["bundle_ids"] if i in by_id]
    shown = [by_id[i] for i in dict.fromkeys(result["product_ids"] + result["bundle_ids"]) if i in by_id]
    total = sum(p["price_aed"] or 0 for p in bundle)
    return {"question": question, "answer": result["answer"], "source": result["source"], "products": shown,
            "bundle": {"ids": [p["id"] for p in bundle], "total": int(total) if float(total).is_integer() else total}
            if bundle else None}


@app.get("/api/price-hint")
def api_price_hint(category: str, exclude: int | None = None):
    if category not in ai.CATEGORIES:
        raise HTTPException(status_code=400, detail="Unknown category")
    return db.price_hint(category, exclude)


@app.post("/api/listing/{product_id}/rewrite")
async def api_rewrite(product_id: int, request: Request):
    body = await request.json()
    producer = seller(request, body.get("seller_key"))
    p = db.get(product_id)
    if p is None or p["producer"] != producer:
        raise HTTPException(status_code=404, detail="Listing not found")
    style = body.get("style")
    if style not in ai.STYLES:
        raise HTTPException(status_code=400, detail="Unknown style")
    listing = {k: str(body.get(k) or p[k] or "")[:400] for k in ("name_ar", "name_en", "description_ar", "description_en", "unit")}
    return await run_in_threadpool(ai.rewrite, listing, style)


def live_or_404(product_id: int):
    p = db.get(product_id)
    if p is None or p["status"] != "live":
        raise HTTPException(status_code=404, detail="Product not found")
    return p


@app.get("/p/{product_id}", response_class=HTMLResponse)
def product_page(product_id: int, src: str | None = None):
    p = live_or_404(product_id)
    db.bump(product_id, "scans" if src == "qr" else "views")
    return pages.product(p, db.seller_slug(p["producer"]), catalog_json())


@app.get("/s/{slug}", response_class=HTMLResponse)
def seller_page(slug: str, p: int | None = None):
    products = db.seller_products(slug)
    if not products:
        raise HTTPException(status_code=404, detail="Seller not found")
    chosen = next((x for x in products if x["id"] == p), None)
    if chosen is not None:
        db.bump(chosen["id"], "views")
    return pages.seller(slug, products, chosen, catalog_json())


@app.get("/p/{product_id}/order")
def order(product_id: int, request: Request, qty: int = 1, mode: str = "", lang: str = "ar"):
    p = live_or_404(product_id)
    db.bump(product_id, "order_clicks")
    page_url = f"{base_url() or str(request.base_url).rstrip('/')}/p/{product_id}"
    if p["producer"].startswith("telegram:"):
        bot = telegram.bot_username()
        if not bot:
            raise HTTPException(status_code=503, detail="Ordering is not available right now")
        target = f"https://t.me/{bot}?start=order_{product_id}"
    else:
        qty = min(max(qty, 1), 99)
        mode = mode if mode in ("pickup", "delivery") else ("delivery" if db.avail_of(p) == "delivery" else "pickup")
        target = pages.whatsapp_order_link(p["contact"] or p["producer"], p, page_url, qty, mode,
                                           "en" if lang == "en" else "ar")
    return RedirectResponse(target, status_code=303)


@app.get("/p/{product_id}/qr.png")
def qr(product_id: int, request: Request):
    live_or_404(product_id)
    target = f"{base_url() or str(request.base_url).rstrip('/')}/p/{product_id}?src=qr"
    buf = io.BytesIO()
    qrcode.make(target, box_size=10, border=2).save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.get("/p/{product_id}/poster", response_class=HTMLResponse)
def poster(product_id: int):
    p = live_or_404(product_id)
    return pages.poster(p, f"/p/{product_id}/qr.png")


@app.get("/qr/{target}.png")
def site_qr(target: str, request: Request):
    """QR for the whole market (shop) or for the seller app (sell)."""
    paths = {"shop": "/?src=qr", "sell": "/sell"}
    if target not in paths:
        raise HTTPException(status_code=404)
    buf = io.BytesIO()
    qrcode.make(f"{base_url() or str(request.base_url).rstrip('/')}{paths[target]}",
                box_size=10, border=2).save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.get("/poster", response_class=HTMLResponse)
def market_poster():
    return pages.market_poster()


@app.get("/api/stats")
def api_stats():
    return db.stats()


@app.get("/api/products")
def api_products():
    return [public_fields(p) for p in db.live_products()]


REASON_TEXT = {"scam": "احتيال / نصب", "wrong": "المنتج مب مثل الوصف", "not_owner": "الرقم مب حق البائع",
               "offensive": "محتوى غير لائق"}


@app.post("/api/report")
async def api_report(request: Request):
    """A buyer flags a product. Three different people are enough to take it down for review."""
    ip = client_ip(request)
    LIMIT_REPORT.check(ip)
    body = await request.json()
    reason = body.get("reason")
    try:
        product_id = int(body.get("product_id"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Unknown product")
    if reason not in db.REPORT_REASONS:
        raise HTTPException(status_code=400, detail="Choose a reason")
    live_or_404(product_id)
    salt = os.getenv("SELLER_SALT", "dhafra-souq")
    reporter = hashlib.sha256(f"{salt}:report:{ip}".encode()).hexdigest()[:20]
    result = db.add_report(product_id, reason, reporter)
    return {"ok": True, "hidden": result["hidden"]}


def require_admin(request: Request) -> None:
    key = os.getenv("ADMIN_KEY", "")
    if not key:
        raise HTTPException(status_code=503, detail="Admin is off: set ADMIN_KEY on the server")
    given = request.headers.get("x-admin-key", "")
    if not hmac.compare_digest(given.encode(), key.encode()):
        LIMIT_ADMIN.check(client_ip(request))
        raise HTTPException(status_code=401, detail="Wrong admin key")


def admin_product(p) -> dict:
    keep = ("id", "name_ar", "name_en", "price_aed", "unit", "category", "shop", "status", "contact", "views",
            "order_clicks", "created_at")
    out = {k: p[k] for k in keep}
    photos = db.photo_list(p)
    out["photo"] = photos[0] if photos else None
    if "reports" in p.keys():
        out["reports"] = p["reports"]
        out["reasons"] = sorted(set((p["reasons"] or "").split(",")) - {""})
    return out


@app.get("/policy", response_class=HTMLResponse)
def policy():
    return pages.policy()


@app.get("/admin", response_class=HTMLResponse)
def admin():
    return HTMLResponse(admin_page.render(approval_on()), headers={"X-Robots-Tag": "noindex"})


@app.get("/api/admin/overview")
def admin_overview(request: Request):
    require_admin(request)
    waiting = db.products_with_status("pending")
    return {
        "pending": [dict(s) for s in db.sellers("pending")],
        "waiting_products": [admin_product(p) for p in waiting],
        "reported": [admin_product(p) for p in db.reported_products()],
        "sellers": [dict(s) for s in db.sellers()],
        "live": [admin_product(p) for p in db.live_products()],
        "reasons": REASON_TEXT,
    }


@app.post("/api/admin/seller")
async def admin_seller(request: Request):
    require_admin(request)
    body = await request.json()
    action = {"approve": "approved", "block": "blocked", "unblock": "approved"}.get(body.get("action"))
    contact = str(body.get("contact") or "")
    if not action or not contact:
        raise HTTPException(status_code=400, detail="Unknown action")
    return {"ok": True, "changed": db.decide_seller(contact, action)}


@app.post("/api/admin/reset")
async def admin_reset(request: Request):
    """Seller forgot the password: the admin makes a temporary one and tells them on WhatsApp."""
    require_admin(request)
    contact = str((await request.json()).get("contact") or "")
    if db.account(contact) is None:
        raise HTTPException(status_code=404, detail="No account for this number")
    import secrets
    temp = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(10))
    db.set_password(contact, temp)
    return {"password": temp}


@app.post("/api/admin/product")
async def admin_product_action(request: Request):
    require_admin(request)
    body = await request.json()
    try:
        product_id = int(body.get("id"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Unknown product")
    action = body.get("action")
    if action == "keep":
        db.close_reports(product_id, restore=True)
    elif action == "remove":
        db.close_reports(product_id, restore=False)
    elif action == "hide":
        db.set_status(product_id, "hidden")
    else:
        raise HTTPException(status_code=400, detail="Unknown action")
    return {"ok": True}


@app.get("/media/{name}")
def media(name: str):
    path = (media_dir() / name).resolve()
    if path.parent != media_dir().resolve() or not path.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(path)


AI_DIR = os.path.join(os.path.dirname(__file__), "static", "ai")
AI_FILES = {"ort.wasm.min.js": "text/javascript", "ort-wasm-simd-threaded.mjs": "text/javascript",
            "ort-wasm-simd-threaded.wasm": "application/wasm", "u2netp.onnx": "application/octet-stream"}


@app.get("/ai/{name}")
def ai_file(name: str, request: Request):
    """The small background-removal model and its runtime. They run on the seller's own phone,
    so the free server is not slowed down. The big runtime file is kept gzipped."""
    if name not in AI_FILES:
        raise HTTPException(status_code=404)
    cache = {"Cache-Control": "public, max-age=2592000"}
    if name.endswith(".wasm"):
        gz = os.path.join(AI_DIR, name + ".gz")
        if "gzip" in request.headers.get("accept-encoding", ""):
            return FileResponse(gz, media_type=AI_FILES[name], headers={**cache, "Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
        import gzip
        with open(gz, "rb") as f:
            return Response(gzip.decompress(f.read()), media_type=AI_FILES[name], headers=cache)
    return FileResponse(os.path.join(AI_DIR, name), media_type=AI_FILES[name], headers=cache)


@app.get("/health")
def health():
    from . import backup
    return {"ok": True, "ai": bool(os.getenv("OPENAI_API_KEY")), "backup": backup.status()}


@app.on_event("startup")
def keep_saved_copy() -> None:
    from . import backup
    backup.start("souq", Path(os.getenv("DATABASE_PATH", "data/souq.db")), media_dir())


@app.on_event("shutdown")
def save_before_stop() -> None:
    from . import backup
    backup.save("souq", Path(os.getenv("DATABASE_PATH", "data/souq.db")), media_dir())


@app.on_event("startup")
def keep_awake() -> None:
    """Render's free plan stops the server after 15 quiet minutes and its disk is wiped, so the
    sellers' products and reports would be lost. A light request to our own address every
    10 minutes keeps it running. Turn it off with KEEP_AWAKE=off."""
    url = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    if not url or os.getenv("KEEP_AWAKE", "on") == "off":
        return

    def loop() -> None:
        import httpx
        while True:
            time.sleep(600)
            try:
                httpx.get(url + "/health", timeout=20)
            except Exception:
                pass

    threading.Thread(target=loop, name="keep-awake", daemon=True).start()
