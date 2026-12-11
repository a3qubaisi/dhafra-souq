"""Date varieties of Al Dhafra: the four sub-sections of the dates section and the
varieties the assistant knows. A seller's dates product is placed by its own name,
so nothing extra is asked from the seller."""
from __future__ import annotations

import re

# sub-section key -> (Arabic, English, icon)
TYPES = {
    "dates": ("تمور", "Dates", "🌴"),
    "rutab": ("رطب", "Fresh rutab", "✨"),
    "sah": ("سح / تمور مجففة", "Pressed Sah", "📦"),
    "heritage": ("أصناف تراثية", "Heritage varieties", "🏺"),
}

# key, Arabic, English, sub-section, Arabic description, English description, extra words
VARIETIES = [
    ("khalas", "خلاص", "Khalas", "dates",
     "ذهبي كهرماني، متوسط الحجم، لامع وشبه شفاف، من أفخر الأصناف.",
     "Golden-amber, medium, glossy and translucent premium variety.", ["khalas", "خلاص"]),
    ("fard", "فرض", "Fard", "dates",
     "بني محمر غامق، نحيف، من التمور الإماراتية الكلاسيكية.",
     "Deep dark brownish-red, slender, classic Emirati dates.", ["fard", "فرض"]),
    ("medjool", "مجدول", "Medjool", "dates",
     "كبير جداً، مجعّد وممتلئ، بلون الكراميل الغامق.",
     "Very large, wrinkly, plump dark caramel dates.", ["medjool", "majdool", "مجدول", "مجهول"]),
    ("boumaan", "بومعان", "Bou Ma'an", "heritage",
     "ممتلئ ومدوّر، لونه ذهبي مصفر كهرماني.",
     "Plump, rounded, golden-yellowish amber variety.", ["bou maan", "boumaan", "بومعان", "بو معان"]),
    ("lulu", "لولو", "Lulu", "dates",
     "صغير ومدوّر، بني محمر غامق، متماسك ولامع.",
     "Small, dark round reddish-brown dates, compact and glossy.", ["lulu", "لولو"]),
    ("dabbas", "دباس", "Dabbas", "heritage",
     "طويل بني ذهبي، صنف تاريخي مشهور في الظفرة.",
     "Elongated golden-brown, historical variety famous in Al Dhafra.", ["dabbas", "دباس"]),
    ("khenaizi", "خنيزي", "Khenaizi", "dates",
     "غني، أحمر مسود غامق جداً، طري وممتلئ.",
     "Rich, very dark reddish-black, soft and plump.", ["khenaizi", "khunaizi", "خنيزي"]),
    ("shishi", "شيشي", "Shishi", "dates",
     "متوسط بلونين، كهرماني بني، حلو ومطّاط.",
     "Medium dual-tone, amber-brown, sweet and chewy.", ["shishi", "شيشي"]),
    ("nabtat_saif", "نبتة سيف", "Nabtat Saif", "dates",
     "طويل ونحيف، كهرماني ذهبي، من الأصناف الفاخرة.",
     "Long, slender amber-golden premium dates.", ["nabtat saif", "نبتة سيف", "نبت سيف"]),
    ("barhi_rutab", "رطب برحي", "Barhi Rutab", "rutab",
     "رطب طازج نصف ناضج، ذهبي مصفر وممتلئ.",
     "Fresh semi-ripe golden-yellow plump rutab dates.", ["barhi rutab", "رطب برحي"]),
    ("khalas_rutab", "رطب خلاص", "Khalas Rutab", "rutab",
     "رطب نصف ناضج، لونه عسلي ذهبي وكهرماني.",
     "Half-ripe, honey-gold and amber fresh rutab.", ["khalas rutab", "رطب خلاص"]),
    ("khenaizi_rutab", "رطب خنيزي", "Khenaizi Rutab", "rutab",
     "رطب مميز أحمر غامق، طازج وعصيري.",
     "Distinct reddish-dark fresh succulent rutab.", ["khenaizi rutab", "رطب خنيزي"]),
    ("dhafra_sah", "سح الظفرة", "Dhafra Sah", "sah",
     "تمر تقليدي غامق، مجفف ومكبوس ومتماسك.",
     "Traditional dark dried, pressed compact Sah dates.", ["dhafra sah", "سح الظفرة"]),
    ("fard_sah", "سح فرض", "Fard Sah", "sah",
     "سح تقليدي كثيف، غامق ومكبوس ومجفف.",
     "Dense, dark pressed dried traditional Sah.", ["fard sah", "سح فرض"]),
    ("hilali", "هلالي", "Hilali", "heritage",
     "مدوّر، ذهبي مصفر، ينضج آخر الموسم.",
     "Round, golden-yellow late-season variety.", ["hilali", "هلالي"]),
    ("khasab", "خصاب", "Khasab", "heritage",
     "أحمر قرمزي غامق، طويل.",
     "Deep reddish-crimson, elongated dates.", ["khasab", "خصاب"]),
    ("jash_habash", "جش حبش", "Jash Habash", "heritage",
     "تمر إماراتي تقليدي، أصفر كهرماني.",
     "Traditional Emirati yellow-amber dates.", ["jash habash", "جش حبش"]),
    ("maktoumi", "مكتومي", "Maktoumi", "dates",
     "بني ذهبي غامق، طري وغني ومطّاط.",
     "Soft, dark golden-brown, rich and chewy.", ["maktoumi", "مكتومي"]),
    ("naghal", "نغّال", "Naghal", "heritage",
     "طويل، ذهبي كهرماني، من أول الموسم.",
     "Early-season elongated golden-amber variety.", ["naghal", "نغال", "نغّال"]),
    ("barhi", "برحي", "Barhi", "dates",
     "مدوّر، عسلي كهرماني غني، ناضج.",
     "Rounded, rich honey-amber ripe dates.", ["barhi", "برحي"]),
]

_ALIASES = sorted(((w, v[0]) for v in VARIETIES for w in v[6]), key=lambda x: -len(x[0]))
BY_KEY = {v[0]: v for v in VARIETIES}


def _norm(text: str) -> str:
    text = (text or "").lower().replace("ّ", "").replace("ـ", "")
    return re.sub(r"\s+", " ", text)


def variety_in(text: str):
    """The variety named in a piece of text (longest name wins: "رطب خلاص" before "خلاص")."""
    t = _norm(text)
    for word, key in _ALIASES:
        if _norm(word) in t:
            return BY_KEY[key]
    return None


def place(p) -> tuple[str | None, str | None]:
    """(variety key, sub-section key) for a dates product; (None, None) for anything else."""
    keys = p.keys() if hasattr(p, "keys") else p
    if (p["category"] if "category" in keys else None) != "dates":
        return None, None
    name = " ".join(str(p[k] or "") for k in ("name_ar", "name_en") if k in keys)
    v = variety_in(name)
    if v:
        return v[0], v[3]
    t = _norm(name)
    if "رطب" in t or "rutab" in t or "ruttab" in t:
        return None, "rutab"
    if re.search(r"(^|\s)سح(\s|$)", t) or "sah" in t.split():
        return None, "sah"
    return None, "dates"


def public_list() -> list[dict]:
    """Varieties for the page's assistant data."""
    return [{"id": k, "ar": ar, "en": en, "type": ty, "desc_ar": da, "desc_en": de, "words": words}
            for k, ar, en, ty, da, de, words in VARIETIES]


def prompt_text() -> str:
    """Short knowledge block for the AI prompt."""
    return "Date varieties of Al Dhafra (name — sub-section — description):\n" + "\n".join(
        f"- {en} ({ar}) — {TYPES[ty][1]} — {de}" for _, ar, en, ty, _da, de, _w in VARIETIES)
