"""Server-rendered bilingual pages for visitors. All user text is HTML-escaped."""
from html import escape
from urllib.parse import quote

from .ai import CATEGORIES
from .pwa import head_tags

STYLE = """
<style>
  :root { --sand:#f6eddc; --palm:#3f6b3a; --date:#7a3e1d; --ink:#2b211b; --muted:#6f625a; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;
         background:var(--sand); color:var(--ink); }
  header { background:var(--date); color:#fff; padding:18px 20px; }
  header h1 { margin:0; font-size:22px; } header p { margin:4px 0 0; opacity:.85; }
  a { color:var(--palm); }
  .wrap { max-width:1000px; margin:0 auto; padding:16px 20px 32px; }
  .ar { direction:rtl; text-align:right; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; margin:4px 0 16px; }
  .chip { padding:6px 12px; border-radius:20px; background:#fff; text-decoration:none;
          color:var(--ink); font-size:14px; border:1px solid #e3d6bf; }
  .chip.on { background:var(--palm); color:#fff; border-color:var(--palm); }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:14px; }
  .card { background:#fff; border-radius:12px; overflow:hidden; text-decoration:none;
          color:var(--ink); display:flex; flex-direction:column; }
  .card img, .ph { width:100%; height:160px; object-fit:cover; background:#e9dcc3;
                   display:flex; align-items:center; justify-content:center; font-size:40px; }
  .card div { padding:10px 12px; }
  .price { font-weight:700; color:var(--date); }
  .muted { color:var(--muted); font-size:13px; }
  .product { background:#fff; border-radius:12px; overflow:hidden; }
  .product img, .product .ph { height:300px; }
  .share { display:block; width:100%; margin-top:10px; padding:12px; border:1px solid #d9cbb2; border-radius:12px;
           background:#fff; font-size:16px; font-family:inherit; cursor:pointer; }
  .gallery { display:flex; overflow-x:auto; scroll-snap-type:x mandatory; gap:4px; }
  .gallery img { flex:0 0 100%; height:300px; object-fit:cover; scroll-snap-align:center; }
  .count { margin:6px 18px 0; color:#7a6a5a; font-size:13px; }
  .product .body { padding:16px 18px; }
  .btn { display:block; text-align:center; background:#1f8f4e; color:#fff; padding:14px;
         border-radius:10px; font-size:18px; text-decoration:none; margin-top:14px; }
  .stats { display:flex; gap:10px; flex-wrap:wrap; margin-bottom:14px; }
  .stat { background:#fff; border-radius:10px; padding:8px 12px; font-size:13px; }
  .stat b { display:block; font-size:20px; color:var(--palm); }
  footer { text-align:center; font-size:12px; color:var(--muted); padding:16px; }
  .thumbs { display:flex; gap:6px; padding:8px 12px 0; overflow-x:auto; }
  .thumbs button { border:2px solid transparent; border-radius:8px; padding:0; background:none; cursor:pointer; flex:0 0 auto; }
  .thumbs button.on { border-color:var(--date); }
  .product .thumbs img { width:64px; height:52px; object-fit:cover; border-radius:6px; display:block; }
  @media (hover:hover) and (pointer:fine) { .gallery { scrollbar-width:none; } .count .swipe { display:none; } }
  /* wide screens: real desktop layout */
  @media (min-width:900px) {
    header { padding:28px max(32px, calc((100vw - 1200px) / 2)); }
    header h1 { font-size:32px; } header p { font-size:17px; }
    .wrap { max-width:1200px; padding:24px 32px 40px; }
    .grid { grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:18px; }
    .card { transition:transform .15s, box-shadow .15s; }
    .card:hover { transform:translateY(-3px); box-shadow:0 8px 22px rgba(60,30,10,.12); }
    .card img, .ph { height:210px; }
    .product { display:grid; grid-template-columns:minmax(0,1.25fr) minmax(0,1fr); align-items:start; }
    .product .media > img, .product .media > .ph, .product .gallery img { height:460px; }
    .product .body { padding:28px 32px; }
    .product .body h2 { font-size:28px; }
    .btn, .share { max-width:420px; }
  }
</style>
"""

ICONS = {"dates": "🌴", "honey": "🍯", "food": "🍪", "crafts": "🧶", "perfume": "🪔",
         "farm": "🥬", "experience": "🐪", "other": "🛍️"}


def _price(p) -> str:
    if p["price_aed"] is None:
        return "Ask for price · اسأل عن السعر"
    value = p["price_aed"]
    value = int(value) if float(value).is_integer() else value
    unit = f" / {escape(p['unit'])}" if p["unit"] else ""
    return f"AED {value}{unit} · {value} درهم{unit}"


def _photo(p) -> str:
    if p["photo"]:
        return f'<img src="/media/{escape(p["photo"])}" alt="{escape(p["name_en"] or "")}">'
    return f'<div class="ph">{ICONS.get(p["category"], "🛍️")}</div>'


def _gallery(p) -> str:
    from . import db
    photos = db.photo_list(p)
    if len(photos) < 2:
        return f'<div class="media">{_photo(p)}</div>'
    alt = escape(p["name_en"] or "")
    slides = "".join(f'<img src="/media/{escape(x)}" alt="{alt} {n + 1}" loading="lazy">'
                     for n, x in enumerate(photos))
    thumbs = "".join(
        f'<button type="button" class="{"on" if n == 0 else ""}" aria-label="Photo {n + 1}" onclick="'
        "var g=this.closest('.media').querySelector('.gallery');"
        f"g.scrollTo({{left:{n}*g.clientWidth*(getComputedStyle(g).direction==='rtl'?-1:1),behavior:'smooth'}});"
        "this.parentNode.querySelectorAll('button').forEach(function(b){b.classList.remove('on')});"
        f"this.classList.add('on')\"><img src=\"/media/{escape(x)}\" alt=\"\"></button>"
        for n, x in enumerate(photos))
    return (f'<div class="media"><div class="gallery">{slides}</div>'
            f'<div class="thumbs">{thumbs}</div>'
            f'<p class="count">📷 {len(photos)}<span class="swipe"> — اسحب لرؤية المزيد · swipe for more</span></p></div>')


def page(title: str, body: str) -> str:
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{escape(title)}</title>{head_tags('Dhafra Souq', '#7a3e1d')}{STYLE}</head><body>{body}"
            "<footer>Dhafra Souq · سوق الظفرة — Tatweer Hackathon 2026</footer></body></html>")


def catalog(products, stats: dict, active: str | None) -> str:
    chips = [f'<a class="chip{" on" if not active else ""}" href="/">All · الكل</a>']
    for key, (en, ar) in CATEGORIES.items():
        on = " on" if key == active else ""
        chips.append(f'<a class="chip{on}" href="/?category={key}">{ICONS[key]} {en} · {ar}</a>')
    cards = []
    for p in products:
        cards.append(
            f'<a class="card" href="/p/{p["id"]}">{_photo(p)}<div>'
            f'<b>{escape(p["name_en"] or "")}</b><br>'
            f'<span class="ar">{escape(p["name_ar"] or "")}</span><br>'
            f'<span class="price">{_price(p)}</span></div></a>')
    if not cards:
        cards.append('<p class="muted">No products yet · لا توجد منتجات بعد</p>')
    stat_html = "".join(
        f'<div class="stat"><b>{stats[k]}</b>{label}</div>'
        for k, label in (("producers", "Local sellers · بائعون"),
                         ("products", "Products · منتجات"),
                         ("scans", "QR scans · مسح"),
                         ("order_clicks", "Order requests · طلبات")))
    body = (
        "<header><h1>Dhafra Souq · سوق الظفرة</h1>"
        "<p>Buy directly from Al Dhafra's farms and family businesses — at the festival "
        "and after you go home · اشترِ مباشرة من مزارع وأسر الظفرة</p>"
        '<a href="/sell" style="display:inline-block;margin-top:10px;background:#fff;color:#7a3e1d;'
        'padding:9px 16px;border-radius:20px;text-decoration:none;font-weight:600">'
        "🌴 اعرض منتجاتك · Sell your products</a> "
        '<a href="/poster" style="display:inline-block;margin-top:10px;color:#fff;padding:9px 4px">'
        "🖨️ ملصق السوق · Market poster</a></header>"
        f'<div class="wrap"><div class="stats">{stat_html}</div>'
        f'<div class="chips">{"".join(chips)}</div><div class="grid">{"".join(cards)}</div></div>')
    return page("Dhafra Souq · سوق الظفرة", body)


def product(p) -> str:
    body = (
        '<header><h1><a href="/" style="color:#fff;text-decoration:none">'
        "Dhafra Souq · سوق الظفرة</a></h1></header>"
        f'<div class="wrap"><div class="product">{_gallery(p)}<div class="body">'
        f'<h2 style="margin:0">{escape(p["name_en"] or "")}</h2>'
        f'<h2 class="ar" style="margin:4px 0 8px">{escape(p["name_ar"] or "")}</h2>'
        f'<p class="price">{_price(p)}</p>'
        f'<p>{escape(p["description_en"] or "")}</p>'
        f'<p class="ar">{escape(p["description_ar"] or "")}</p>'
        f'<a class="btn" href="/p/{p["id"]}/order">Order now · اطلب الآن</a>'
        '<button class="share" onclick="(async()=>{const u=location.href.split(\'?\')[0];'
        'try{if(navigator.share){await navigator.share({title:document.title,url:u});return}}catch(e){return}'
        'location.href=\'https://wa.me/?text=\'+encodeURIComponent(document.title+\' \'+u)})()">'
        "📤 شارك مع أهلك وربعك · Share</button>"
        '<p class="muted">You order directly from the seller in Al Dhafra. '
        "الطلب يتم مباشرة مع البائع في الظفرة.</p>"
        "</div></div></div>")
    return page(f"{p['name_en']} · Dhafra Souq", body)


def poster(p, qr_url: str) -> str:
    """Printable card with a QR code for the seller's festival stall."""
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><title>Poster</title>'
        "<style>body{font-family:system-ui,Tahoma,sans-serif;text-align:center;padding:24px;"
        "color:#2b211b}img{width:260px;height:260px}h1{margin:8px 0 0}h2{margin:4px 0;"
        "direction:rtl}p{font-size:18px}@media print{.noprint{display:none}}</style></head>"
        f'<body><h1>{escape(p["name_en"] or "")}</h1><h2>{escape(p["name_ar"] or "")}</h2>'
        f"<p>{_price(p)}</p><img src=\"{escape(qr_url)}\" alt=\"QR code\">"
        "<p>Scan to order — now or after you go home<br>"
        "امسح للطلب الآن أو بعد عودتك</p><p><b>Dhafra Souq · سوق الظفرة</b></p>"
        '<button class="noprint" onclick="window.print()">Print · طباعة</button>'
        "</body></html>")


def market_poster() -> str:
    """One printable poster for festival entrances, majlis and shops: shop QR + sell QR."""
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><title>Dhafra Souq poster</title>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<style>body{font-family:system-ui,Tahoma,sans-serif;text-align:center;padding:24px;color:#2b211b;"
        "background:#f6eddc}h1{margin:0;color:#7a3e1d;font-size:34px}.sub{font-size:18px;margin:6px 0 22px}"
        ".row{display:flex;gap:24px;justify-content:center;flex-wrap:wrap}.box{background:#fff;border-radius:16px;"
        "padding:18px;width:280px}.box img{width:240px;height:240px}.box h2{margin:6px 0 2px;font-size:22px}"
        ".box p{margin:0;color:#6b5a48}@media print{.noprint{display:none}body{background:#fff}}</style></head><body>"
        "<h1>🌴 سوق الظفرة · Dhafra Souq</h1>"
        '<p class="sub">من مزارع وأسر الظفرة إلى بيتك — Straight from Al Dhafra\'s farms and families</p>'
        '<div class="row"><div class="box"><img src="/qr/shop.png" alt="Shop QR">'
        "<h2>🛍️ تسوّق · Shop</h2><p>امسح واطلب على الواتساب<br>Scan and order on WhatsApp</p></div>"
        '<div class="box"><img src="/qr/sell.png" alt="Sell QR">'
        "<h2>🌴 بيع منتجاتك · Sell</h2><p>صوّر منتجك، والذكاء الاصطناعي يكتب الإعلان<br>"
        "Take a photo, AI writes your listing</p></div></div>"
        '<p class="noprint" style="margin-top:22px"><button onclick="window.print()" '
        'style="font-size:18px;padding:10px 22px">Print · طباعة</button></p></body></html>')


def whatsapp_order_link(producer: str, p, page_url: str) -> str:
    digits = "".join(ch for ch in producer if ch.isdigit())
    text = (f"Hello, I'd like to order: {p['name_en']}\n"
            f"مرحباً، أبي أطلب: {p['name_ar']}\n{page_url}")
    return f"https://wa.me/{digits}?text={quote(text)}"
