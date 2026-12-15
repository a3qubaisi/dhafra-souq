"""AI Support — the visible AI shopping assistant on every store page.

It asks the server (/api/ask, which uses the AI on the souq's own products). If the server can't be
reached (weak signal in the desert, or the page saved as a file) the same rules run on the device,
over a small copy of the catalog embedded in the page.
"""
import json

from . import dates
from .ai import CATEGORIES, DELIVERY_WORDS, GIFT_WORDS, search_words, section_words, STOP_WORDS
from .i18n import L

STYLE = """
<style>
  .ask-row { display:flex; gap:8px; width:100%; box-sizing:border-box; }
  .ask-row input { width:0; }
  .ask-row input { flex:1; min-width:0; font:inherit; font-size:16px; padding:12px 12px; border-radius:14px;
                   border:1px solid #d9cbb2; background:#fff; }
  .ask-row button { font:inherit; border:0; border-radius:14px; padding:0 14px; cursor:pointer; font-weight:700; }
  .ask-go { background:var(--palm); color:#fff; }
  .ask-mic { background:#fff; border:1px solid #d9cbb2 !important; font-size:18px; }
  .ask-mic.rec { background:#c0392b; color:#fff; }
  .fab { position:fixed; right:18px; bottom:20px; z-index:30; width:62px; height:62px; border-radius:50%;
         cursor:pointer; padding:0; display:flex; align-items:center; justify-content:center;
         border:3px solid transparent; box-shadow:0 8px 22px rgba(60,30,10,.22);
         background:linear-gradient(#fff, #fff) padding-box, linear-gradient(135deg, #ecd5a6, #c79a55) border-box;
         transition:opacity .2s, transform .2s; }
  .fab svg { width:30px; height:30px; }
  .fab .spark { position:absolute; top:-4px; right:-2px; font-size:16px; }
  .fab.away { opacity:0; transform:translateY(20px); pointer-events:none; }
  .fab.hidden-open { opacity:0; pointer-events:none; }
  .sheet-bg { position:fixed; inset:0; background:rgba(20,10,5,.35); z-index:40; display:none; }
  .sheet { position:fixed; z-index:41; inset:auto 0 0 0; max-height:86vh; overflow:auto; background:var(--sand);
           border-radius:22px 22px 0 0; padding:16px 16px 24px; display:none; box-shadow:0 -10px 30px rgba(0,0,0,.15); }
  .sheet-bg.open { display:block; }
  .sheet.open { display:flex; flex-direction:column; min-height:62vh; }
  #askLog { flex:1; }
  .sheet-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; }
  .sheet-head b { font-size:17px; color:var(--ink); display:block; }
  .sheet-head small { color:var(--muted); font-size:12px; }
  .hello { padding:18px 4px 14px; }
  .hello p { margin:0 0 4px; font-size:19px; color:var(--ink); }
  .hello h4 { margin:0; font-size:24px; line-height:1.35; font-weight:700; color:var(--ink); }
  .hello h4.tw { color:#b8863b; min-height:1.35em; }
  .hello h4.tw i { display:inline-block; width:2px; height:.9em; background:#b8863b; margin-inline-start:3px;
                   vertical-align:-.1em; animation:blink 1s steps(1) infinite; }
  @keyframes blink { 50% { opacity:0; } }
  .voice { position:fixed; inset:0; z-index:60; background:#0d0a07; color:#f4ead8; display:none;
           flex-direction:column; align-items:center; justify-content:center; padding:24px 18px 28px; }
  .voice.on { display:flex; }
  html.voice-on body { overflow:hidden; }
  .orb-wrap { flex:1; display:flex; align-items:center; justify-content:center; width:100%; }
  .orb { position:relative; width:min(46vw, 230px); aspect-ratio:1; border-radius:50%; overflow:hidden;
         background:linear-gradient(160deg, #9c6a2a 0%, #c4914a 42%, #fff8ea 56%, #e6c891 74%, #d1a965 100%);
         box-shadow:0 0 60px rgba(216,176,110,.25); transition:transform .4s ease; }
  .orb i, .orb b { position:absolute; inset:-30%; border-radius:45%; filter:blur(18px); opacity:.75; }
  .orb i { background:radial-gradient(circle at 35% 30%, #c18f45 0 30%, transparent 55%); animation:drift 9s linear infinite; }
  .orb b { background:radial-gradient(circle at 65% 70%, #fff8ea 0 22%, transparent 50%); animation:drift 13s linear infinite reverse; }
  @keyframes drift { to { transform:rotate(360deg); } }
  @keyframes breathe { 0%,100% { transform:scale(1); } 50% { transform:scale(1.08); } }
  @keyframes think { 0%,100% { transform:scale(.94); } 50% { transform:scale(1); } }
  .voice[data-state=listening] .orb { animation:breathe 1.6s ease-in-out infinite; }
  .voice[data-state=listening] .orb i { animation-duration:3s; }
  .voice[data-state=thinking] .orb { animation:think .9s ease-in-out infinite; }
  .voice[data-state=thinking] .orb i, .voice[data-state=thinking] .orb b { animation-duration:1.6s; }
  .vcap { min-height:3.2em; max-width:560px; text-align:center; font-size:17px; line-height:1.6; margin:0 0 18px; color:#efe2c8; }
  .vbar { display:flex; gap:10px; align-items:center; width:100%; max-width:560px; }
  .vpill { flex:1; display:flex; align-items:center; background:#26201a; border:1px solid #3a3027; border-radius:30px; padding:4px 6px 4px 16px; min-width:0; }
  html[dir=rtl] .vpill { padding:4px 16px 4px 6px; }
  .vpill input { flex:1; min-width:0; background:none; border:0; color:#f4ead8; font:inherit; font-size:16px; padding:12px 0; outline:none; }
  .vpill input::placeholder { color:#9b8c78; }
  .vpill button { border:0; width:38px; height:38px; border-radius:50%; background:#d8b06e; color:#1b140d; font-size:18px; font-weight:700; cursor:pointer; }
  .vbtn { flex:0 0 auto; width:56px; height:56px; border-radius:50%; border:1px solid #3a3027; background:#26201a; color:#f4ead8;
          display:flex; align-items:center; justify-content:center; cursor:pointer; font-size:20px; }
  .vbtn svg { width:24px; height:24px; }
  .vbtn .slash { display:none; } .vbtn.off .slash { display:inline; }
  .vbtn.vx { background:#f6f0e6; color:#1b140d; border-color:#f6f0e6; }
  .sheet-head button { border:0; background:none; font-size:22px; cursor:pointer; }
  .msg { border-radius:16px; padding:11px 14px; margin:8px 0; line-height:1.6; max-width:92%; }
  .msg.me { background:#e7efdc; margin-inline-start:auto; }
  .msg.bot { background:#fff; }
  .msg .src { display:block; font-size:11px; color:var(--muted); margin-top:4px; }
  .recs { display:grid; gap:8px; margin:6px 0 10px; }
  .rec { display:flex; gap:10px; align-items:center; background:#fff; border-radius:14px; padding:8px;
         text-decoration:none; color:var(--ink); border:1px solid #eadfcb; }
  .rec img, .rec .ni { width:58px; height:58px; border-radius:10px; object-fit:cover; flex:0 0 auto;
                       display:flex; align-items:center; justify-content:center; font-size:28px; background:#ead9bd; }
  .rec b { display:block; font-size:14px; } .rec small { color:var(--muted); }
  .rec .pr { margin-inline-start:auto; font-weight:700; color:var(--date); white-space:nowrap; }
  .box-total { background:var(--palm); color:#fff; border-radius:14px; padding:10px 14px; font-weight:700;
               display:flex; justify-content:space-between; }
  .thinking { color:var(--muted); font-size:14px; }
  @media (min-width:900px) { .sheet { inset:auto 24px 96px auto; width:400px; border-radius:22px; max-height:74vh; }
                              .sheet.open { min-height:0; } #askLog { flex:none; }
                              .sheet-bg.open { display:none; } }
</style>
"""


MIC = ('<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3" fill="none" '
       'stroke="currentColor" stroke-width="1.8"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" fill="none" '
       'stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><path class="slash" d="M4 4l16 16" '
       'stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>')

BUBBLE = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3h11A2.5 2.5 0 0 1 20 5.5v8'
          'a2.5 2.5 0 0 1-2.5 2.5H10l-4.2 3.4c-.5.4-1.3 0-1.3-.6V16A2.5 2.5 0 0 1 4 13.5z" fill="none" '
          'stroke="#2b211b" stroke-width="1.8" stroke-linejoin="round"/><circle cx="8.5" cy="9.5" r="1.2" fill="#2b211b"/>'
          '<circle cx="12" cy="9.5" r="1.2" fill="#2b211b"/><circle cx="15.5" cy="9.5" r="1.2" fill="#2b211b"/></svg>')


def widget(catalog: list[dict]) -> str:
    """Floating button + answer sheet + the script. `catalog` feeds the on-device fallback."""
    catalog = [dict(p, variety=dates.place(p)[0], sub=dates.place(p)[1]) for p in catalog]
    used = {p.get("category") for p in catalog}
    sections = [{"id": c, "en": en, "ar": ar} for c, (en, ar) in CATEGORIES.items() if c in used and c != "other"]
    data = json.dumps({"products": catalog, "sections": sections, "varieties": dates.public_list(),
                       "dtypes": {k: [a, e] for k, (a, e, _i) in dates.TYPES.items()}, "keywords": search_words(), "general": section_words(), "stop": STOP_WORDS, "gift": GIFT_WORDS,
                       "delivery": DELIVERY_WORDS}, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")
    return (
        STYLE
        + f'<button type="button" class="fab" data-open-ask aria-label="AI Support">{BUBBLE}</button>'
        '<div class="sheet-bg" data-close-ask></div>'
        '<section class="sheet" role="dialog" aria-label="AI Support" id="askSheet">'
        f'<div class="sheet-head"><div><b>{L("المساعد الذكي", "AI Support")}</b><small>{L("سوق الظفرة", "Dhafra Souq")}</small></div>'
        '<button type="button" data-close-ask aria-label="Close">×</button></div>'
        f'<div class="hello"><p>{L("مرحبا!", "Hello!")}</p>'
        f'<h4>{L("أقدر أساعدك في", "How can I help you with")}</h4><h4 class="tw" aria-live="polite"><span></span><i></i></h4></div>'
        '<div id="askLog"></div>'
        '<form class="ask-row" data-ask-form><input name="q" autocomplete="off" '
        'data-ph-ar="اكتب رسالتك…" data-ph-en="Type a message…">'
        '<button type="button" class="ask-mic" data-mic aria-label="Speak">🎙️</button>'
        f'<button class="ask-go">{L("اسأل", "Ask")}</button></form></section>'
        '<div class="voice" id="voiceMode" data-state="idle" role="dialog" aria-label="Voice">'
        '<div class="orb-wrap"><div class="orb"><i></i><b></b></div></div>'
        '<p class="vcap" aria-live="polite"></p>'
        '<div class="vbar"><form class="vpill"><input autocomplete="off" '
        'data-ph-ar="اسأل المساعد الذكي…" data-ph-en="Ask AI Support…"><button aria-label="Send">↑</button></form>'
        f'<button type="button" class="vbtn" data-vmute aria-label="Mic">{MIC}</button>'
        '<button type="button" class="vbtn vx" data-vclose aria-label="Close">✕</button></div></div>'
        f'<script type="application/json" id="souq-data">{data}</script>'
        + SCRIPT)


SCRIPT = r"""<script>
(function () {
  var D = JSON.parse(document.getElementById('souq-data').textContent);
  var sheet = document.getElementById('askSheet'), bg = document.querySelector('.sheet-bg'), log = document.getElementById('askLog');
  var lang = function () { return document.documentElement.lang === 'en' ? 'en' : 'ar'; };
  // Typewriter: cycles through the real products in the souq.
  (function () {
    var box = document.querySelector('.hello .tw span');
    if (!box) return;
    var i = 0, k = 0, del = false;
    function names() {
      var seen = {}, out = [];
      (D.sections || []).forEach(function (c) {
        var n = lang() === 'en' ? c.en : c.ar;
        if (n && !seen[n]) { seen[n] = 1; out.push(n); }
      });
      (D.products || []).forEach(function (p) {
        var n = lang() === 'en' ? (p.name_en || p.name_ar) : (p.name_ar || p.name_en);
        if (n && !seen[n]) { seen[n] = 1; out.push(n); }
      });
      return out.length ? out : [lang() === 'en' ? 'gifts' : 'الهدايا'];
    }
    function tick() {
      var list = names(), w = list[i % list.length], end = lang() === 'en' ? '.' : '';
      if (!del) { k++; box.textContent = w.slice(0, k) + (k >= w.length ? end : '');
        if (k >= w.length) { del = true; return setTimeout(tick, 1400); } }
      else { k--; box.textContent = w.slice(0, Math.max(k, 0));
        if (k <= 0) { del = false; i++; return setTimeout(tick, 300); } }
      setTimeout(tick, del ? 35 : 75);
    }
    document.addEventListener('souq-lang', function () { k = 0; del = false; });
    tick();
  })();
  var IMG = function (p) { return p.photo ? ((window.SOUQ_IMG && window.SOUQ_IMG(p.photo)) || '/media/' + p.photo) : null; };
  var LINK = function (p) { return (window.SOUQ_LINK && window.SOUQ_LINK(p)) || '/s/' + p.seller + '?p=' + p.id + '#p' + p.id; };
  var num = function (v) { return Number(v).toLocaleString('en-US'); };
  var fabBtn = document.querySelector('.fab');
  function open() { sheet.classList.add('open'); bg.classList.add('open'); fabBtn && fabBtn.classList.add('hidden-open'); }
  function close() { sheet.classList.remove('open'); bg.classList.remove('open'); fabBtn && fabBtn.classList.remove('hidden-open'); }
  document.querySelectorAll('[data-open-ask]').forEach(function (b) { b.onclick = function () { open(); sheet.querySelector('input').focus(); }; });
  document.querySelectorAll('[data-close-ask]').forEach(function (b) { b.onclick = close; });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
  // Step aside while an order button or the home assistant box is on screen, so it never covers them.
  var fab = document.querySelector('.fab'), seen = new Set();
  if (fab && 'IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) seen.add(e.target); else seen.delete(e.target); });
      fab.classList.toggle('away', seen.size > 0);
    });
    document.querySelectorAll('.orderbox').forEach(function (x) { io.observe(x); });
  }

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function say(cls, text) { var m = el('div', 'msg ' + cls, text); log.append(m); m.scrollIntoView({block: 'nearest'}); return m; }

  // Same rules as the server's ask_rules(), for when there is no connection.
  function norm(t) { return (t || '').replace(/[٠-٩]/g, function (d) { return '٠١٢٣٤٥٦٧٨٩'.indexOf(d); }).toLowerCase(); }
  function giftBox(pool, score, limit) {
    var priced = pool.filter(function (p) { return p.price_aed; }), box = [], total = 0;
    priced.slice().sort(function (a, b) { return a.price_aed - b.price_aed || score(b) - score(a); }).forEach(function (p) {
      if (box.length < 4 && !box.some(function (b) { return b.category === p.category; }) && total + p.price_aed <= limit) { box.push(p); total += p.price_aed; }
    });
    box.slice().forEach(function (item, i) {
      var up = priced.slice().sort(function (a, b) { return b.price_aed - a.price_aed; }).find(function (p) {
        return p.category === item.category && box.indexOf(p) < 0 && p.price_aed > item.price_aed && total - item.price_aed + p.price_aed <= limit;
      });
      if (up) { total += up.price_aed - item.price_aed; box[i] = up; }
    });
    return box;
  }
  var LIST_WORDS = ['اصناف التمور', 'انواع التمور', 'اصناف التمر', 'انواع التمر', 'date varieties', 'types of dates', 'kinds of dates', 'dates varieties'];
  function clean(t) { return norm(t).replace(/\u0651/g, '').replace(/[أإآ]/g, 'ا'); }
  function dateAnswer(q, ar) {
    var cq = clean(q), V = D.varieties || [], TY = D.dtypes || {};
    var dated = D.products.filter(function (p) { return p.category === 'dates'; });
    if (LIST_WORDS.some(function (w) { return cq.indexOf(clean(w)) >= 0; })) {
      var parts = Object.keys(TY).map(function (k) {
        return TY[k][ar ? 0 : 1] + ' (' + V.filter(function (v) { return v.type === k; }).length + ')'; });
      return {answer: ar ? 'تمور الظفرة ' + V.length + ' صنف في 4 أقسام: ' + parts.join('، ') + '. اسألني عن أي صنف، مثلاً: شو هو الخنيزي؟'
                         : 'Al Dhafra has ' + V.length + ' date varieties in 4 groups: ' + parts.join(', ') + '. Ask me about any of them, e.g. what is Khenaizi?',
              products: dated.slice(0, 5), bundle: null};
    }
    var words = [];
    V.forEach(function (v) { v.words.forEach(function (w) { words.push([clean(w), v]); }); });
    words.sort(function (a, b) { return b[0].length - a[0].length; });
    var hit = null;
    for (var i = 0; i < words.length; i++) { if (cq.indexOf(words[i][0]) >= 0) { hit = words[i][1]; break; } }
    if (!hit) return null;
    var kin = function (k) { return !!k && (k === hit.id || k.indexOf(hit.id + '_') === 0 || hit.id.indexOf(k + '_') === 0); };
    var same = dated.filter(function (p) { return kin(p.variety); });
    var near = dated.filter(function (p) { return p.variety !== hit.id && p.sub === hit.type; });
    var t = TY[hit.type] || ['', ''];
    var head = ar ? hit.ar + ' (' + t[0] + '): ' + hit.desc_ar : hit.en + ' (' + t[1] + '): ' + hit.desc_en;
    var tail = same.length ? (ar ? ' متوفر عند البائعين، شوفه تحت.' : ' Available from our sellers, see below.')
             : near.length ? (ar ? ' ما في ' + hit.ar + ' للحين، بس هذي من نفس القسم.' : ' No ' + hit.en + ' listed yet, but here are others from the same group.')
             : (ar ? ' ما في بائع منزّله للحين.' : ' No seller has listed it yet.');
    return {answer: head + tail, products: same.concat(near).slice(0, 5), bundle: null};
  }
  function localAsk(q) {
    q = norm(q); var ar = lang() !== 'en';
    var m = q.match(/(\d+(?:\.\d+)?)/), budget = m ? parseFloat(m[1]) : null;
    var has = function (ws) { return ws.some(function (w) { return q.indexOf(w) >= 0; }); };
    var gift = has(D.gift), delivery = has(D.delivery);
    var cats = Object.keys(D.keywords).filter(function (c) { return has(D.keywords[c]); });
    var tokens = q.split(/[^\p{L}\p{N}]+/u).filter(function (t) { return t.length >= 3 && !/^\d+$/.test(t); });
    var score = function (p) {
      var t = norm([p.name_ar, p.name_en, p.description_ar, p.description_en, p.shop].join(' '));
      return (cats.indexOf(p.category) >= 0 ? 2 : 0) + tokens.filter(function (k) { return t.indexOf(k) >= 0; }).length;
    };
    var pool = D.products.filter(function (p) { return p.price_aed != null || !gift; });
    if (delivery) pool = pool.filter(function (p) { return p.avail === 'delivery' || p.avail === 'both'; });
    var base = pool.slice();
    var matched = pool.filter(function (p) { return score(p) > 0; });
    if (cats.length || (matched.length && !gift)) pool = matched.length ? matched : pool;
    if (cats.length && !gift) {
      var inCat = pool.filter(function (p) {
        var name = norm([p.name_ar, p.name_en].join(' '));
        return cats.indexOf(p.category) >= 0 || tokens.some(function (k) { return name.indexOf(k) >= 0; });
      });
      if (inCat.length) pool = inCat;
    }
    if (!gift) {
      var variants = function (t) {
        var out = [t];
        ['وال', 'بال', 'لل', 'ال', 'و', 'ب'].forEach(function (pre) {
          if (t.indexOf(pre) === 0 && t.length - pre.length >= 3) out.push(t.slice(pre.length));
        });
        return out;
      };
      var extra = D.gift.concat(D.delivery);
      var spec = tokens.filter(function (t) {
        return D.stop.indexOf(t) < 0
          && !variants(t).some(function (v) { return D.general.indexOf(v) >= 0; })
          && !extra.some(function (w) { return t.indexOf(w) >= 0; });
      });
      var byName = function (p) {
        var name = norm([p.name_ar, p.name_en].join(' '));
        return spec.filter(function (t) { return variants(t).some(function (v) { return name.indexOf(v) >= 0; }); }).length;
      };
      var best = base.reduce(function (m, p) { return Math.max(m, byName(p)); }, 0);
      if (best) pool = base.filter(function (p) { return byName(p) === best; });
    }
    pool.sort(function (a, b) { return score(b) - score(a) || (a.price_aed || 0) - (b.price_aed || 0); });
    if (!gift) { var about = dateAnswer(q, ar); if (about) return about; }
    if (gift) {
      var limit = budget || 300, box = giftBox(pool, score, limit), total = box.reduce(function (s, p) { return s + p.price_aed; }, 0);
      if (!box.length) return {answer: ar ? 'ما لقيت بوكس داخل ' + num(limit) + ' درهم.' : "I couldn't fit a box within AED " + num(limit) + '.', products: [], bundle: null};
      return {answer: box.length === 1
                ? (ar ? 'لقيت لك هدية وحدة ضمن ميزانيتك: ' + num(total) + ' درهم من ' + num(limit) + '.' : 'I found one gift within your budget: AED ' + num(total) + ' of ' + num(limit) + '.')
                : (ar ? 'جهزت لك بوكس هدية من ' + box.length + ' منتجات من أقسام مختلفة، المجموع ' + num(total) + ' درهم ضمن ميزانيتك ' + num(limit) + '.'
                      : "Here's a gift box of " + box.length + ' items from different sections: AED ' + num(total) + ', within your AED ' + num(limit) + '.'),
              products: box, bundle: {ids: box.map(function (p) { return p.id; }), total: total}};
    }
    if (budget != null) pool = pool.filter(function (p) { return p.price_aed == null || p.price_aed <= budget; });
    var picks = pool.slice(0, 5);
    if (!picks.length) return {answer: ar ? 'ما لقيت شي يطابق طلبك. جرّب كلمة ثانية.' : "I couldn't find a match. Try another word.", products: [], bundle: null};
    return {answer: (picks.length === 1 ? (ar ? 'لقيت لك منتج واحد يناسب طلبك.' : 'I found one product for you.')
                     : (ar ? 'لقيت لك ' + picks.length + ' منتجات تناسب طلبك.' : 'I found ' + picks.length + ' products for you.'))
              + (delivery ? (ar ? ' وكلها فيها توصيل للبيت.' : ' All offer home delivery.') : ''),
            products: picks, bundle: null};
  }

  function show(res, local) {
    var m = say('bot', res.answer);
    if (local) m.append(el('span', 'src', lang() === 'en' ? 'Answered on your phone (offline)' : 'تم الرد من جهازك (بدون إنترنت)'));
    if (!res.products.length) return;
    var list = el('div', 'recs');
    res.products.forEach(function (p) {
      var a = el('a', 'rec'); a.href = LINK(p); a.addEventListener('click', close);
      var src = IMG(p);
      if (src) { var i = el('img'); i.src = src; i.alt = ''; a.append(i); } else a.append(el('span', 'ni', '🛍️'));
      var t = el('div'); t.append(el('b', null, lang() === 'en' ? (p.name_en || p.name_ar) : (p.name_ar || p.name_en)),
        el('small', null, [p.shop, (p.avail === 'delivery' || p.avail === 'both') ? (lang() === 'en' ? '🚚 delivers' : '🚚 توصيل') : ''].filter(Boolean).join(' · ')));
      a.append(t);
      if (p.price_aed != null) a.append(el('span', 'pr', lang() === 'en' ? 'AED ' + num(p.price_aed) : num(p.price_aed) + ' درهم'));
      list.append(a);
    });
    log.append(list);
    if (res.bundle) {
      var tot = el('div', 'box-total');
      tot.append(el('span', null, lang() === 'en' ? '🎁 Gift box total' : '🎁 مجموع البوكس'),
                 el('span', null, lang() === 'en' ? 'AED ' + num(res.bundle.total) : num(res.bundle.total) + ' درهم'));
      log.append(tot);
    }
    list.scrollIntoView({block: 'nearest'});
  }

  var convo = [];
  var FOLLOW = /^(كم|بكم|وكم|سعره|سعرها|سعر|عنه|عنها|منه|منها|هذا|هذي|اياه|ايش هو|شو هو|وش هو|يوصل|توصيل|how much|price|is it|does it|and the|what about)/i;   // this chat's turns, sent along so follow-ups ("كم سعره؟") make sense
  async function ask(q, audio) {
    open(); if (q) say('me', q);
    var wait = say('bot thinking', lang() === 'en' ? 'Thinking…' : 'لحظة…');
    try {
      if (location.protocol === 'file:') throw new Error('offline file');
      var fd = new FormData(); fd.append('q', q || ''); fd.append('lang', lang());
      fd.append('history', JSON.stringify(convo.slice(-6)));
      if (document.documentElement.classList.contains('voice-on')) fd.append('voice', '1');
      if (audio) fd.append('audio', audio, 'voice.' + (audio.type.indexOf('mp4') >= 0 ? 'm4a' : 'webm'));
      var ctrl = new AbortController(), timer = setTimeout(function () { ctrl.abort(); }, 15000);
      var r = await fetch('/api/ask', {method: 'POST', body: fd, signal: ctrl.signal}); clearTimeout(timer);
      if (!r.ok) throw new Error(await r.text());
      var res = await r.json(); wait.remove();
      if (audio && res.question) say('me', '🎙️ ' + res.question);
      convo.push({role: 'user', text: res.question || q}, {role: 'assistant', text: res.answer || ''});
      show(res, false); return res;
    } catch (e) {
      wait.remove();
      if (audio) { var miss = lang() === 'en' ? "I couldn't hear that clearly — please try again or type your question." : 'ما وضح الصوت، جرّب مرة ثانية أو اكتب سؤالك.';
                   say('bot', miss); return {answer: miss, products: []}; }
      var prevQ = convo.filter(function (t) { return t.role === 'user'; }).map(function (t) { return t.text; }).pop();
      var fq = (prevQ && q.trim().split(/\s+/).length <= 4 && FOLLOW.test(q.trim())) ? prevQ + ' ' + q : q;
      var loc = localAsk(fq); convo.push({role: 'user', text: q}, {role: 'assistant', text: loc.answer || ''});
      show(loc, true); return loc;
    }
  }

  document.querySelectorAll('[data-ask-form]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      e.preventDefault(); var i = f.querySelector('input'), q = i.value.trim(); if (!q) return; i.value = ''; ask(q);
    });
  });
  // ---- Voice mode: full-screen orb. Listens with the browser's speech-to-text,
  // falls back to a recorded voice note sent to the server, answers out loud.
  var V = document.getElementById('voiceMode'), vcap = V.querySelector('.vcap'), vmute = V.querySelector('[data-vmute]');
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var sr = null, heard = '', rec = null, chunks = [], vOn = false;
  function T2(ar, en) { return lang() === 'en' ? en : ar; }
  function vState(st, text) {
    V.setAttribute('data-state', st);
    if (text !== undefined) vcap.textContent = text;
    vmute.classList.toggle('off', st !== 'listening');
  }
  // No microphone for the site (not allowed, or a saved file): the keyboard's own mic still works
  // without any permission, so open the box and point to it. The answer is still read out loud.
  function noMic() {
    micOK = false;
    var touch = window.matchMedia && matchMedia('(pointer: coarse)').matches;
    var mac = /Mac/.test(navigator.platform || '');
    vState('idle', touch
      ? T2('المايك مب مسموح للموقع، بس تقدر تتكلم: اضغط 🎙️ في الكيبورد وقول سؤالك، بعدين اضغط ↑', "The site can't use the mic, but you can still talk: tap 🎙️ on your keyboard, say your question, then tap ↑")
      : (mac ? T2('المايك مب مسموح للموقع، بس تقدر تتكلم: اضغط زر 🌐 (Fn) مرتين وقول سؤالك، بعدين اضغط ↑', "The site can't use the mic, but you can still talk: press 🌐 (Fn) twice, say your question, then press ↑")
             : T2('المايك مب مسموح للموقع، بس تقدر تتكلم: اضغط ⊞ Win + H وقول سؤالك، بعدين اضغط ↑', "The site can't use the mic, but you can still talk: press ⊞ Win + H, say your question, then press ↑")));
    var box = V.querySelector('.vpill input'); if (box) { try { box.focus(); } catch (e) {} }
  }
  function canRecord() {
    return location.protocol !== 'file:' && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder;
  }
  // ---- The voice: a natural Emirati-sounding voice from the server; if that is not there (saved file,
  // no AI key, no internet) the best Arabic voice on the device. When it finishes, it listens again.
  var player = null, micOK = true, talkId = 0;
  function stopTalking() {
    talkId++;
    if (player) { try { player.pause(); } catch (e) {} player = null; }
    if (window.speechSynthesis) try { speechSynthesis.cancel(); } catch (e) {}
  }
  function bestVoice() {
    var all = (window.speechSynthesis && speechSynthesis.getVoices()) || [], en = lang() === 'en';
    var mine = all.filter(function (v) { return en ? /^en/i.test(v.lang) : /^ar/i.test(v.lang); });
    var rank = function (v) {
      var n = (v.name || '') + ' ' + (v.lang || '');
      return (/natural|neural|online|premium|enhanced/i.test(n) ? 8 : 0) + (/google|microsoft|siri/i.test(n) ? 3 : 0)
        + (en ? 0 : (/ae|sa|kw|qa|bh|om/i.test(v.lang) ? 4 : 0) + (/hamdan|hamed|fatima|maged|majed|laila|zariyah|shakir/i.test(n) ? 3 : 0));
    };
    return mine.sort(function (a, b) { return rank(b) - rank(a); })[0] || null;
  }
  function deviceVoice(text, done) {
    if (!window.speechSynthesis) return done();
    try {
      speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text), v = bestVoice();
      if (v) u.voice = v; u.lang = v ? v.lang : (lang() === 'en' ? 'en-US' : 'ar-AE'); u.rate = 0.98; u.pitch = 1;
      u.onend = u.onerror = function () { done(); };
      speechSynthesis.speak(u);
    } catch (e) { done(); }
  }
  async function speak(text, then) {
    stopTalking(); var id = talkId;
    var done = function () { if (id === talkId && then) then(); };
    if (!text) return done();
    if (location.protocol !== 'file:') {
      try {
        var ctrl = new AbortController(), timer = setTimeout(function () { ctrl.abort(); }, 12000);
        var r = await fetch('/api/speak', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({text: text, lang: lang()}), signal: ctrl.signal});
        clearTimeout(timer);
        if (id !== talkId) return;
        if (r.ok) {
          var url = URL.createObjectURL(await r.blob());
          if (id !== talkId) return;
          player = new Audio(url);
          player.onended = function () { URL.revokeObjectURL(url); player = null; done(); };
          player.onerror = function () { player = null; deviceVoice(text, done); };
          await player.play();
          return;
        }
      } catch (e) { if (id !== talkId) return; }
    }
    deviceVoice(text, done);
  }
  // Rules answers say "found 2 products"; out loud, name them with their prices like a person would.
  function spoken(res) {
    var txt = (res && res.answer) || '', ps = (res && res.products) || [], en = lang() === 'en';
    if (ps.length && /^(لقيت لك|جهزت لك|I found|Here)/.test(txt)) {
      var items = ps.slice(0, 3).map(function (p) {
        var n = en ? (p.name_en || p.name_ar) : (p.name_ar || p.name_en);
        return p.price_aed != null ? n + (en ? ' for ' + p.price_aed + ' dirhams' : ' بـ ' + p.price_aed + ' درهم') : n;
      });
      txt = (en ? 'We have ' : 'عندنا ') + items.join(en ? ', and ' : '، و') + '.';
    }
    if (txt && !/[؟?]\s*$/.test(txt)) txt += en ? ' Anything else?' : ' تبي شي ثاني؟';
    return txt;
  }
  async function answer(q, audio) {
    vState('thinking', q ? '“' + q + '”' : T2('لحظة…', 'Thinking…'));
    var res = await ask(q, audio);
    if (!vOn) return;
    var n = (res && res.products) ? res.products.length : 0;
    var txt = (res && res.answer) || '';
    vState('answer', txt + (n ? T2('  ← سكّر وشوف المنتجات', '  ← close to see the products') : ''));
    speak(spoken(res), function () {   // then it's your turn again
      if (vOn && micOK && V.getAttribute('data-state') === 'answer') listen();
    });
  }
  async function record() {
    try {
      var stream = await navigator.mediaDevices.getUserMedia({audio: true});
      rec = new MediaRecorder(stream); chunks = [];
      rec.ondataavailable = function (e) { if (e.data && e.data.size) chunks.push(e.data); };
      rec.onstop = function () {
        stream.getTracks().forEach(function (t) { t.stop(); }); var r = rec; rec = null;
        if (!vOn) return;
        if (!chunks.length) return vState('idle', T2('ما سمعت شي، اضغط المايك وجرّب مرة ثانية.', "I didn't catch that — tap the mic and try again."));
        answer('', new Blob(chunks, {type: r.mimeType || 'audio/webm'}));
      };
      rec.start(); vState('listening', T2('أسمعك… اضغط المايك لما تخلص', 'Listening… tap the mic when you are done'));
      setTimeout(function () { if (rec && rec.state === 'recording') rec.stop(); }, 15000);
    } catch (e) {
      noMic();
    }
  }
  function listen() {
    if (!SR) {
      if (canRecord()) return record();
      return noMic();
    }
    var me = sr = new SR(); heard = '';
    sr.lang = lang() === 'en' ? 'en-US' : 'ar-AE';
    sr.interimResults = true; sr.continuous = false; sr.maxAlternatives = 1;
    sr.onresult = function (e) {
      if (sr !== me) return;
      heard = Array.prototype.map.call(e.results, function (r) { return r[0].transcript; }).join(' ').trim();
      if (heard) vcap.textContent = heard;
    };
    sr.onerror = function (e) {
      if (sr !== me) return;
      var why = e.error; sr = null; heard = '';
      if ((why === 'not-allowed' || why === 'service-not-allowed' || why === 'network') && canRecord()) return record();
      if (why === 'not-allowed' || why === 'service-not-allowed')
        return noMic();
      if (why === 'aborted') return;
      vState('idle', T2('ما سمعت شي، اضغط المايك وجرّب مرة ثانية.', "I didn't catch that — tap the mic and try again."));
    };
    sr.onend = function () {
      if (sr !== me) return;
      sr = null;
      if (!vOn) return;
      if (heard) answer(heard); else if (V.getAttribute('data-state') === 'listening')
        vState('idle', T2('ما سمعت شي، اضغط المايك وجرّب مرة ثانية.', "I didn't catch that — tap the mic and try again."));
    };
    try { sr.start(); vState('listening', T2('أسمعك…', 'Listening…')); }
    catch (e) { sr = null; if (canRecord()) record(); else noMic(); }
  }
  function stopListening() {
    if (sr) { var x = sr; heard = heard || ''; x.stop(); }
    if (rec && rec.state === 'recording') rec.stop();
  }
  if (window.speechSynthesis) try { speechSynthesis.getVoices(); speechSynthesis.onvoiceschanged = function () {}; } catch (e) {}
  function openVoice() {
    micOK = true; vOn = true; V.classList.add('on'); document.documentElement.classList.add('voice-on');
    vState('idle', T2('اضغط المايك وتكلم', 'Tap the mic and speak')); listen();
  }
  function closeVoice() {
    vOn = false; if (sr) { try { sr.abort(); } catch (e) {} sr = null; }
    if (rec && rec.state === 'recording') rec.stop();
    stopTalking();
    V.classList.remove('on'); document.documentElement.classList.remove('voice-on'); open();
  }
  document.querySelectorAll('[data-mic]').forEach(function (b) { b.onclick = function () { open(); openVoice(); }; });
  vmute.onclick = function () {
    if (sr || (rec && rec.state === 'recording')) stopListening(); else { stopTalking(); micOK = true; listen(); }
  };
  V.querySelector('[data-vclose]').onclick = closeVoice;
  V.querySelector('form').addEventListener('submit', function (e) {
    e.preventDefault(); var i = this.querySelector('input'), q = i.value.trim(); if (!q) return;
    i.value = ''; if (sr) { try { sr.abort(); } catch (x) {} sr = null; } stopTalking(); answer(q);
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && vOn) closeVoice(); });
})();
</script>"""
