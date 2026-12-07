"""AI that turns a producer's voice note, photo or message into a bilingual listing.

Uses OpenAI when OPENAI_API_KEY is set; otherwise simple rules keep it working offline.
"""
import base64
import io
import json
import logging
import os
import re

log = logging.getLogger(__name__)

CATEGORIES = {
    "dates": ("Dates", "تمور"),
    "honey": ("Honey", "عسل"),
    "food": ("Food & sweets", "أطعمة وحلويات"),
    "crafts": ("Crafts & Sadu", "حرف وسدو"),
    "perfume": ("Perfume & oud", "عطور وعود"),
    "farm": ("Farm produce", "منتجات المزارع"),
    "experience": ("Experiences & tours", "تجارب وجولات"),
    "other": ("Other", "أخرى"),
}

KEYWORDS = {
    "dates": ["date", "dates", "khalas", "tamr", "تمر", "تمور", "رطب", "خلاص", "خنيزي", "دبس"],
    "honey": ["honey", "sidr", "samar", "عسل", "سدر", "سمر"],
    "perfume": ["perfume", "oud", "bakhoor", "incense", "عطر", "عود", "بخور", "دخون"],
    "crafts": ["sadu", "craft", "weav", "handmade", "talli", "سدو", "حرف", "يدوي", "تلي", "خوص"],
    "experience": ["tour", "trip", "camel ride", "camp", "safari", "falcon", "guide",
                   "جولة", "رحلة", "مخيم", "سفاري", "صقر", "ركوب الهجن", "مرشد"],
    "farm": ["vegetable", "tomato", "cucumber", "milk", "egg", "farm",
             "خضار", "طماط", "خيار", "حليب", "بيض", "مزرعة"],
    "food": ["luqaimat", "bread", "regag", "harees", "sweets", "cake", "coffee",
             "لقيمات", "خبز", "رقاق", "هريس", "حلويات", "قهوة", "بلاليط"],
}

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

SYSTEM_PROMPT = (
    "You help family businesses and farms in Al Dhafra, Abu Dhabi, sell to visitors. "
    "From the seller's message (and photo if given) write a short, honest product listing. "
    "Reply with JSON only: {\"name_en\": short name, \"name_ar\": short Arabic name, "
    "\"description_en\": 1-2 sentences, \"description_ar\": the same in Arabic, "
    "\"price_aed\": number or null if no price was given, \"unit\": e.g. \"1 kg\" or \"\", "
    f"\"category\": one of {list(CATEGORIES)}}}. "
    "Never invent prices, health claims or awards that the seller did not state."
)


def _client():
    if not os.getenv("OPENAI_API_KEY"):
        return None
    from openai import OpenAI
    return OpenAI()


def audio_ext(content_type: str) -> str:
    """File extension Whisper understands, from e.g. 'audio/webm;codecs=opus'."""
    sub = (content_type or "").split(";")[0].split("/")[-1].strip().lower()
    return {"mpeg": "mp3", "x-m4a": "m4a", "aac": "m4a", "": "ogg"}.get(sub, sub)


def transcribe(audio: bytes, content_type: str = "audio/ogg") -> str:
    client = _client()
    if client is None or not audio:
        return ""
    buf = io.BytesIO(audio)
    buf.name = f"voice.{audio_ext(content_type)}"
    try:
        result = client.audio.transcriptions.create(
            model=os.getenv("OPENAI_TRANSCRIBE_MODEL", "whisper-1"), file=buf)
        return (result.text or "").strip()
    except Exception as exc:
        log.warning("Transcription failed: %s", exc)
        return ""


def find_price(text: str):
    text = (text or "").translate(ARABIC_DIGITS)
    patterns = [r"(\d+(?:\.\d+)?)\s*(?:aed|dhs?|dirhams?|درهم|دراهم|د\.?إ)",
                r"(?:aed|dhs?|price|السعر|بسعر|ب)\s*:?\s*(\d+(?:\.\d+)?)"]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = float(match.group(1))
            return int(value) if value.is_integer() else value
    return None


def guess_category(text: str) -> str:
    lowered = (text or "").lower()
    for category, words in KEYWORDS.items():
        if any(word in lowered for word in words):
            return category
    return "other"


def rule_listing(text: str) -> dict:
    """Offline fallback: keep the seller's own words, find price and category."""
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    category = guess_category(clean)
    en_cat, ar_cat = CATEGORIES[category]
    has_arabic = bool(re.search(r"[؀-ۿ]", clean))
    first = re.split(r"[.,،\n]| - ", clean)[0][:60] if clean else ""
    return {
        "name_en": (first if first and not has_arabic else en_cat) or en_cat,
        "name_ar": (first if first and has_arabic else ar_cat) or ar_cat,
        "description_en": clean if clean and not has_arabic else f"{en_cat} from Al Dhafra.",
        "description_ar": clean if clean and has_arabic else f"{ar_cat} من الظفرة.",
        "price_aed": find_price(clean),
        "unit": "",
        "category": category,
    }


def _clean(result: dict, text: str) -> dict:
    base = rule_listing(text)
    out = {}
    for key in ("name_en", "name_ar", "description_en", "description_ar", "unit"):
        value = result.get(key)
        out[key] = str(value).strip()[:400] if value else base[key]
    out["category"] = result.get("category") if result.get("category") in CATEGORIES \
        else base["category"]
    price = result.get("price_aed")
    try:
        price = float(price) if price not in (None, "") else None
    except (TypeError, ValueError):
        price = None
    if price is not None and (price <= 0 or price > 100000):
        price = None
    # Only trust a price the seller actually wrote or said.
    stated = find_price(text)
    if price is None or stated is None:
        price = stated
    if isinstance(price, float) and price.is_integer():
        price = int(price)
    out["price_aed"] = price
    return out


def make_listing(text: str, image: bytes | None = None,
                 image_type: str = "image/jpeg") -> dict:
    client = _client()
    if client is None:
        return rule_listing(text)
    content = [{"type": "text", "text": text or "(photo only)"}]
    if image:
        data = base64.b64encode(image).decode()
        content.append({"type": "image_url",
                        "image_url": {"url": f"data:{image_type};base64,{data}"}})
    try:
        resp = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": SYSTEM_PROMPT},
                      {"role": "user", "content": content}],
            temperature=0.2,
        )
        return _clean(json.loads(resp.choices[0].message.content or "{}"), text)
    except Exception as exc:
        log.warning("AI listing failed, using rules: %s", exc)
        return rule_listing(text)
