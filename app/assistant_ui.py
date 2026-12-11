"""رفيج — the visible AI shopping assistant on every store page.

It asks the server (/api/ask, which uses the AI on the souq's own products). If the server can't be
reached (weak signal in the desert, or the page saved as a file) the same rules run on the device,
over a small copy of the catalog embedded in the page.
"""
import json

from .ai import DELIVERY_WORDS, GIFT_WORDS, KEYWORDS
from .i18n import L

STYLE = """
<style>
  .ask-hero { width:100%; box-sizing:border-box; max-width:640px; margin:22px auto 0; background:rgba(255,255,255,.72); backdrop-filter:blur(8px);
              border:1px solid rgba(122,62,29,.18); border-radius:22px; padding:16px; text-align:start;
              box-shadow:0 10px 30px rgba(60,30,10,.10); }
  .ask-hero h3 { margin:0 0 4px; font-size:17px; color:var(--date); }
  .ask-hero p.sub { margin:0 0 10px; color:var(--muted); font-size:13px; }
  .ask-row { display:flex; gap:8px; width:100%; box-sizing:border-box; }
  .ask-row input { width:0; }
  .ask-row input { flex:1; min-width:0; font:inherit; font-size:16px; padding:12px 14px; border-radius:14px;
                   border:1px solid #d9cbb2; background:#fff; }
  .ask-row button { font:inherit; border:0; border-radius:14px; padding:0 16px; cursor:pointer; font-weight:700; }
  .ask-go { background:var(--palm); color:#fff; }
  .ask-mic { background:#fff; border:1px solid #d9cbb2 !important; font-size:18px; }
  .ask-mic.rec { background:#c0392b; color:#fff; }
  .ask-chips { display:flex; gap:6px; flex-wrap:wrap; margin-top:10px; }
  .ask-chips button { font:inherit; font-size:13px; border:1px solid #d9cbb2; background:#fff; border-radius:16px;
                      padding:6px 12px; cursor:pointer; }
  .fab { position:fixed; inset-inline-end:16px; bottom:16px; z-index:30; border:0; border-radius:28px;
         background:var(--palm); color:#fff; font:inherit; font-weight:700; padding:13px 18px; cursor:pointer;
         box-shadow:0 10px 24px rgba(63,107,58,.35); transition:opacity .2s, transform .2s; }
  .fab.away { opacity:0; transform:translateY(20px); pointer-events:none; }
  .sheet-bg { position:fixed; inset:0; background:rgba(20,10,5,.35); z-index:40; display:none; }
  .sheet { position:fixed; z-index:41; inset:auto 0 0 0; max-height:86vh; overflow:auto; background:var(--sand);
           border-radius:22px 22px 0 0; padding:16px 16px 24px; display:none; box-shadow:0 -10px 30px rgba(0,0,0,.15); }
  .sheet.open, .sheet-bg.open { display:block; }
  .sheet-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; }
  .sheet-head b { font-size:17px; color:var(--date); }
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
  @media (min-width:900px) { .sheet { inset:auto auto 24px 24px; width:430px; border-radius:22px; max-height:78vh; }
                              html[dir=rtl] .sheet { inset:auto 24px 24px auto; } .sheet-bg { background:transparent; } }
</style>
"""


def hero_box() -> str:
    """The assistant shown right on the home page, so visitors and judges meet the AI at once."""
    chips = [("🎁 بوكس هدية بـ 300 درهم", "🎁 Gift box for AED 300", "أبا بوكس هدية بـ 300 درهم", "A gift box for 300 AED"),
             ("🍯 وين ألقى عسل سدر؟", "🍯 Where's Sidr honey?", "وين ألقى عسل سدر؟", "Where can I find Sidr honey?"),
             ("🚚 شو يوصل بعد المهرجان؟", "🚚 What delivers after?", "شو المنتجات اللي توصل بعد المهرجان؟", "Which products deliver after the festival?")]
    buttons = "".join(
        f'<button type="button" data-q-ar="{qa}" data-q-en="{qe}">{L(a, e)}</button>' for a, e, qa, qe in chips)
    return (
        '<div class="ask-hero reveal" id="ask">'
        f'<h3>✨ {L("اسأل رفيج — مساعد السوق الذكي", "Ask Rafeej — the souq&#39;s AI assistant")}</h3>'
        f'<p class="sub">{L("اكتب أو تكلم باللهجة: هدية، سعر، منتج، أو مزرعة. يجاوب من منتجات السوق الحقيقية.", "Type or speak: a gift, a price, a product or a farm. It answers from the real products in the souq.")}</p>'
        '<form class="ask-row" data-ask-form>'
        '<input name="q" autocomplete="off" data-ph-ar="مثال: أبا هدية لأمي بـ 200 درهم" '
        'data-ph-en="e.g. a gift for my mum for 200 AED">'
        '<button type="button" class="ask-mic" data-mic aria-label="Speak">🎙️</button>'
        f'<button class="ask-go">{L("اسأل", "Ask")}</button></form>'
        f'<div class="ask-chips">{buttons}</div></div>')


def widget(catalog: list[dict]) -> str:
    """Floating button + answer sheet + the script. `catalog` feeds the on-device fallback."""
    data = json.dumps({"products": catalog, "keywords": KEYWORDS, "gift": GIFT_WORDS,
                       "delivery": DELIVERY_WORDS}, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")
    return (
        STYLE
        + f'<button type="button" class="fab" data-open-ask>✨ {L("اسأل رفيج", "Ask Rafeej")}</button>'
        '<div class="sheet-bg" data-close-ask></div>'
        '<section class="sheet" role="dialog" aria-label="Rafeej" id="askSheet">'
        f'<div class="sheet-head"><b>✨ {L("رفيج", "Rafeej")}</b>'
        '<button type="button" data-close-ask aria-label="Close">×</button></div>'
        '<div id="askLog"></div>'
        '<form class="ask-row" data-ask-form><input name="q" autocomplete="off" '
        'data-ph-ar="اسأل عن منتج، سعر، أو هدية" data-ph-en="Ask about a product, price or gift">'
        '<button type="button" class="ask-mic" data-mic aria-label="Speak">🎙️</button>'
        f'<button class="ask-go">{L("اسأل", "Ask")}</button></form></section>'
        f'<script type="application/json" id="souq-data">{data}</script>'
        + SCRIPT)


SCRIPT = r"""<script>
(function () {
  var D = JSON.parse(document.getElementById('souq-data').textContent);
  var sheet = document.getElementById('askSheet'), bg = document.querySelector('.sheet-bg'), log = document.getElementById('askLog');
  var lang = function () { return document.documentElement.lang === 'en' ? 'en' : 'ar'; };
  var IMG = function (p) { return p.photo ? ((window.SOUQ_IMG && window.SOUQ_IMG(p.photo)) || '/media/' + p.photo) : null; };
  var LINK = function (p) { return (window.SOUQ_LINK && window.SOUQ_LINK(p)) || '/s/' + p.seller + '?p=' + p.id + '#p' + p.id; };
  var num = function (v) { return Number(v).toLocaleString('en-US'); };
  function open() { sheet.classList.add('open'); bg.classList.add('open'); }
  function close() { sheet.classList.remove('open'); bg.classList.remove('open'); }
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
    document.querySelectorAll('.orderbox, .ask-hero').forEach(function (x) { io.observe(x); });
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
    var matched = pool.filter(function (p) { return score(p) > 0; });
    if (cats.length || (matched.length && !gift)) pool = matched.length ? matched : pool;
    pool.sort(function (a, b) { return score(b) - score(a) || (a.price_aed || 0) - (b.price_aed || 0); });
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
    return {answer: (ar ? 'لقيت لك ' + picks.length + ' منتجات تناسب طلبك.' : 'I found ' + picks.length + ' products for you.')
              + (delivery ? (ar ? ' وكلها توصلك بعد المهرجان.' : ' All can be delivered after the festival.') : ''),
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

  async function ask(q, audio) {
    open(); if (q) say('me', q);
    var wait = say('bot thinking', lang() === 'en' ? 'Rafeej is thinking…' : 'رفيج يفكر…');
    try {
      if (location.protocol === 'file:') throw new Error('offline file');
      var fd = new FormData(); fd.append('q', q || ''); fd.append('lang', lang());
      if (audio) fd.append('audio', audio, 'voice.' + (audio.type.indexOf('mp4') >= 0 ? 'm4a' : 'webm'));
      var ctrl = new AbortController(), timer = setTimeout(function () { ctrl.abort(); }, 15000);
      var r = await fetch('/api/ask', {method: 'POST', body: fd, signal: ctrl.signal}); clearTimeout(timer);
      if (!r.ok) throw new Error(await r.text());
      var res = await r.json(); wait.remove();
      if (audio && res.question) say('me', '🎙️ ' + res.question);
      show(res, false);
    } catch (e) {
      wait.remove();
      if (audio) { say('bot', lang() === 'en' ? 'Voice needs internet — please type your question.' : 'الصوت يحتاج إنترنت، اكتب سؤالك لو سمحت.'); return; }
      show(localAsk(q), true);
    }
  }

  document.querySelectorAll('[data-ask-form]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      e.preventDefault(); var i = f.querySelector('input'), q = i.value.trim(); if (!q) return; i.value = ''; ask(q);
    });
  });
  document.querySelectorAll('[data-q-ar]').forEach(function (b) {
    b.onclick = function () { ask(lang() === 'en' ? b.getAttribute('data-q-en') : b.getAttribute('data-q-ar')); };
  });
  var rec = null, chunks = [];
  document.querySelectorAll('[data-mic]').forEach(function (b) {
    b.onclick = async function () {
      if (rec && rec.state === 'recording') { rec.stop(); return; }
      try {
        var stream = await navigator.mediaDevices.getUserMedia({audio: true});
        rec = new MediaRecorder(stream); chunks = [];
        rec.ondataavailable = function (e) { chunks.push(e.data); };
        rec.onstop = function () {
          stream.getTracks().forEach(function (t) { t.stop(); });
          document.querySelectorAll('[data-mic]').forEach(function (x) { x.classList.remove('rec'); x.textContent = '🎙️'; });
          ask('', new Blob(chunks, {type: rec.mimeType || 'audio/webm'}));
        };
        rec.start(); document.querySelectorAll('[data-mic]').forEach(function (x) { x.classList.add('rec'); x.textContent = '⏹️'; });
      } catch (e) { alert(lang() === 'en' ? 'Microphone not available' : 'المايك غير متاح'); }
    };
  });
})();
</script>"""
