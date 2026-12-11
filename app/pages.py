"""Server-rendered pages for visitors, in Arabic or English (one at a time). User text is HTML-escaped."""
from html import escape
from urllib.parse import quote

from .ai import CATEGORIES
from .i18n import HEAD as LANG_HEAD, TOGGLE, L, Le, title_en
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
  .top .right { display:flex; gap:8px; align-items:center; }
  .top .lang { color:var(--date); }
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
  .product .media > img, .product .media > .ph { width:100%; object-fit:cover; display:block; }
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
        return L("اسأل عن السعر", "Ask for price")
    value = p["price_aed"]
    value = int(value) if float(value).is_integer() else value
    unit = f" / {escape(p['unit'])}" if p["unit"] else ""
    return L(f"{value} درهم{unit}", f"AED {value}{unit}")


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
            f'<p class="count">📷 {len(photos)}<span class="swipe"> — {L("اسحب لرؤية المزيد", "swipe for more")}</span></p></div>')


def page(title: str, body: str, extra: str = "", title_english: str = "") -> str:
    return (f'<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{escape(title)}</title>{title_en(title_english or title)}{LANG_HEAD}"
            f"{head_tags('Dhafra Souq', '#7a3e1d')}{STYLE}{extra}</head><body>"
            "<script>document.documentElement.classList.add('js')</script>"
            f"{body}<footer>{L('سوق الظفرة', 'Dhafra Souq')} — Tatweer Hackathon 2026</footer></body></html>")


STORE_STYLE = """
<style>
  body { background:radial-gradient(1200px 600px at 85% -10%, #fbe6c4 0%, transparent 60%),
                    radial-gradient(900px 500px at -10% 30%, #e7efdc 0%, transparent 55%), var(--sand);
         background-attachment:fixed; }
  .top { position:fixed; inset:0 0 auto 0; z-index:20; display:flex; align-items:center; justify-content:space-between;
         padding:14px max(18px, calc((100vw - 1200px) / 2)); transition:background .25s, box-shadow .25s; }
  .top.solid { background:rgba(246,237,220,.82); backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px);
               box-shadow:0 1px 0 rgba(122,62,29,.12); }
  .logo { text-decoration:none; color:var(--date); font-weight:800; font-size:19px; }

  .pill { text-decoration:none; background:var(--date); color:#fff; padding:9px 16px; border-radius:22px;
          font-size:14px; font-weight:600; white-space:nowrap; }
  .hero { min-height:92vh; display:flex; flex-direction:column; align-items:center; justify-content:center;
          text-align:center; padding:110px 22px 60px; position:relative; overflow:hidden; }
  .hero .eyebrow { color:var(--palm); font-weight:600; letter-spacing:.3px; margin:0 0 10px; font-size:15px; }
  .hero h1 { font-size:clamp(48px, 11vw, 112px); line-height:1; margin:0; color:var(--date); }
  .hero h2 { font-size:clamp(22px, 4vw, 40px); margin:8px 0 0; font-weight:600; color:var(--ink); opacity:.8; }
  .hero .lead { max-width:640px; font-size:clamp(15px, 2vw, 19px); color:var(--muted); margin:18px auto 26px; line-height:1.6; }
  .cta { display:inline-block; text-decoration:none; background:var(--palm); color:#fff; padding:15px 28px;
         border-radius:30px; font-size:17px; font-weight:600; box-shadow:0 10px 24px rgba(63,107,58,.25); }
  .deco { position:absolute; font-size:120px; opacity:.13; pointer-events:none; will-change:transform; }
  .deco.a { top:16%; left:6%; } .deco.b { bottom:12%; right:7%; font-size:150px; } .deco.c { top:22%; right:16%; font-size:80px; }
  .cue { position:absolute; bottom:22px; left:50%; transform:translateX(-50%); font-size:28px; color:var(--date);
         opacity:.6; animation:bob 1.8s ease-in-out infinite; text-decoration:none; }
  @keyframes bob { 50% { transform:translate(-50%, 8px); } }
  .shop { max-width:1200px; margin:0 auto; padding:10px 18px 50px; scroll-margin-top:70px; }
  .shop .chips { justify-content:center; margin-bottom:22px; }
  .chip { background:rgba(255,255,255,.55); backdrop-filter:blur(6px); }
  .tiles { display:grid; grid-template-columns:repeat(2, 1fr); gap:12px; }
  .tile { position:relative; display:block; aspect-ratio:4 / 5; border-radius:18px; overflow:hidden;
          background:#ead9bd; text-decoration:none; color:#fff; box-shadow:0 6px 18px rgba(60,30,10,.10); }
  .tile img { width:100%; height:100%; object-fit:cover; display:block; transition:transform .5s ease; }
  .tile .noimg { width:100%; height:100%; display:flex; align-items:center; justify-content:center; font-size:64px; }
  .tile .cap { position:absolute; inset:auto 0 0 0; padding:34px 12px 11px; text-align:start;
               background:linear-gradient(transparent, rgba(20,10,5,.72)); }
  .tile .cap b { display:block; font-size:15px; line-height:1.3; }
  .tile .cap i { font-style:normal; font-size:13px; opacity:.92; }
  .tile.current { outline:3px solid var(--palm); outline-offset:2px; }
  .empty { text-align:center; color:var(--muted); padding:40px 0; }
  .js .reveal { opacity:0; transform:translateY(28px); transition:opacity .7s ease, transform .7s ease; }
  .js .reveal.in { opacity:1; transform:none; }
  .profile { max-width:1200px; margin:0 auto; padding:96px 18px 10px; display:flex; align-items:center; gap:16px; }
  .avatar { width:76px; height:76px; border-radius:50%; background:#fff; display:flex; align-items:center;
            justify-content:center; font-size:40px; box-shadow:0 6px 18px rgba(60,30,10,.12); flex:0 0 auto; }
  .profile h1 { margin:0; font-size:26px; color:var(--date); }
  .profile p { margin:4px 0 0; color:var(--muted); }
  .featured { max-width:1200px; margin:18px auto 8px; padding:0 18px; scroll-margin-top:80px; }
  .section-title { max-width:1200px; margin:26px auto 12px; padding:0 18px; font-size:18px; }
  @media (max-width:699px) { .shop .chips { flex-wrap:nowrap; overflow-x:auto; justify-content:flex-start;
                               margin:0 -18px 18px; padding:0 18px 4px; scrollbar-width:none; }
                               .shop .chips::-webkit-scrollbar { display:none; } .chip { white-space:nowrap; } }
  @media (min-width:700px) { .tiles { grid-template-columns:repeat(3, 1fr); gap:16px; } }
  @media (min-width:1000px) { .tiles { grid-template-columns:repeat(4, 1fr); gap:20px; } .profile h1 { font-size:34px; } }
  @media (hover:hover) { .tile:hover img { transform:scale(1.06); } }
  @media (prefers-reduced-motion:reduce) { .js .reveal { opacity:1; transform:none; transition:none; }
    .cue { animation:none; } .tile img { transition:none; } }
</style>
"""

STORE_SCRIPT = """<script>
(function () {
  var items = document.querySelectorAll('.reveal');
  if (!('IntersectionObserver' in window)) { items.forEach(function (e) { e.classList.add('in'); }); }
  else {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, {threshold: 0.12, rootMargin: '0px 0px -30px 0px'});
    var n = 0;
    items.forEach(function (e) {
      if (e.classList.contains('tile')) { e.style.transitionDelay = (n++ % 4) * 80 + 'ms'; }
      io.observe(e);
    });
  }
  var top = document.querySelector('.top'), decos = document.querySelectorAll('.deco'),
      calm = matchMedia('(prefers-reduced-motion: reduce)').matches, ticking = false;
  function onScroll() {
    var y = window.scrollY;
    if (top && !top.classList.contains('keep')) { top.classList.toggle('solid', y > 30); }
    if (!calm) { decos.forEach(function (d, i) { d.style.transform = 'translateY(' + (y * (0.15 + i * 0.12)) + 'px)'; }); }
    ticking = false;
  }
  addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, {passive: true});
  onScroll();
})();
</script>"""


def _tile(p, href: str, current: bool = False) -> str:
    photos = __import__("app.db", fromlist=["photo_list"]).photo_list(p)
    alt = escape(p["name_ar"] or p["name_en"] or "")
    img = (f'<img src="/media/{escape(photos[0])}" alt="{alt}" loading="lazy">' if photos
           else f'<div class="noimg">{ICONS.get(p["category"], "🛍️")}</div>')
    value = p["price_aed"]
    price = "" if value is None else _price({"price_aed": value, "unit": None})
    return (f'<a class="tile reveal{" current" if current else ""}" data-cat="{escape(p["category"])}" href="{href}">{img}'
            f'<span class="cap"><b>{Le(p["name_ar"], p["name_en"])}</b><i>{price}</i></span></a>')


def _nav(solid: bool = False) -> str:
    return (f'<nav class="top{" solid keep" if solid else ""}"><a class="logo" href="/">🌴 '
            f'{L("سوق الظفرة", "Dhafra Souq")}</a><div class="right">{TOGGLE}'
            f'<a class="pill" href="/sell">{L("بيع منتجاتك", "Sell")}</a></div></nav>')


def catalog(products, stats: dict, active: str | None, slug_of=None) -> str:
    chips = [f'<a class="chip{" on" if not active else ""}" href="/#shop">{L("الكل", "All")}</a>']
    for key, (en, ar) in CATEGORIES.items():
        on = " on" if key == active else ""
        chips.append(f'<a class="chip{on}" href="/?category={key}#shop">{ICONS[key]} {L(ar, en)}</a>')
    tiles = [_tile(p, f'/s/{slug_of(p) if slug_of else ""}?p={p["id"]}') for p in products]
    grid = (f'<div class="tiles">{"".join(tiles)}</div>' if tiles
            else f'<p class="empty">{L("لا توجد منتجات بعد", "No products yet")}</p>')
    body = (
        _nav()
        + '<section class="hero"><span class="deco a">🌴</span><span class="deco b">🐪</span>'
        '<span class="deco c">🍯</span>'
        f'<p class="eyebrow reveal">{L("من مزارع وأسر الظفرة", "From Al Dhafra&#39;s farms and families")}</p>'
        f'<h1 class="reveal">{L("سوق الظفرة", "Dhafra Souq")}</h1>'
        f'<p class="lead reveal">{L("تمور، عسل، سدو، عطور ومنتجات المزارع — اطلب مباشرة من البائع على الواتساب، في المهرجان أو بعد ما ترجع بيتك.", "Dates, honey, Sadu, perfume and farm produce — order straight from the seller on WhatsApp, at the festival or after you go home.")}</p>'
        f'<a class="cta reveal" href="#shop">{L("تسوّق الآن", "Shop now")}</a>'
        '<a class="cue" href="#shop" aria-label="Scroll to products">⌄</a></section>'
        f'<section class="shop" id="shop"><div class="chips reveal">{"".join(chips)}</div>{grid}</section>'
        + STORE_SCRIPT)
    return page("سوق الظفرة", body, STORE_STYLE, "Dhafra Souq")


def _product_block(p, slug: str | None = None) -> str:
    more = (f'<a class="share" style="text-align:center;text-decoration:none;color:var(--ink)" href="/s/{slug}">'
            f'🏪 {L("كل منتجات البائع", "All products from this seller")}</a>' if slug else "")
    share = ('<button class="share" onclick="(async()=>{const u=location.origin+\'/p/' + str(p["id"]) + '\';'
             'try{if(navigator.share){await navigator.share({title:document.title,url:u});return}}catch(e){return}'
             'location.href=\'https://wa.me/?text=\'+encodeURIComponent(document.title+\' \'+u)})()">'
             f'📤 {L("شارك مع أهلك وربعك", "Share with family and friends")}</button>')
    return (
        f'<div class="product">{_gallery(p)}<div class="body">'
        f'<h2 style="margin:0 0 8px">{Le(p["name_ar"], p["name_en"])}</h2>'
        f'<p class="price">{_price(p)}</p>'
        f'<p>{Le(p["description_ar"], p["description_en"])}</p>'
        f'<a class="btn" href="/p/{p["id"]}/order">{L("اطلب الآن على الواتساب", "Order now on WhatsApp")}</a>'
        f"{share}{more}"
        f'<p class="muted">{L("الطلب يتم مباشرة مع البائع في الظفرة.", "You order directly from the seller in Al Dhafra.")}</p>'
        "</div></div>")


def product(p, slug: str | None = None) -> str:
    body = _nav(solid=True) + f'<div class="wrap" style="padding-top:84px">{_product_block(p, slug)}</div>' + STORE_SCRIPT
    return page(f"{p['name_ar'] or p['name_en']} · سوق الظفرة", body, STORE_STYLE,
                f"{p['name_en'] or p['name_ar']} · Dhafra Souq")


def seller(slug: str, products, chosen=None) -> str:
    shop = next((x["shop"] for x in products if "shop" in x.keys() and x["shop"]), None)
    counts = {}
    for x in products:
        counts[x["category"]] = counts.get(x["category"], 0) + 1
    top_cat = max(counts, key=counts.get)
    title = escape(shop) if shop else L("بائع من الظفرة", "Al Dhafra seller")
    n = len(products)
    sub = L("منتج واحد" if n == 1 else f"{n} منتجات", f"{n} product{'' if n == 1 else 's'}")
    featured = (f'<div class="featured reveal" id="p{chosen["id"]}">{_product_block(chosen)}</div>'
                if chosen is not None else "")
    tiles = "".join(_tile(x, f'/s/{slug}?p={x["id"]}#p{x["id"]}', chosen is not None and x["id"] == chosen["id"])
                    for x in products)
    body = (
        _nav(solid=True)
        + f'<section class="profile reveal"><div class="avatar">{ICONS.get(top_cat, "🛍️")}</div>'
        f"<div><h1>{title}</h1><p>{sub}</p></div></section>"
        + featured
        + f'<h3 class="section-title reveal">{L("منتجات البائع", "This seller&#39;s products")}</h3>'
        f'<section class="shop" style="padding-top:0"><div class="tiles">{tiles}</div></section>'
        + STORE_SCRIPT)
    if chosen is not None:
        ar, en = chosen["name_ar"] or chosen["name_en"], chosen["name_en"] or chosen["name_ar"]
    else:
        ar, en = shop or "بائع من الظفرة", shop or "Al Dhafra seller"
    return page(f"{ar} · سوق الظفرة", body, STORE_STYLE, f"{en} · Dhafra Souq")


_POSTER_TOP = ('<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
               '<meta name="viewport" content="width=device-width, initial-scale=1">')
_PRINT_BAR = ('<p class="noprint" style="margin-top:22px;display:flex;gap:10px;justify-content:center">'
              f'<button onclick="window.print()" style="font-size:18px;padding:10px 22px">🖨️ {L("طباعة", "Print")}</button>'
              f'{TOGGLE}</p>')


def poster(p, qr_url: str) -> str:
    """Printable card with a QR code for the seller's festival stall."""
    return (
        f'{_POSTER_TOP}<title>{escape(p["name_ar"] or p["name_en"] or "")}</title>'
        f'{title_en(p["name_en"] or p["name_ar"] or "")}{LANG_HEAD}'
        "<style>body{font-family:system-ui,Tahoma,sans-serif;text-align:center;padding:24px;"
        "color:#2b211b}img{width:260px;height:260px}h1{margin:8px 0 0}"
        "p{font-size:18px}@media print{.noprint{display:none}}</style></head>"
        f'<body><h1>{Le(p["name_ar"], p["name_en"])}</h1>'
        f"<p>{_price(p)}</p><img src=\"{escape(qr_url)}\" alt=\"QR\">"
        f'<p>{L("امسح للطلب الآن أو بعد عودتك", "Scan to order — now or after you go home")}</p>'
        f'<p><b>{L("سوق الظفرة", "Dhafra Souq")}</b></p>{_PRINT_BAR}'
        "</body></html>")


def market_poster() -> str:
    """One printable poster for festival entrances, majlis and shops: shop QR + sell QR."""
    return (
        f'{_POSTER_TOP}<title>سوق الظفرة</title>{title_en("Dhafra Souq")}{LANG_HEAD}'
        "<style>body{font-family:system-ui,Tahoma,sans-serif;text-align:center;padding:24px;color:#2b211b;"
        "background:#f6eddc}h1{margin:0;color:#7a3e1d;font-size:38px}.sub{font-size:19px;margin:6px 0 22px}"
        ".row{display:flex;gap:24px;justify-content:center;flex-wrap:wrap}.box{background:#fff;border-radius:16px;"
        "padding:18px;width:280px}.box img{width:240px;height:240px}.box h2{margin:6px 0 2px;font-size:22px}"
        ".box p{margin:0;color:#6b5a48}@media print{.noprint{display:none}body{background:#fff}}</style></head><body>"
        f'<h1>🌴 {L("سوق الظفرة", "Dhafra Souq")}</h1>'
        f'<p class="sub">{L("من مزارع وأسر الظفرة إلى بيتك", "Straight from Al Dhafra&#39;s farms and families")}</p>'
        '<div class="row"><div class="box"><img src="/qr/shop.png" alt="QR">'
        f'<h2>🛍️ {L("تسوّق", "Shop")}</h2><p>{L("امسح واطلب على الواتساب", "Scan and order on WhatsApp")}</p></div>'
        '<div class="box"><img src="/qr/sell.png" alt="QR">'
        f'<h2>🌴 {L("بيع منتجاتك", "Sell your products")}</h2>'
        f'<p>{L("صوّر منتجك، والذكاء الاصطناعي يكتب الإعلان", "Take a photo, AI writes your listing")}</p></div></div>'
        f"{_PRINT_BAR}</body></html>")


def whatsapp_order_link(producer: str, p, page_url: str) -> str:
    digits = "".join(ch for ch in producer if ch.isdigit())
    text = (f"Hello, I'd like to order: {p['name_en']}\n"
            f"مرحباً، أبي أطلب: {p['name_ar']}\n{page_url}")
    return f"https://wa.me/{digits}?text={quote(text)}"
