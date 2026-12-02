"""Dhafra Souq: turn festival visitors into lasting customers for Al Dhafra sellers.

Seller flow on WhatsApp: send a photo + voice note or message -> AI writes a bilingual
listing -> seller replies YES -> live product page + QR code poster. Visitors scan the QR
at the festival (or browse later) and order straight from the seller on WhatsApp.
"""
import io
import logging
import os
from pathlib import Path

import qrcode
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from . import ai, db, pages, whatsapp

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Dhafra Souq")

HELP_TEXT = (
    "Dhafra Souq 🌴 sell to visitors, during the festival and after.\n"
    "1) Send a photo of your product with a voice note or message (name, price, details).\n"
    "2) Check the listing and reply YES to publish.\n"
    "MY = your products and visits · REMOVE 3 = hide product 3 · CANCEL = drop the draft\n\n"
    "سوق الظفرة 🌴 بِع لزوار الظفرة في المهرجان وبعده.\n"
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
            "Reply YES to publish, or send corrections. Your WhatsApp number will be on the "
            "page so visitors can order from you.\n"
            "أرسل نعم للنشر، أو أرسل التعديلات. سيظهر رقم واتسابك في الصفحة ليطلب منك الزوار.")


async def check_signature(request: Request) -> None:
    token = os.getenv("TWILIO_AUTH_TOKEN")
    if not token or os.getenv("VALIDATE_TWILIO_SIGNATURE", "1") == "0" or not base_url():
        return
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}
    if not whatsapp.valid_signature(base_url() + "/whatsapp", params,
                                    request.headers.get("X-Twilio-Signature", ""), token):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")


def save_photo(product_id: int, image: bytes, image_type: str) -> None:
    name = f"{product_id}.{'png' if 'png' in image_type else 'jpg'}"
    (media_dir() / name).write_bytes(image)
    db.set_photo(product_id, name)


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
    text = (Body or "").strip()
    command = text.upper()
    words = command.split()

    if command in ("SELL", "HELP", "HI", "HELLO", "بيع", "مساعدة", "مرحبا", "السلام عليكم"):
        return xml(HELP_TEXT)

    if command in YES:
        draft = db.latest_draft(From)
        if draft is None:
            return xml("No draft to publish. Send a photo and description first.\n"
                       "ما في مسودة. أرسل صورة ووصف المنتج أولاً.")
        db.set_status(draft["id"], "live")
        link = f"{base_url()}/p/{draft['id']}"
        return xml(f"🎉 Published! Your page: {link}\nQR poster to print: {link}/poster\n\n"
                   f"🎉 تم النشر! صفحتك: {link}\nملصق QR للطباعة: {link}/poster")

    if command in ("CANCEL", "إلغاء", "الغاء"):
        draft = db.latest_draft(From)
        if draft is not None:
            db.set_status(draft["id"], "cancelled")
        return xml("Draft deleted.\nتم حذف المسودة.")

    if command in ("MY", "منتجاتي"):
        items = db.producer_products(From)
        if not items:
            return xml("You have no live products yet.\nما عندك منتجات منشورة بعد.")
        lines = [f"#{p['id']} {p['name_en']} · 👀 {p['views']} · 📷 {p['scans']} · "
                 f"🛒 {p['order_clicks']}\n{base_url()}/p/{p['id']}" for p in items]
        return xml("Your products (views · QR scans · order requests):\n"
                   "منتجاتك (مشاهدات · مسح · طلبات):\n" + "\n".join(lines))

    if len(words) == 2 and words[0] in ("REMOVE", "حذف") and words[1].isdigit():
        if db.set_status(int(words[1]), "hidden", producer=From):
            return xml(f"Product #{words[1]} hidden.\nتم إخفاء المنتج رقم {words[1]}.")
        return xml("That product isn't yours or doesn't exist.\nالمنتج غير موجود أو ليس لك.")

    image, image_type = None, "image/jpeg"
    if NumMedia and MediaUrl0:
        try:
            media = whatsapp.fetch_media(MediaUrl0)
        except Exception as exc:
            logging.warning("Could not download media: %s", exc)
            media = b""
        ctype = MediaContentType0 or ""
        if ctype.startswith("audio"):
            text = f"{text} {ai.transcribe(media, ctype)}".strip()
        elif ctype.startswith("image") and media:
            image, image_type = media, ctype

    if not text and image is None:
        return xml(HELP_TEXT)

    draft = db.latest_draft(From)
    if draft is not None and image is not None and not text:
        save_photo(draft["id"], image, image_type)  # photo sent after the description
    elif draft is not None and image is None:
        combined = f"{draft['source_text'] or ''}\n{text}".strip()  # a correction
        db.update_draft(draft["id"], combined, ai.make_listing(combined))
    else:
        if draft is not None:
            db.set_status(draft["id"], "cancelled")
        new_id = db.create_draft(From, text, ai.make_listing(text, image, image_type))
        if image is not None:
            save_photo(new_id, image, image_type)
        draft = {"id": new_id}
    return xml(preview(db.get(draft["id"])))


@app.get("/", response_class=HTMLResponse)
def home(category: str | None = None):
    if category not in ai.CATEGORIES:
        category = None
    return pages.catalog(db.live_products(category), db.stats(), category)


def live_or_404(product_id: int):
    p = db.get(product_id)
    if p is None or p["status"] != "live":
        raise HTTPException(status_code=404, detail="Product not found")
    return p


@app.get("/p/{product_id}", response_class=HTMLResponse)
def product_page(product_id: int, src: str | None = None):
    p = live_or_404(product_id)
    db.bump(product_id, "scans" if src == "qr" else "views")
    return pages.product(p)


@app.get("/p/{product_id}/order")
def order(product_id: int, request: Request):
    p = live_or_404(product_id)
    db.bump(product_id, "order_clicks")
    page_url = f"{base_url() or str(request.base_url).rstrip('/')}/p/{product_id}"
    return RedirectResponse(pages.whatsapp_order_link(p["producer"], p, page_url),
                            status_code=303)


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


@app.get("/api/stats")
def api_stats():
    return db.stats()


@app.get("/api/products")
def api_products():
    return [{k: p[k] for k in p.keys() if k not in ("producer", "source_text")}
            for p in db.live_products()]


@app.get("/media/{name}")
def media(name: str):
    path = (media_dir() / name).resolve()
    if path.parent != media_dir().resolve() or not path.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(path)


@app.get("/health")
def health():
    return {"ok": True, "ai": bool(os.getenv("OPENAI_API_KEY"))}
