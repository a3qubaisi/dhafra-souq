"""Server-rendered pages for visitors, in Arabic or English (one at a time). User text is HTML-escaped."""
from html import escape
from urllib.parse import quote

from .ai import CATEGORIES
from .i18n import HEAD as LANG_HEAD, TOGGLE, L, Le, title_en
from . import assistant_ui
from . import dates as date_kinds
from . import policy_page
from . import payments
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
  .product .media { background:#fff; }
  .product .media > img { width:auto; height:auto; max-width:100%; max-height:340px; margin:16px auto 4px; }
  .product .media > .ph { width:100%; display:block; }
  .product .media > img { display:block; }
  .share { display:block; width:100%; margin-top:10px; padding:12px; border:1px solid #d9cbb2; border-radius:12px;
           background:#fff; font-size:16px; font-family:inherit; cursor:pointer; }
  .gallery { display:flex; overflow-x:auto; scroll-snap-type:x mandatory; gap:4px; }
  .gallery img { flex:0 0 100%; height:300px; object-fit:scale-down; background:#fff; scroll-snap-align:center; }
  .count { margin:6px 18px 0; color:#7a6a5a; font-size:13px; }
  .product .body { padding:16px 18px; }
  .btn { display:block; text-align:center; background:#1f8f4e; color:#fff; padding:14px;
         border-radius:10px; font-size:18px; text-decoration:none; margin-top:14px; }
  .stats { display:flex; gap:10px; flex-wrap:wrap; margin-bottom:14px; }
  .stat { background:#fff; border-radius:10px; padding:8px 12px; font-size:13px; }
  .stat b { display:block; font-size:20px; color:var(--palm); }
  footer { text-align:center; font-size:12px; color:var(--muted); padding:16px; }
  footer a { color:inherit; }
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
    .product .media > .ph, .product .gallery img { height:460px; }
    .product .media > img { max-height:460px; }
    .product .body { padding:28px 32px; }
    .product .body h2 { font-size:28px; }
    .btn, .share { max-width:420px; }
  }
</style>
"""

ICONS = {"dates": "🌴", "honey": "🍯", "food": "🍪", "crafts": "🧶", "perfume": "🪔",
         "farm": "🥛", "experience": "🐪", "other": "🛍️"}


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
            f"{body}<footer>{L('سوق الظفرة', 'Dhafra Souq')} · "
            f"<a href=\"/policy\">{L('الشروط والخصوصية', 'Terms &amp; privacy')}</a></footer></body></html>")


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
  .reel { width:100vw; margin:22px -22px 0; overflow:hidden; text-align:start; }
  .reel-view { overflow:hidden; padding:34px 0 34px; cursor:grab; touch-action:pan-y; user-select:none; -webkit-user-select:none; }
  .reel-view.drag { cursor:grabbing; }
  .reel-track { display:flex; gap:44px; width:max-content; will-change:transform; }
  .rcard { flex:0 0 auto; width:190px; background:transparent; padding:0; text-decoration:none; color:var(--ink);
           transform-origin:center; will-change:transform; text-align:center; }
  .rcard img { width:100%; aspect-ratio:1.3 / 1; object-fit:contain; filter:drop-shadow(0 8px 10px rgba(60,30,10,.18)); display:block; pointer-events:none; }
  .rnoimg { display:flex; align-items:center; justify-content:center; aspect-ratio:1.3 / 1; background:#f3e9d6; border-radius:14px; font-size:44px; }
  .rcard b { display:block; margin:8px 0 2px; font-size:15px; } .rcard i { font-style:normal; color:var(--date); font-weight:700; font-size:14px; }
  html[dir=rtl] .rcard { direction:rtl; }
  @media (max-width:699px) { .rcard { width:140px; } .reel-track { gap:34px; } .reel-view { padding:30px 0 26px; } }
  @media (min-width:700px) { .shop .chips { justify-content:stretch; } .shop .chips .chip { flex:1 1 auto; text-align:center; white-space:nowrap; }
                             .subchips { justify-content:stretch; } .subchips .sub { flex:1 1 auto; justify-content:center; } }
  .subchips { display:flex; gap:10px; justify-content:center; flex-wrap:wrap; margin:-8px 0 22px; }
  .subchips[hidden] { display:none; }
  .safe { background:#eef5ea; color:#2f5a2b; border-radius:12px; padding:10px 14px; font-size:14px; line-height:1.6; margin:12px 0; }
  .rlink { display:block; margin:2px auto 0; font:inherit; font-size:13px; color:var(--muted); background:none; border:0;
           text-decoration:underline; cursor:pointer; padding:6px; }
  .rdialog { border:0; border-radius:20px; padding:20px; width:min(92vw, 380px); box-shadow:0 20px 50px rgba(0,0,0,.25); color:var(--ink); }
  .rdialog::backdrop { background:rgba(20,10,5,.45); }
  .rdialog h3 { margin:0 0 4px; color:var(--date); }
  .rdialog form { display:flex; flex-direction:column; gap:10px; }
  .rdialog label { display:flex; gap:8px; align-items:center; }
  .rrow { display:flex; gap:8px; margin-top:6px; }
  .rbtn { font:inherit; font-weight:600; border:0; border-radius:12px; padding:9px 16px; background:#b3261e; color:#fff; cursor:pointer; }
  .rclose { font:inherit; border:1px solid #d9cbb2; border-radius:12px; padding:9px 16px; background:#fff; cursor:pointer; color:var(--ink); }
  .rdone { color:var(--palm); margin:4px 0 0; }
  .rdialog [hidden] { display:none !important; }
  .variety { background:#f7efe0; border-radius:12px; padding:10px 14px; font-size:14px; line-height:1.7; }
  .variety span { color:var(--muted); }
  .subchips .sub { font:inherit; font-size:14px; color:var(--ink); background:#fffdf8; border:1.5px solid #d9cbb2;
                   border-radius:12px; padding:8px 14px; cursor:pointer; display:flex; align-items:center; gap:6px; }
  .subchips .sub.on { border-color:var(--date); background:#f3e6cf; font-weight:700; }
  @media (max-width:699px) { .subchips { flex-wrap:nowrap; overflow-x:auto; justify-content:flex-start; padding-bottom:4px; } .subchips .sub { flex:0 0 auto; } }
  .chip { background:rgba(255,255,255,.55); backdrop-filter:blur(6px); }
  .tiles { display:grid; grid-template-columns:repeat(2, 1fr); gap:12px; }
  .tile { position:relative; display:flex; flex-direction:column; border-radius:22px; overflow:hidden;
          background:transparent; text-decoration:none; color:var(--ink); }
  .tile .pic { display:block; aspect-ratio:1.25 / 1; background:transparent; padding:14px 14px 4px; overflow:hidden; box-sizing:border-box; }
  .tile img { width:100%; height:100%; object-fit:contain; display:block; filter:drop-shadow(0 8px 10px rgba(60,30,10,.16)); }
  .tile .noimg { width:100%; height:100%; display:flex; align-items:center; justify-content:center; font-size:64px;
                 background:#f6eddc; border-radius:16px; }
  .tile .cap { display:block; padding:10px 14px 13px; text-align:start; }
  .tile .cap b { display:block; font-size:17px; line-height:1.3; }
  .tile .cap i { display:block; font-style:normal; font-size:15px; font-weight:700; margin-top:2px; }
  .tile .cap em { display:flex; align-items:center; gap:5px; font-style:normal; font-size:12.5px; color:var(--muted); margin-top:6px; }
  .tile .cap em svg { flex:0 0 auto; }
  .tile.current { outline:3px solid var(--palm); outline-offset:2px; }
  .empty { text-align:center; color:var(--muted); padding:40px 0; }
  button { color:var(--ink); }
  .tile .prow { display:flex; align-items:center; justify-content:space-between; gap:6px; margin-top:2px; }
  .tile .prow i { margin-top:0 !important; white-space:nowrap; }
  .tbadge { position:static; flex:0 0 auto; white-space:nowrap; background:rgba(255,255,255,.94); color:#6b5a48;
            font-size:12px; font-weight:600; padding:3px 10px; border-radius:12px; border:1px solid #eadfcb; z-index:1; }
  .tbadge.del { color:var(--palm); }
  @media (max-width:420px) { .tbadge { font-size:11px; padding:2px 7px; } }
  .after { max-width:1200px; margin:0 auto 18px; padding:0 18px; display:grid; gap:12px; grid-template-columns:1fr; }
  .after > div { background:rgba(255,255,255,.65); border:1px solid rgba(122,62,29,.15); border-radius:18px; padding:14px 16px; }
  .after b { display:block; font-size:16px; color:var(--date); margin-bottom:4px; }
  .after span { color:var(--muted); font-size:14px; } .after a { display:inline-block; margin-top:6px; color:var(--palm); font-weight:700; text-decoration:none; }
  @media (min-width:700px) { .after { grid-template-columns:1fr 1fr; } }
  .pbadges { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px; }
  .pbadge { background:#f3ead8; color:var(--date); font-size:12.5px; font-weight:600; padding:4px 10px; border-radius:12px; }
  .pbadge.del { background:#e7efdc; color:var(--palm); }
  .tip { background:#fff8e6; border-radius:12px; padding:9px 12px; font-size:14px; }
  .orderbox { border:1px solid #eadfcb; border-radius:16px; padding:12px; margin:12px 0; background:#fffdf8; }
  .qty { display:flex; align-items:center; gap:8px; } .qty span { color:var(--muted); font-size:14px; }
  .qty button { width:36px; height:36px; border-radius:50%; border:1px solid #d9cbb2; background:#fff; font-size:18px; cursor:pointer; }
  .qty output { min-width:24px; text-align:center; font-weight:700; font-size:17px; }
  .qty .total { margin-inline-start:auto; color:var(--date); font-size:16px; }
  .modes { display:grid; gap:6px; margin:10px 0 4px; font-size:14px; }
  .orderbox details { margin:10px 0; font-size:13px; color:var(--muted); }
  .orderbox pre { white-space:pre-wrap; font-family:inherit; background:#f4f0e6; border-radius:10px; padding:10px; color:var(--ink); }
  .orderbox .btn { margin-top:6px; }
  .paybtn { display:flex; align-items:center; justify-content:center; gap:8px; margin-top:8px; background:#000; color:#fff;
            text-decoration:none; padding:13px; border-radius:12px; font-weight:700; }
  .paybtn .paylogos { font-weight:600; opacity:.9; }
  .paybtn small { font-size:11px; font-weight:600; background:#f2c94c; color:#000; border-radius:8px; padding:1px 7px; }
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
  // Order box: quantity, pickup/delivery, ready-made WhatsApp message.
  document.querySelectorAll('.orderbox').forEach(function (box) {
    var qty = 1, out = box.querySelector('output'), btn = box.querySelector('.btn'), pre = box.querySelector('.preview'),
        total = box.querySelector('.total'), price = box.dataset.price === '' ? null : Number(box.dataset.price);
    var n = function (v) { return Number(Math.round(v * 100) / 100).toLocaleString('en-US'); };
    function mode() { var r = box.querySelector('input[type=radio]:checked'); return r ? r.value : box.dataset.mode; }
    function draw() {
      var en = document.documentElement.lang === 'en', m = mode(), u = box.dataset.unit ? ' / ' + box.dataset.unit : '';
      out.textContent = qty;
      total.textContent = price == null ? '' : (en ? 'AED ' + n(price * qty) : n(price * qty) + ' درهم');
      var url = (location.protocol === 'file:' ? 'https://dhafra-souq.onrender.com' : location.origin) + '/p/' + box.dataset.id;
      pre.textContent = en
        ? ["Hello 👋 I'd like to order from Dhafra Souq:", '• ' + box.dataset.nameEn + ' × ' + qty]
            .concat(price == null ? [] : ['• Price: AED ' + n(price) + u + ' — total AED ' + n(price * qty)])
            .concat([m === 'pickup' ? "• I'll pick it up from you" : '• Please deliver it to my home', url]).join('\\n')
        : ['السلام عليكم 👋 أبا أطلب من سوق الظفرة:', '• ' + box.dataset.nameAr + ' × ' + qty]
            .concat(price == null ? [] : ['• السعر: ' + n(price) + ' درهم' + u + ' — المجموع ' + n(price * qty) + ' درهم'])
            .concat([m === 'pickup' ? '• بستلمه منك' : '• أبا توصيل للبيت', url]).join('\\n');
      btn.href = '/p/' + box.dataset.id + '/order?qty=' + qty + '&mode=' + m + '&lang=' + (en ? 'en' : 'ar');
      var pay = box.querySelector('.paybtn');
      if (pay) pay.href = '/p/' + box.dataset.id + '/pay?qty=' + qty + '&mode=' + m + '&lang=' + (en ? 'en' : 'ar');
    }
    box.querySelectorAll('[data-step]').forEach(function (b) {
      b.onclick = function () { qty = Math.min(99, Math.max(1, qty + Number(b.dataset.step))); draw(); };
    });
    box.querySelectorAll('input[type=radio]').forEach(function (r) { r.onchange = draw; });
    addEventListener('souq-lang', draw);
    draw();
  });
})();
(function () {
  document.querySelectorAll('.subchips .sub').forEach(function (b) {
    b.addEventListener('click', function () {
      var k = b.getAttribute('data-sub');
      document.querySelectorAll('.subchips .sub').forEach(function (x) { x.classList.toggle('on', x === b); });
      var shown = 0;
      document.querySelectorAll('.tile[data-cat="dates"]').forEach(function (t) {
        var ok = !k || t.getAttribute('data-sub') === k; t.style.display = ok ? '' : 'none'; if (ok) shown++;
      });
      var em = document.querySelector('.subempty'); if (em) em.hidden = shown > 0;
    });
  });
})();
(function () {
  var view = document.querySelector('.reel-view'); if (!view) return;
  var track = view.querySelector('.reel-track');
  var originals = Array.prototype.slice.call(track.children);
  while (track.scrollWidth < view.clientWidth * 2.2) {
    originals.forEach(function (c) { track.appendChild(c.cloneNode(true)); });
  }
  originals.forEach(function (c) { track.appendChild(c.cloneNode(true)); });
  var cards = Array.prototype.slice.call(track.children);
  var loopW = 0, off = 0, speed = 0.28, dragging = false, startX = 0, startOff = 0, moved = 0, resumeAt = 0;
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  function measure() {
    var n = originals.length, first = cards[0], twin = cards[n];
    loopW = twin ? twin.offsetLeft - first.offsetLeft : track.scrollWidth / 2;
  }
  function wrap() { if (loopW) { off = ((off % loopW) + loopW) % loopW; } }
  function paint() {
    track.style.transform = 'translateX(' + (-off) + 'px)';
    var mid = view.getBoundingClientRect(); mid = mid.left + mid.width / 2;
    cards.forEach(function (c) {
      var r = c.getBoundingClientRect(), d = Math.abs(r.left + r.width / 2 - mid) / (r.width / (c._s || 1));
      var k = Math.max(0, 1 - d / 1.4), sc = 1 + 0.2 * k;
      c._s = sc; c.style.transform = 'scale(' + sc.toFixed(3) + ')'; c.style.zIndex = k > 0.5 ? 2 : 1;
      c.style.opacity = (0.7 + 0.3 * Math.min(1, k + 0.3)).toFixed(2);
    });
  }
  function tick(t) {
    if (!dragging && !still && t > resumeAt && !document.hidden) { off += speed; wrap(); }
    paint(); requestAnimationFrame(tick);
  }
  view.addEventListener('pointerdown', function (e) {
    dragging = true; moved = 0; startX = e.clientX; startOff = off; view._pid = e.pointerId; view._cap = false;
  });
  view.addEventListener('pointermove', function (e) {
    if (!dragging) return; var dx = e.clientX - startX; moved = Math.max(moved, Math.abs(dx));
    if (moved > 6 && !view._cap) { view._cap = true; view.classList.add('drag');
      try { view.setPointerCapture(view._pid); } catch (x) {} }
    if (view._cap) { off = startOff - dx; wrap(); }
  });
  function end() { if (!dragging) return; dragging = false; view.classList.remove('drag'); resumeAt = performance.now() + 1200; }
  view.addEventListener('pointerup', end); view.addEventListener('pointercancel', end);
  view.addEventListener('click', function (e) { if (moved > 6) { e.preventDefault(); e.stopPropagation(); } }, true);
  addEventListener('resize', function () { measure(); wrap(); });
  measure(); requestAnimationFrame(tick);
})();
(function () {
  document.querySelectorAll('[data-open-report]').forEach(function (o) {
    var d = o.nextElementSibling;
    o.addEventListener('click', function () { if (d.showModal) d.showModal(); else d.setAttribute('open', ''); });
    d.querySelector('.rclose').addEventListener('click', function () { d.close ? d.close() : d.removeAttribute('open'); });
  });
  document.querySelectorAll('form[data-report]').forEach(function (f) {
    f.addEventListener('submit', async function (e) {
      e.preventDefault();
      var b = f.querySelector('.rbtn'), done = f.querySelector('.rdone'), r = f.querySelector('input[name=reason]:checked');
      var d = f.closest('dialog'), o = d && d.previousElementSibling;
      b.disabled = true;
      try {
        if (location.protocol !== 'file:') {
          var res = await fetch('/api/report', {method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({product_id: Number(f.getAttribute('data-report')), reason: r ? r.value : 'scam'})});
          if (res.status === 429) { alert(T('بلاغات كثيرة، جرّب بعد شوي.', 'Too many reports, try again later.')); b.disabled = false; return; }
          if (!res.ok) throw new Error(res.status);
        }
        f.querySelectorAll('label, .muted, .rrow').forEach(function (l) { l.hidden = true; }); done.hidden = false;
        if (o) { o.disabled = true; o.textContent = T('✅ وصل بلاغك', '✅ Reported'); }
        setTimeout(function () { if (d && d.close) d.close(); }, 1600);
      } catch (x) { alert(T('ما وصل البلاغ، جرّب مرة ثانية.', "The report didn't go through, please try again.")); b.disabled = false; }
    });
  });
})();
</script>"""


WA_ICON = ('<svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10" '
           'fill="none" stroke="#25a35a" stroke-width="2"/><path d="M8.5 8.5c.4-1 1.2-1 1.5-.4l.8 1.7c.2.4 0 .8-.3 1.1'
           'l-.4.4c.6 1.2 1.5 2.1 2.7 2.7l.4-.4c.3-.3.7-.5 1.1-.3l1.7.8c.6.3.6 1.1-.4 1.5-2.6 1-7.1-3.5-6.1-6.1z" '
           'fill="#25a35a"/></svg>')


def tile_badges(products) -> dict:
    """One honest badge per product, from real numbers: most ordered, most viewed, or delivery."""
    out = {}
    ordered = sorted((p for p in products if (p["order_clicks"] or 0) > 0), key=lambda p: -p["order_clicks"])[:2]
    viewed = sorted((p for p in products if (p["views"] or 0) > 0 and p not in ordered), key=lambda p: -p["views"])[:2]
    for p in ordered:
        out[p["id"]] = f'<span class="tbadge">✨ {L("أكثر طلباً", "Most ordered")}</span>'
    for p in viewed:
        out.setdefault(p["id"], f'<span class="tbadge">👀 {L("الأكثر مشاهدة", "Most viewed")}</span>')
    for p in products:
        if "avail" in p.keys() and p["avail"] in ("delivery", "both"):
            out.setdefault(p["id"], f'<span class="tbadge del">🚚 {L("توصيل", "Delivery")}</span>')
    return out


def _tile(p, href: str, current: bool = False, badge: str = "") -> str:
    photos = __import__("app.db", fromlist=["photo_list"]).photo_list(p)
    alt = escape(p["name_ar"] or p["name_en"] or "")
    img = (f'<img src="/media/{escape(photos[0])}" alt="{alt}" loading="lazy">' if photos
           else f'<div class="noimg">{ICONS.get(p["category"], "🛍️")}</div>')
    value = p["price_aed"]
    price = "" if value is None else _price({"price_aed": value, "unit": None})
    avail = p["avail"] if "avail" in p.keys() and p["avail"] in ("delivery", "both") else "pickup"
    variety, sub = date_kinds.place(p)
    sub_attr = f' data-sub="{sub}"' if sub else ""
    return (f'<a class="tile reveal{" current" if current else ""}" data-cat="{escape(p["category"])}"{sub_attr} '
            f'data-avail="{avail}" href="{href}"><span class="pic">{img}</span>'
            f'<span class="cap"><b>{Le(p["name_ar"], p["name_en"])}</b><span class="prow"><i>{price}</i>{badge}</span>'
            f'<em>{WA_ICON}{L("طلب سريع بالواتساب", "Quick order on WhatsApp")}</em></span></a>')


def _nav(solid: bool = False) -> str:
    return (f'<nav class="top{" solid keep" if solid else ""}"><a class="logo" href="/">🌴 '
            f'{L("سوق الظفرة", "Dhafra Souq")}</a><div class="right">{TOGGLE}'
            f'<a class="pill" href="/sell">{L("بيع منتجاتك", "Sell")}</a></div></nav>')


def _reel(products, slug_of=None) -> str:
    """Moving strip of products under the shop: drifts right to left, the middle one grows,
    and it can be dragged with the mouse or a finger."""
    db = __import__("app.db", fromlist=["photo_list"])
    cards = []
    for p in products:
        photos = db.photo_list(p)
        pic = (f'<img src="/media/{escape(photos[0])}" alt="" draggable="false" loading="lazy">' if photos
               else f'<span class="rnoimg">{ICONS.get(p["category"], "🛍️")}</span>')
        value = p["price_aed"]
        price = "" if value is None else _price({"price_aed": value, "unit": None})
        href = f'/s/{slug_of(p) if slug_of else ""}?p={p["id"]}'
        cards.append(f'<a class="rcard" href="{href}" draggable="false">{pic}<b>{Le(p["name_ar"], p["name_en"])}</b><i>{price}</i></a>')
    if len(cards) < 3:
        return ""
    return ('<div class="reel" role="region" aria-label="Products">'
            f'<div class="reel-view" dir="ltr"><div class="reel-track">{"".join(cards)}</div></div></div>')


def catalog(products, stats: dict, active: str | None, slug_of=None, avail: str | None = None,
            catalog_json: list | None = None) -> str:
    chips = [f'<a class="chip{" on" if not active and not avail else ""}" href="/#shop">{L("الكل", "All")}</a>',
             f'<a class="chip{" on" if avail else ""}" href="/?avail=delivery#shop">🚚 {L("توصيل للبيت", "Home delivery")}</a>']
    for key, (en, ar) in CATEGORIES.items():
        on = " on" if key == active else ""
        chips.append(f'<a class="chip{on}" href="/?category={key}#shop">{ICONS[key]} {L(ar, en)}</a>')
    subs = [f'<button type="button" class="sub on" data-sub="">{L("كل التمور", "All dates")}</button>'] + [
        f'<button type="button" class="sub" data-sub="{k}"><span>{ic}</span>{L(ar, en)}</button>'
        for k, (ar, en, ic) in date_kinds.TYPES.items()]
    subchips = (f'<div class="subchips"{"" if active == "dates" else " hidden"}>{"".join(subs)}</div>'
                f'<p class="empty subempty" hidden>{L("ما في منتجات في هذا القسم للحين.", "Nothing in this group yet.")}</p>')
    badges = tile_badges(products)
    tiles = [_tile(p, f'/s/{slug_of(p) if slug_of else ""}?p={p["id"]}', badge=badges.get(p["id"], "")) for p in products]
    reel = _reel(products, slug_of) if len(products) >= 3 else ""
    grid = (f'<div class="tiles">{"".join(tiles)}</div>' if tiles
            else f'<p class="empty">{L("لا توجد منتجات بعد", "No products yet")}</p>')
    body = (
        _nav()
        + '<section class="hero"><span class="deco a">🌴</span>'
        f'<p class="eyebrow reveal">{L("من مزارع وأسر الظفرة", "From Al Dhafra&#39;s farms and families")}</p>'
        f'<h1 class="reveal">{L("سوق الظفرة", "Dhafra Souq")}</h1>'
        f'<p class="lead reveal">{L("تمور، عسل، سدو، عطور ومنتجات العزب — اطلب مباشرة من البائع على الواتساب.", "Dates, honey, Sadu, perfume and ezba produce — order straight from the seller on WhatsApp.")}</p>'
        f'<a class="cta reveal" href="#shop">{L("تسوّق الآن", "Shop now")}</a>'
        + reel +
        '<a class="cue" href="#shop" aria-label="Scroll to products">⌄</a></section>'
        f'<section class="shop" id="shop"><div class="chips reveal">{"".join(chips)}</div>{subchips}{grid}</section>'
        + STORE_SCRIPT + assistant_ui.widget(catalog_json or []))
    return page("سوق الظفرة", body, STORE_STYLE, "Dhafra Souq")


def _variety_note(p) -> str:
    key, sub = date_kinds.place(p)
    if not key:
        return ""
    _k, ar, en, ty, da, de, _w = date_kinds.BY_KEY[key]
    tar, ten, ic = date_kinds.TYPES[ty]
    return (f'<p class="variety">{ic} <b>{L("صنف " + ar, en + " variety")}</b> · {L(tar, ten)}<br>'
            f'<span>{L(da, de)}</span></p>')


REPORT_REASONS = (("scam", "احتيال أو نصب", "Scam or fraud"),
                  ("wrong", "المنتج مب مثل الوصف", "Not as described"),
                  ("not_owner", "الرقم مب حق البائع", "The number isn't the seller's"),
                  ("offensive", "محتوى غير لائق", "Offensive content"))


def _safety() -> str:
    """Pay-on-pickup advice, right under the order button."""
    if payments.enabled():
        return (f'<p class="safe">🔒 {L("للأمان: ادفع عند الاستلام أو من زر الدفع هني، ولا تحوّل فلوس مباشرة للبائع قبل ما تستلم.", "For your safety: pay on delivery or with the pay button here. Never transfer money straight to the seller before you get it.")}</p>')
    return (f'<p class="safe">🔒 {L("للأمان: ادفع عند الاستلام، ولا تحوّل فلوس قبل ما تستلم المنتج.", "For your safety: pay when you receive it. Never transfer money before you get the product.")}</p>')


def _report(p) -> str:
    """A small link at the bottom; the reasons open in their own window."""
    pid = p["id"]
    radios = "".join(
        f'<label><input type="radio" name="reason" value="{k}"{" checked" if n == 0 else ""}> {L(ar, en)}</label>'
        for n, (k, ar, en) in enumerate(REPORT_REASONS))
    return (f'<button type="button" class="rlink" data-open-report>🚩 {L("بلّغ عن المنتج", "Report")}</button>'
            f'<dialog class="rdialog"><form data-report="{pid}" method="dialog">'
            f'<h3>🚩 {L("بلّغ عن هذا المنتج", "Report this product")}</h3>'
            f'<p class="muted">{L("ليش تبلّغ؟", "Why are you reporting it?")}</p>{radios}'
            f'<div class="rrow"><button class="rbtn">{L("أرسل البلاغ", "Send report")}</button>'
            f'<button type="button" class="rclose">{L("إلغاء", "Cancel")}</button></div>'
            f'<p class="rdone" hidden>✅ {L("شكراً، وصل بلاغك وبتراجعه إدارة السوق.", "Thanks — the souq team will review your report.")}</p>'
            '</form></dialog>')


def _product_block(p, slug: str | None = None) -> str:
    keys = p.keys()
    more = (f'<a class="share" style="text-align:center;text-decoration:none;color:var(--ink)" href="/s/{slug}">'
            f'🏪 {L("كل منتجات البائع", "All products from this seller")}</a>' if slug else "")
    share = ('<button class="share" onclick="(async()=>{const u=location.origin+\'/p/' + str(p["id"]) + '\';'
             'try{if(navigator.share){await navigator.share({title:document.title,url:u});return}}catch(e){return}'
             'location.href=\'https://wa.me/?text=\'+encodeURIComponent(document.title+\' \'+u)})()">'
             f'📤 {L("شارك", "Share")}</button>')
    avail = p["avail"] if "avail" in keys and p["avail"] in ("pickup", "delivery", "both") else "pickup"
    badges = []
    if avail in ("pickup", "both"):
        badges.append(f'<span class="pbadge">🏪 {L("استلام من البائع", "Pick up from the seller")}</span>')
    if avail in ("delivery", "both"):
        badges.append(f'<span class="pbadge del">🚚 {L("توصيل للبيت", "Home delivery")}</span>')
    tip_ar = p["tip_ar"] if "tip_ar" in keys else None
    tip_en = p["tip_en"] if "tip_en" in keys else None
    tip = f'<p class="tip">💡 {Le(tip_ar, tip_en)}</p>' if (tip_ar or tip_en) else ""

    modes = ""
    if avail == "both":
        modes = ('<div class="modes">'
                 f'<label><input type="radio" name="mode-{p["id"]}" value="pickup" checked> 🏪 {L("استلام من البائع", "Pick up from the seller")}</label>'
                 f'<label><input type="radio" name="mode-{p["id"]}" value="delivery"> 🚚 {L("توصيل للبيت", "Deliver to my home")}</label></div>')
    default_mode = "delivery" if avail == "delivery" else "pickup"
    price = p["price_aed"]
    unit = escape(p["unit"] or "")
    order = (
        f'<div class="orderbox" data-id="{p["id"]}" data-price="{"" if price is None else price}" data-unit="{unit}" '
        f'data-name-ar="{escape(p["name_ar"] or p["name_en"] or "")}" data-name-en="{escape(p["name_en"] or p["name_ar"] or "")}" '
        f'data-mode="{default_mode}">'
        f'<div class="qty"><span>{L("الكمية", "Quantity")}</span>'
        '<button type="button" data-step="-1" aria-label="-">−</button><output>1</output>'
        '<button type="button" data-step="1" aria-label="+">+</button>'
        '<b class="total"></b></div>' + modes +
        f'<details><summary>{L("شوف رسالة الطلب", "Preview the order message")}</summary><pre class="preview"></pre></details>'
        f'<a class="btn" href="/p/{p["id"]}/order?mode={default_mode}">{L("اطلب الآن على الواتساب", "Order now on WhatsApp")}</a>'
        + (f'<a class="paybtn" href="/p/{p["id"]}/pay?mode={default_mode}">{L("ادفع الحين", "Pay now")} '
           f'<span class="paylogos">Apple Pay · {L("بطاقة", "Card")}</span><small>{L("تجريبي", "Test")}</small></a>'
           if payments.enabled() and price is not None and price >= 2 else "")
        + '</div>')
    return (
        f'<div class="product">{_gallery(p)}<div class="body">'
        f'<div class="pbadges">{"".join(badges)}</div>'
        f'<h2 style="margin:0 0 8px">{Le(p["name_ar"], p["name_en"])}</h2>'
        f'<p class="price">{_price(p)}</p>'
        f'<p>{Le(p["description_ar"], p["description_en"])}</p>'
        f"{_variety_note(p)}{tip}{order}{_safety()}{share}{more}"
        f'<p class="muted">{L("الطلب يتم مباشرة مع البائع في الظفرة، بدون عمولة.", "You order directly from the seller in Al Dhafra, with no commission.")}</p>'
        f'{_report(p)}'
        "</div></div>")


def product(p, slug: str | None = None, catalog_json: list | None = None) -> str:
    body = (_nav(solid=True) + f'<div class="wrap" style="padding-top:84px">{_product_block(p, slug)}</div>'
            + STORE_SCRIPT + assistant_ui.widget(catalog_json or []))
    return page(f"{p['name_ar'] or p['name_en']} · سوق الظفرة", body, STORE_STYLE,
                f"{p['name_en'] or p['name_ar']} · Dhafra Souq")


def seller(slug: str, products, chosen=None, catalog_json: list | None = None) -> str:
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
    badges = tile_badges(products)
    tiles = "".join(_tile(x, f'/s/{slug}?p={x["id"]}#p{x["id"]}', chosen is not None and x["id"] == chosen["id"],
                          badges.get(x["id"], ""))
                    for x in products)
    body = (
        _nav(solid=True)
        + f'<section class="profile reveal"><div class="avatar">{ICONS.get(top_cat, "🛍️")}</div>'
        f"<div><h1>{title}</h1><p>{sub}</p></div></section>"
        + featured
        + f'<h3 class="section-title reveal">{L("منتجات البائع", "This seller&#39;s products")}</h3>'
        f'<section class="shop" style="padding-top:0"><div class="tiles">{tiles}</div></section>'
        + STORE_SCRIPT + assistant_ui.widget(catalog_json or []))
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
    """Printable card with a QR code for the seller's shop or stall."""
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
    """One printable poster for entrances, majlis and shops: shop QR + sell QR."""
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


def order_message(p, page_url: str, qty: int = 1, mode: str = "pickup", lang: str = "ar",
                  paid_ref: str = "") -> str:
    """Ready-made WhatsApp order: product, quantity, total and pickup/delivery."""
    price = p["price_aed"]
    num = lambda v: int(v) if float(v).is_integer() else round(v, 2)
    unit = f" / {p['unit']}" if p["unit"] else ""
    if lang == "en":
        lines = ["Hello 👋 I'd like to order from Dhafra Souq:",
                 f"• {p['name_en'] or p['name_ar']} × {qty}"]
        if price is not None:
            lines.append(f"• Price: AED {num(price)}{unit} — total AED {num(price * qty)}")
        lines.append("• I'll pick it up from you" if mode == "pickup" else "• Please deliver it to my home")
        if paid_ref:
            lines.append(f"• ✅ Paid online (TEST mode) — ref {paid_ref}")
        lines.append(page_url)
    else:
        lines = ["السلام عليكم 👋 أبا أطلب من سوق الظفرة:",
                 f"• {p['name_ar'] or p['name_en']} × {qty}"]
        if price is not None:
            lines.append(f"• السعر: {num(price)} درهم{unit} — المجموع {num(price * qty)} درهم")
        lines.append("• بستلمه منك" if mode == "pickup" else "• أبا توصيل للبيت")
        if paid_ref:
            lines.append(f"• ✅ دفعت أونلاين (وضع تجريبي) — رقم العملية {paid_ref}")
        lines.append(page_url)
    return "\n".join(lines)


def whatsapp_order_link(producer: str, p, page_url: str, qty: int = 1, mode: str = "pickup",
                        lang: str = "ar") -> str:
    digits = "".join(ch for ch in producer if ch.isdigit())
    return f"https://wa.me/{digits}?text={quote(order_message(p, page_url, qty, mode, lang))}"


def policy() -> str:
    body = (_nav(solid=True) + '<main style="max-width:760px;margin:0 auto;padding:0 16px">'
            + policy_page.body() + "</main>" + STORE_SCRIPT)
    return page("الشروط والخصوصية · سوق الظفرة", body, STORE_STYLE + policy_page.STYLE, "Terms & privacy · Dhafra Souq")


def paid(p, ok: bool, amount: str, wa_link: str | None) -> str:
    """After the Stripe test checkout: confirmation and a ready message to the seller."""
    if ok:
        inner = (f'<h1>✅ {L("تم الدفع", "Payment done")}</h1>'
                 f'<p class="pill-test">{L("وضع تجريبي — ما انخصم أي مبلغ حقيقي", "Test mode — no real money was charged")}</p>'
                 f'<p><b>{Le(p["name_ar"], p["name_en"])}</b><br>{escape(amount)}</p>'
                 f'<p>{L("آخر خطوة: أرسل تأكيد الطلب للبائع عشان يجهزه لك.", "Last step: send the order to the seller so they can prepare it.")}</p>'
                 f'<a class="btn" href="{escape(wa_link or "#")}">{L("📲 أرسل الطلب للبائع على الواتساب", "📲 Send the order to the seller on WhatsApp")}</a>')
    else:
        inner = (f'<h1>⚠️ {L("ما تم الدفع", "Payment not completed")}</h1>'
                 f'<p>{L("ما انخصم شي. تقدر ترجع وتجرب مرة ثانية أو تطلب على الواتساب وتدفع عند الاستلام.", "Nothing was charged. Go back to try again, or order on WhatsApp and pay on delivery.")}</p>'
                 + (f'<a class="btn" href="/p/{p["id"]}">{L("رجوع للمنتج", "Back to the product")}</a>' if p else ""))
    body = (_nav(solid=True) + '<main style="max-width:520px;margin:0 auto;padding:110px 18px 30px;text-align:center">'
            f'<div class="paidcard">{inner}</div></main>' + STORE_SCRIPT)
    style = ("<style>.paidcard{background:#fff;border-radius:22px;padding:26px 20px;box-shadow:0 6px 18px rgba(60,30,10,.08)}"
             ".paidcard h1{color:var(--date);margin:0 0 10px}.pill-test{display:inline-block;background:#fff4d6;"
             "border:1px solid #f0d58a;border-radius:12px;padding:4px 12px;font-size:13px}</style>")
    return page("الدفع · سوق الظفرة", body, STORE_STYLE + style, "Payment · Dhafra Souq")
