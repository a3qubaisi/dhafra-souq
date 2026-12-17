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
    "crafts": ("Handmade", "صناعات يدوية"),
    "perfume": ("Perfume & oud", "عطور وعود"),
    "farm": ("Ezba produce", "منتجات العزب"),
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
    "farm": ["vegetable", "tomato", "cucumber", "milk", "egg", "farm", "ezba", "camel milk", "عزبة", "عزب", "حلال", "نوق", "بوش", "لبن", "روب", "سمن",
             "خضار", "طماط", "خيار", "حليب", "بيض", "مزرعة"],
    "food": ["luqaimat", "bread", "regag", "harees", "sweets", "cake", "coffee",
             "لقيمات", "خبز", "رقاق", "هريس", "حلويات", "قهوة", "بلاليط"],
}



def search_words() -> dict[str, list[str]]:
    """Words that point to each section. Every section in CATEGORIES is included automatically,
    so a new section the owner adds is understood by the assistant by its own name."""
    out = {}
    for cat, (en, ar) in CATEGORIES.items():
        if cat == "other":
            continue
        words = list(KEYWORDS.get(cat, []))
        for name in (en, ar):
            for w in re.split(r"[\s&،,/]+| و", name.lower()):
                w = w.strip()
                if w.startswith("و") and len(w) > 3:
                    w = w[1:]
                if len(w) >= 3 and w != "and" and w not in words:
                    words.append(w)
        out[cat] = words
    return out


# Words that name a whole section ("تمر" = all dates). Any other word that appears in a product's
# own name ("سدو", "خوص", "رطب", "بوش") names that product, so only matching products are shown.
SECTION_EXTRA = ["تمر", "date", "dates", "tamr", "عسل", "honey", "عطر", "عطور", "عود", "oud", "perfume",
                 "حرف", "craft", "crafts", "handmade", "يدوي", "يدوية", "اكل", "أكل", "حلويات", "حلو", "food",
                 "sweets", "عزب", "عزبة", "farm", "جولة", "جوله", "جولات", "tour", "tours", "تجارب", "تجربة",
                 "experience", "experiences", "رحلة", "رحلات", "منتجات", "products"]
STOP_WORDS = ["ابا", "ابي", "أبي", "أبا", "ابغى", "أبغى", "ابغي", "ابغا", "اريد", "أريد", "عندكم", "عندك", "ممكن",
              "شي", "شيء", "لو", "سمحت", "want", "need", "have", "show", "please", "some", "the", "for", "any",
              "looking", "عطني", "عطوني", "ودي", "بغيت", "محتاج", "نبي", "نبا", "شو", "وش", "ايش", "about"]


def section_words() -> list[str]:
    out = set(SECTION_EXTRA)
    for cat, (en, ar) in CATEGORIES.items():
        for w in re.split(r"[\s&،,/]+| و", (en + " " + ar).lower()):
            w = w.strip()
            out.add(w[1:] if w.startswith("و") and len(w) > 3 else w)
    return sorted(w for w in out if len(w) >= 2)


def _variants(t: str) -> list[str]:
    out = [t]
    for pre in ("وال", "بال", "لل", "ال", "و", "ب"):
        if t.startswith(pre) and len(t) - len(pre) >= 3:
            out.append(t[len(pre):])
    return out


ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

SYSTEM_PROMPT = (
    "You help family businesses and farms in Al Dhafra, Abu Dhabi, sell to visitors. "
    "From the seller's message (and photo if given) write a short, honest product listing. "
    "Reply with JSON only: {\"name_en\": short name, \"name_ar\": short Arabic name, "
    "\"description_en\": 1-2 sentences, \"description_ar\": the same in Arabic, "
    "\"price_aed\": number or null if no price was given, \"unit\": e.g. \"1 kg\" or \"\", "
    f"\"category\": one of {list(CATEGORIES)}, "
    "\"tip_en\": one short sentence on when or how people usually enjoy or use this kind of "
    "product (season, serving, care), \"tip_ar\": the same in Arabic}. "
    "Never invent prices, health claims or awards that the seller did not state. "
    "The tip is general knowledge about the product type, never a claim about this seller."
)

CAT_TIPS = {   # safe, general fallbacks when the AI is not available
    "dates": ("يُقدَّم مع القهوة العربية، وموسم الرطب في الصيف.", "Served with Arabic coffee; fresh rutab season is summer."),
    "honey": ("يُحفظ في مكان جاف بعيداً عن الحرارة.", "Keep it in a dry place away from heat."),
    "perfume": ("البخور والعود لتطييب البيت والملابس واستقبال الضيوف.", "Oud and bakhoor perfume homes and clothes, especially for guests."),
    "crafts": ("شغل يدوي، وكل قطعة تختلف شوي عن الثانية.", "Handmade, so every piece is a little different."),
    "food": ("أطيب لين يُؤكل طازج.", "Best enjoyed fresh."),
    "farm": ("طازج من العزبة، والأفضل يُستخدم خلال أيام.", "Fresh from the ezba; best used within a few days."),
    "experience": ("احجز موعدك مسبقاً على الواتساب.", "Book your time ahead on WhatsApp."),
    "other": ("", ""),
}

GIFT_WORDS = ["هدية", "هدايا", "بوكس", "صندوق", "gift", "box", "present", "hamper",
              "ميزانية", "ميزانيه", "ميزانيتي", "budget"]
DELIVERY_WORDS = ["توصيل", "شحن", "للبيت", "البيت", "deliver", "shipping", "ship", "home"]


def _client():
    if not os.getenv("OPENAI_API_KEY"):
        return None
    from openai import OpenAI
    return OpenAI()


def shop_english(shop: str) -> str | None:
    """English name of a shop or farm for English visitors ("مزرعة الظفرة للتمور" → "Al Dhafra Dates Farm").
    Latin names stay as they are; without AI an Arabic name is kept as the seller wrote it."""
    shop = " ".join(str(shop or "").split())[:60]
    if not shop:
        return None
    if not re.search(r"[\u0600-\u06FF]", shop):
        return shop
    client = _client()
    if client is None:
        return None
    try:
        resp = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0,
            messages=[{"role": "system", "content": "Give the English name of this UAE shop, farm or family business, "
                       "as it would appear on an English sign (translate common words, transliterate proper names, "
                       "e.g. مزرعة الظفرة للتمور → Al Dhafra Dates Farm, بيت السدو → Bait Al Sadu). Reply with the name only."},
                      {"role": "user", "content": shop}])
        out = " ".join((resp.choices[0].message.content or "").replace('"', "").split())[:60]
        return out if out and not re.search(r"[\u0600-\u06FF]", out) else None
    except Exception as exc:
        log.warning("Shop name translation failed: %s", exc)
        return None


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
        "tip_ar": CAT_TIPS[category][0],
        "tip_en": CAT_TIPS[category][1],
    }


def _clean(result: dict, text: str) -> dict:
    base = rule_listing(text)
    out = {}
    for key in ("name_en", "name_ar", "description_en", "description_ar", "unit"):
        value = result.get(key)
        out[key] = str(value).strip()[:400] if value else base[key]
    out["category"] = result.get("category") if result.get("category") in CATEGORIES \
        else base["category"]
    for key, i in (("tip_ar", 0), ("tip_en", 1)):
        value = result.get(key)
        out[key] = str(value).strip()[:200] if value else CAT_TIPS[out["category"]][i]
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


# ---------------------------------------------------------------------------
# Rewrite a description in a style the seller picks (same facts, new words).

STYLES = {
    "short": "Make it one short, punchy sentence.",
    "heritage": "Tell it warmly with its Emirati heritage: where it comes from and how it is made, "
                "using only what the text already says.",
    "tourist": "Explain it simply for a foreign visitor who has never seen this product.",
}


def rewrite(listing: dict, style: str) -> dict:
    client = _client()
    keep = {"description_ar": listing.get("description_ar", ""), "description_en": listing.get("description_en", "")}
    if client is None or style not in STYLES:
        if style == "short":
            for k, v in keep.items():
                keep[k] = re.split(r"(?<=[.!؟?])\s", v.strip())[0] if v else v
        return keep
    prompt = ("Rewrite this product description. " + STYLES[style] + " Keep every fact (price, "
              "quantity, origin) exactly; add no new facts, prices, health claims or awards. "
              "Reply JSON only: {\"description_ar\": Arabic (Emirati-friendly), \"description_en\": English}.")
    try:
        resp = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), response_format={"type": "json_object"},
            temperature=0.4,
            messages=[{"role": "system", "content": prompt},
                      {"role": "user", "content": json.dumps({k: listing.get(k, "") for k in
                       ("name_ar", "name_en", "description_ar", "description_en", "unit")}, ensure_ascii=False)}])
        out = json.loads(resp.choices[0].message.content or "{}")
        return {k: (str(out.get(k)).strip()[:400] if out.get(k) else keep[k]) for k in keep}
    except Exception as exc:
        log.warning("Rewrite failed: %s", exc)
        return keep


# ---------------------------------------------------------------------------
# AI Support — the shopping assistant. Answers only from the souq's own products.

def _norm(text: str) -> str:
    return (text or "").translate(ARABIC_DIGITS).lower()


def _gift_box(pool: list[dict], score, limit: float) -> list[dict]:
    """2-4 products from different sections that use as much of the budget as possible (never over it)."""
    from itertools import combinations
    priced = sorted([p for p in pool if p.get("price_aed") and p["price_aed"] <= limit],
                    key=lambda p: (-score(p), -p["price_aed"]))[:40]
    best, key = [], None
    for n in (2, 3, 4):
        for combo in combinations(priced, n):
            if len({p.get("category") for p in combo}) < n:
                continue
            total = sum(p["price_aed"] for p in combo)
            if total > limit:
                continue
            k = (round(total, 2), sum(score(p) for p in combo), -n)
            if key is None or k > key:
                best, key = list(combo), k
    if not best and priced:
        best = [max(priced, key=lambda p: (p["price_aed"], score(p)))]
    return best


def ask_rules(question: str, products: list[dict], lang: str = "ar") -> dict:
    """Works without AI or internet; the same logic runs in the browser for offline use."""
    q = _norm(question)
    m = re.search(r"(\d+(?:\.\d+)?)", q)
    budget = float(m.group(1)) if m else None
    gift = any(w in q for w in GIFT_WORDS)
    delivery = any(w in q for w in DELIVERY_WORDS)
    cats = [c for c, words in search_words().items() if any(w in q for w in words)]
    tokens = [t for t in re.split(r"[^\w]+", q) if len(t) >= 3 and not t.isdigit()]

    def score(p):
        text = _norm(" ".join(str(p.get(k) or "") for k in ("name_ar", "name_en", "description_ar", "description_en", "shop")))
        return (2 if p.get("category") in cats else 0) + sum(1 for t in tokens if t in text)

    pool = [p for p in products if p.get("price_aed") is not None or not gift]
    if delivery:
        pool = [p for p in pool if p.get("avail") in ("delivery", "both")]
    base = list(pool)
    matched = [p for p in pool if score(p) > 0]
    if cats or (matched and not gift):
        pool = matched or pool
    if cats and not gift:
        # A named section wins: "تمر" in a camel tour's description must not pull the tour into a dates answer.
        def named(p):
            name = _norm(" ".join(str(p.get(k) or "") for k in ("name_ar", "name_en")))
            return any(t in name for t in tokens)
        pool = [p for p in pool if p.get("category") in cats or named(p)] or pool
    if not gift:
        general, extra = set(section_words()), GIFT_WORDS + DELIVERY_WORDS
        spec = [t for t in tokens if t not in STOP_WORDS and not any(v in general for v in _variants(t))
                and not any(w in t for w in extra)]

        def by_name(p):
            name = _norm(" ".join(str(p.get(k) or "") for k in ("name_ar", "name_en")))
            return sum(1 for t in spec if any(v in name for v in _variants(t)))
        best = max([by_name(p) for p in base] or [0])
        if best:
            pool = [p for p in base if by_name(p) == best]
    pool.sort(key=lambda p: (-score(p), p.get("price_aed") or 0))
    ar = lang != "en"
    if not gift:
        about = date_answer(question, products, ar)
        if about:
            return about
    if gift:
        limit = budget or 300
        box = _gift_box(pool, score, limit)
        total = sum(p.get("price_aed") or 0 for p in box)
        if not box:
            cheapest = min((p["price_aed"] for p in pool if p.get("price_aed")), default=None)
            msg = (f"ما لقيت منتجات داخل {limit:g} درهم. أرخص منتج بـ {cheapest:g} درهم." if ar else
                   f"I couldn't find products within AED {limit:g}. The cheapest item is AED {cheapest:g}.") \
                if cheapest else ("ما في منتجات بأسعار للحين." if ar else "No priced products yet.")
            return {"answer": msg, "product_ids": [], "bundle_ids": []}
        if len(box) == 1:
            msg = (f"لقيت لك منتج واحد ضمن ميزانيتك: {total:g} درهم من {limit:g}." if ar else
                   f"I found one product within your budget: AED {total:g} of {limit:g}.")
        else:
            msg = (f"جهزت لك {'منتجين' if len(box) == 2 else f'{len(box)} منتجات'} من أقسام مختلفة، المجموع {total:g} درهم من ميزانيتك {limit:g}."
                   if ar else f"Here are {len(box)} products from different sections: AED {total:g} of your AED {limit:g}.")
        return {"answer": msg, "product_ids": [p["id"] for p in box], "bundle_ids": [p["id"] for p in box]}
    if budget is not None:
        pool = [p for p in pool if p.get("price_aed") is None or p["price_aed"] <= budget]
    picks = pool[:5]
    if not picks:
        return {"answer": "ما لقيت شي يطابق طلبك. جرّب كلمة ثانية أو تصفّح الأقسام." if ar else
                "I couldn't find a match. Try another word or browse the categories.",
                "product_ids": [], "bundle_ids": []}
    extra = (" وكلها فيها توصيل للبيت." if ar else " All offer home delivery.") if delivery else ""
    if len(picks) == 1:
        msg = (f"لقيت لك منتج واحد يناسب طلبك.{extra}" if ar else f"I found one product for you.{extra}")
    else:
        msg = (f"لقيت لك {len(picks)} منتجات تناسب طلبك.{extra}" if ar else f"I found {len(picks)} products for you.{extra}")
    return {"answer": msg, "product_ids": [p["id"] for p in picks], "bundle_ids": []}


VARIETY_LIST_WORDS = ["اصناف التمور", "أصناف التمور", "انواع التمور", "أنواع التمور", "اصناف التمر", "أصناف التمر",
                      "انواع التمر", "أنواع التمر", "date varieties", "types of dates", "kinds of dates", "dates varieties"]


def date_answer(question: str, products: list[dict], ar: bool):
    """Answers about the date varieties of Al Dhafra, with the sellers' matching products."""
    from . import dates
    q = _norm(question)
    dated = [p for p in products if p.get("category") == "dates"]
    if any(_norm(w) in q for w in VARIETY_LIST_WORDS):
        names = "، ".join(f"{a} ({len([v for v in dates.VARIETIES if v[3] == k])})" for k, (a, e, i) in dates.TYPES.items()) if ar \
            else ", ".join(f"{e} ({len([v for v in dates.VARIETIES if v[3] == k])})" for k, (a, e, i) in dates.TYPES.items())
        msg = (f"تمور الظفرة {len(dates.VARIETIES)} صنف في 4 أقسام: {names}. اسألني عن أي صنف، مثلاً: شو هو الخنيزي؟"
               if ar else f"Al Dhafra has {len(dates.VARIETIES)} date varieties in 4 groups: {names}. "
                          "Ask me about any of them, e.g. what is Khenaizi?")
        return {"answer": msg, "product_ids": [p["id"] for p in dated[:5]], "bundle_ids": []}
    v = dates.variety_in(question)
    if not v:
        return None
    key, var_ar, var_en, ty, d_ar, d_en, _w = v
    t_ar, t_en, _i = dates.TYPES[ty]
    def kin(k):   # "khalas" and "khalas_rutab" are the same variety, fresh or dried
        return bool(k) and (k == key or k.startswith(key + "_") or key.startswith(k + "_"))
    same = [p for p in dated if kin(dates.place(p)[0])]
    near = [p for p in dated if p not in same and dates.place(p)[1] == ty]
    picks = (same + near)[:5]
    head = f"{var_ar} ({t_ar}): {d_ar}" if ar else f"{var_en} ({t_en}): {d_en}"
    if same:
        tail = (" متوفر عند البائعين، شوفه تحت." if ar else " Available from our sellers, see below.")
    elif near:
        tail = (f" ما في {var_ar} للحين، بس هذي من نفس القسم." if ar else f" No {var_en} listed yet, but here are others from the same group.")
    else:
        tail = (" ما في بائع منزّله للحين." if ar else " No seller has listed it yet.")
    return {"answer": head + tail, "product_ids": [p["id"] for p in picks], "bundle_ids": []}


ASK_PROMPT = (
    "You are AI Support (المساعد الذكي), the friendly shopping assistant of Dhafra Souq, a heritage market in Al Dhafra, UAE. "
    "Answer in {lang}; if Arabic, use warm, simple Emirati dialect. Use ONLY the products in the catalog "
    "JSON (never invent products, prices, sellers, opening hours or events). Keep answers under 60 words. "
    "For a budget, choose 2-4 products from different categories whose prices add up to no more than "
    "the visitor's budget. If something isn't in the catalog, say so kindly. "
    "Reply JSON only: {{\"answer\": text, \"product_ids\": [ids to show], \"bundle_ids\": [ids in the budget set, or []]}}."
)


VOICE_HINT = (" This answer will be read aloud in a live voice chat: talk like a friendly person, in short natural "
              "sentences, say each product's name and price, no lists, no emojis, and end with one short follow-up "
              "question (in Arabic e.g. \"تبي شي ثاني؟\").")


def _history(history) -> list[dict]:
    """Earlier turns of this chat (newest last), so follow-ups like "كم سعره؟" make sense."""
    out = []
    for turn in (history or [])[-6:]:
        if isinstance(turn, dict) and turn.get("role") in ("user", "assistant") and str(turn.get("text") or "").strip():
            out.append({"role": turn["role"], "content": str(turn["text"]).strip()[:400]})
    return out


FOLLOW_UP = re.compile(r"^(كم|بكم|وكم|سعره|سعرها|سعر|عنه|عنها|منه|منها|هذا|هذي|اياه|ايش هو|شو هو|وش هو|يوصل|توصيل|"
                       r"how much|price|is it|does it|and the|what about)", re.I)


def follow_up(question: str, history) -> str:
    """Without AI, "كم سعره؟" alone means nothing: join it to the visitor's previous question."""
    q = (question or "").strip()
    prev = [t.get("text", "") for t in (history or []) if isinstance(t, dict) and t.get("role") == "user"]
    if prev and len(q.split()) <= 4 and FOLLOW_UP.search(q):
        return f"{str(prev[-1])[:200]} {q}"
    return q


def ask(question: str, products: list[dict], lang: str = "ar", history=None, voice: bool = False) -> dict:
    client = _client()
    if any(w in _norm(follow_up(question, history)) for w in GIFT_WORDS):
        client = None     # a box within a budget is built by the code: exact sums, the budget well used
    if client is None or not products:
        return {**ask_rules(follow_up(question, history), products, lang), "source": "rules"}
    catalog = [{k: p.get(k) for k in ("id", "name_ar", "name_en", "price_aed", "unit", "category", "avail", "shop")}
               | {"about": (p.get("description_en") or "")[:120]} for p in products[:80]]
    try:
        resp = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), response_format={"type": "json_object"},
            temperature=0.3,
            messages=[{"role": "system", "content": ASK_PROMPT.format(lang="English" if lang == "en" else "Arabic")
                       + (VOICE_HINT if voice else "")
                       + " You may explain the date varieties below even when no seller lists them yet.\n"
                       + __import__("app.dates", fromlist=["prompt_text"]).prompt_text()},
                      {"role": "user", "content": "Catalog: " + json.dumps(catalog, ensure_ascii=False)},
                      {"role": "assistant", "content": "{\"answer\": \"OK\", \"product_ids\": [], \"bundle_ids\": []}"},
                      *_history(history),
                      {"role": "user", "content": "Visitor: " + question[:500]}])
        out = json.loads(resp.choices[0].message.content or "{}")
        ids = {p["id"] for p in products}
        clean = lambda xs: [int(x) for x in (xs or []) if str(x).isdigit() and int(x) in ids][:6]
        answer = str(out.get("answer") or "").strip()[:600]
        if not answer:
            raise ValueError("empty answer")
        return {"answer": answer, "product_ids": clean(out.get("product_ids")),
                "bundle_ids": clean(out.get("bundle_ids")), "source": "ai"}
    except Exception as exc:
        log.warning("Ask failed, using rules: %s", exc)
        return {**ask_rules(follow_up(question, history), products, lang), "source": "rules"}
