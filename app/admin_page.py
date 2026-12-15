"""Market admin: approve new sellers, handle buyer reports, block bad numbers.

Everything sellers wrote is put on the page with textContent, never as HTML."""
from .i18n import HEAD, TOGGLE, fill, title_en

PAGE = """<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>إدارة سوق الظفرة</title>""" + title_en("Dhafra Souq admin") + HEAD + """
<style>
  :root { --sand:#f6eddc; --palm:#3f6b3a; --date:#7a3e1d; --ink:#2b211b; --muted:#6f625a; --red:#b3261e; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif; background:var(--sand); color:var(--ink); }
  header { display:flex; justify-content:space-between; align-items:center; padding:14px 18px; background:#fffaf1;
           border-bottom:1px solid #eadfcb; position:sticky; top:0; z-index:2; }
  header b { color:var(--date); font-size:18px; }
  main { max-width:980px; margin:0 auto; padding:18px; }
  .card { background:#fff; border-radius:18px; padding:16px; margin:0 0 16px; box-shadow:0 4px 14px rgba(60,30,10,.06); }
  h2 { margin:0 0 12px; font-size:18px; color:var(--date); display:flex; gap:8px; align-items:center; }
  h2 .n { background:var(--date); color:#fff; border-radius:12px; font-size:13px; padding:1px 9px; }
  .row { display:flex; gap:12px; align-items:center; padding:10px 0; border-top:1px solid #f1e8d8; flex-wrap:wrap; }
  .row:first-of-type { border-top:0; }
  .row img { width:64px; height:64px; object-fit:contain; border-radius:10px; background:#faf6ee; }
  .grow { flex:1; min-width:180px; }
  .grow b { display:block; } .muted { color:var(--muted); font-size:13px; }
  .tag { display:inline-block; font-size:12px; padding:2px 8px; border-radius:10px; background:#f3e9d6; margin:2px 0 0 4px; }
  .tag.red { background:#fbe3e1; color:var(--red); }
  .btns { display:flex; gap:6px; flex-wrap:wrap; }
  button.act { font:inherit; font-size:14px; border:0; border-radius:12px; padding:8px 12px; cursor:pointer; font-weight:600; }
  .ok { background:var(--palm); color:#fff; } .no { background:var(--red); color:#fff; } .soft { background:#efe6d6; color:var(--ink); }
  .empty { color:var(--muted); padding:6px 0; }
  .login { max-width:380px; margin:12vh auto; text-align:center; }
  .login input { width:100%; font:inherit; font-size:16px; padding:12px 14px; border-radius:14px; border:1px solid #d9cbb2; margin:12px 0; }
  .note { background:#fff4d6; border:1px solid #f0d58a; border-radius:14px; padding:10px 14px; margin:0 0 16px; font-size:14px; }
  .err { color:var(--red); min-height:1.4em; }
  .sub { display:flex; flex-direction:column; gap:6px; margin-top:6px; width:100%; padding-inline-start:12px; }
</style></head><body>
<header><b>🛡️ {{إدارة سوق الظفرة|Dhafra Souq admin}}</b><div style="display:flex;gap:8px;align-items:center">__TOGGLE__
<button class="act soft" id="out" hidden>{{خروج|Sign out}}</button></div></header>
<main>
  <section class="login card" id="login">
    <h2 style="justify-content:center">🔑 {{دخول الإدارة|Admin sign-in}}</h2>
    <p class="muted">{{اكتب مفتاح الإدارة (ADMIN_KEY) اللي في إعدادات Render.|Enter the ADMIN_KEY from the Render settings.}}</p>
    <form id="lf"><input type="password" id="key" autocomplete="current-password" required
      data-ph-ar="مفتاح الإدارة" data-ph-en="Admin key">
    <button class="act ok" style="width:100%">{{دخول|Sign in}}</button></form>
    <p class="err" id="lerr"></p>
  </section>
  <div id="app" hidden>
    __NOTE__
    <section class="card"><h2>⏳ {{بائعين ينتظرون الموافقة|Sellers waiting for approval}} <span class="n" id="n1">0</span></h2><div id="pending"></div></section>
    <section class="card"><h2>🚩 {{بلاغات الزبائن|Buyer reports}} <span class="n" id="n2">0</span></h2><div id="reported"></div></section>
    <section class="card"><h2>👥 {{كل البائعين|All sellers}} <span class="n" id="n3">0</span></h2><div id="sellers"></div></section>
    <section class="card"><h2>🔑 {{بائع نسي كلمة السر|A seller forgot the password}}</h2>
      <p class="muted">{{اكتب رقمه، وأرسل له الرمز على الواتساب. يكتب الرمز وكلمة سر جديدة في صفحة البيع.|Enter their number, then send them the code on WhatsApp. They type it with a new password on the selling page.}}</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap"><input id="rphone" type="tel" dir="ltr" placeholder="05X XXX XXXX" style="flex:1;min-width:160px;padding:9px;border-radius:10px;border:1px solid #ddd;font:inherit">
        <button type="button" class="act" id="rgo">{{أعطني رمز|Get a code}}</button></div>
      <p id="rout" style="font-size:15px"></p></section>
  </div>
</main>
<script>
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var key = null;
  try { key = sessionStorage.getItem('souq_admin'); } catch (e) {}
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(cls, ar, en, fn) { var b = el('button', 'act ' + cls, T(ar, en)); b.type = 'button'; b.onclick = fn; return b; }
  async function call(path, body) {
    var r = await fetch(path, {method: body ? 'POST' : 'GET', headers: Object.assign({'X-Admin-Key': key || ''},
      body ? {'Content-Type': 'application/json'} : {}), body: body ? JSON.stringify(body) : undefined});
    if (r.status === 401 || r.status === 429 || r.status === 503) { var d = await r.json().catch(function () { return {}; }); throw new Error(d.detail || r.status); }
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  }
  document.addEventListener('click', async function (e) {
    if (!e.target || !e.target.closest || !e.target.closest('#rgo')) return;
    var out = document.getElementById('rout'); out.textContent = '';
    try {
      var d = await call('/api/admin/reset-code', {phone: document.getElementById('rphone').value});
      out.textContent = T('الرمز: ' + d.code + ' — ينتهي بعد ' + d.minutes + ' دقيقة. أرسله للبائع على الواتساب ' + d.phone,
                          'Code: ' + d.code + ' — valid ' + d.minutes + ' minutes. Send it to the seller on WhatsApp ' + d.phone);
    } catch (x) { out.textContent = /404|No account/.test(String(x.message)) ? T('ما في حساب بهالرقم.', 'No account with this number.') : T('ما نجح: ', 'Failed: ') + x.message; }
  });
  function img(p) { var i = el('img'); i.alt = ''; i.loading = 'lazy'; if (p.photo) i.src = '/media/' + encodeURIComponent(p.photo); return i; }
  function productLine(p) {
    var g = el('div', 'grow'); g.append(el('b', null, (T(p.name_ar, p.name_en) || p.name_ar || p.name_en || '') ));
    g.append(el('span', 'muted', (p.price_aed != null ? p.price_aed + ' ' + T('درهم', 'AED') : '') + (p.shop ? ' · ' + (T(p.shop, p.shop_en || p.shop)) : '')));
    return g;
  }
  async function act(path, body, ask) {
    if (ask && !confirm(ask)) return;
    try { await call(path, body); load(); } catch (e) { alert(e.message); }
  }
  function render(d) {
    var pend = $('pending'); pend.textContent = ''; $('n1').textContent = d.pending.length;
    if (!d.pending.length) pend.append(el('p', 'empty', T('ما في أحد ينتظر 👍', 'Nobody is waiting 👍')));
    d.pending.forEach(function (s) {
      var row = el('div', 'row'), g = el('div', 'grow');
      g.append(el('b', null, (s.name ? s.name + ' · ' : '') + (s.shop || T('بدون اسم محل', 'No shop name'))));
      g.append(el('span', 'muted', s.contact + ' · ' + (s.created_at || '').slice(0, 10)));
      var b = el('div', 'btns');
      b.append(btn('ok', '✅ موافقة', '✅ Approve', function () { act('/api/admin/seller', {contact: s.contact, action: 'approve'}); }));
      b.append(btn('no', '⛔ حظر', '⛔ Block', function () { act('/api/admin/seller', {contact: s.contact, action: 'block'}, T('تحظر هذا الرقم؟ منتجاته بتنشال.', 'Block this number? Their products will be removed.')); }));
      var wa = el('a', 'act soft', T('💬 كلّمه', '💬 Message')); wa.href = 'https://wa.me/' + s.contact.replace(/\\D/g, ''); wa.target = '_blank'; wa.rel = 'noopener'; wa.style.textDecoration = 'none';
      b.append(wa);
      row.append(g, b);
      var sub = el('div', 'sub');
      d.waiting_products.filter(function (p) { return p.contact === s.contact; }).forEach(function (p) {
        var r2 = el('div', 'row'); r2.append(img(p), productLine(p)); sub.append(r2);
      });
      row.append(sub); pend.append(row);
    });
    var rep = $('reported'); rep.textContent = ''; $('n2').textContent = d.reported.length;
    if (!d.reported.length) rep.append(el('p', 'empty', T('ما في بلاغات 👍', 'No reports 👍')));
    d.reported.forEach(function (p) {
      var row = el('div', 'row'), g = productLine(p);
      var tags = el('div');
      tags.append(el('span', 'tag red', p.reports + ' ' + T('بلاغ', 'reports')));
      if (p.status === 'review') tags.append(el('span', 'tag', T('مخفي للمراجعة', 'Hidden for review')));
      p.reasons.forEach(function (r) { tags.append(el('span', 'tag', d.reasons[r] || r)); });
      g.append(tags);
      var b = el('div', 'btns');
      b.append(btn('ok', '✔️ سليم، رجّعه', '✔️ Fine, restore', function () { act('/api/admin/product', {id: p.id, action: 'keep'}); }));
      b.append(btn('soft', '🗑️ شيل المنتج', '🗑️ Remove product', function () { act('/api/admin/product', {id: p.id, action: 'remove'}); }));
      b.append(btn('no', '⛔ احظر البائع', '⛔ Block seller', function () { act('/api/admin/seller', {contact: p.contact, action: 'block'}, T('تحظر البائع وتشيل كل منتجاته؟', 'Block the seller and remove all their products?')); }));
      row.append(img(p), g, b); rep.append(row);
    });
    var sel = $('sellers'); sel.textContent = ''; $('n3').textContent = d.sellers.length;
    if (!d.sellers.length) sel.append(el('p', 'empty', T('ما في بائعين للحين', 'No sellers yet')));
    var label = {pending: ['⏳ ينتظر', '⏳ Waiting'], approved: ['✅ معتمد', '✅ Approved'], blocked: ['⛔ محظور', '⛔ Blocked']};
    d.sellers.forEach(function (s) {
      var row = el('div', 'row'), g = el('div', 'grow');
      g.append(el('b', null, (s.name ? s.name + ' · ' : '') + (s.shop || T('بدون اسم محل', 'No shop name'))));
      g.append(el('span', 'muted', s.contact + ' · ' + T('منشور: ', 'live: ') + s.live + (s.waiting ? ' · ' + T('ينتظر: ', 'waiting: ') + s.waiting : '')));
      var st = label[s.status] || [s.status, s.status];
      g.append(el('span', 'tag' + (s.status === 'blocked' ? ' red' : ''), T(st[0], st[1])));
      var b = el('div', 'btns');
      if (s.status === 'blocked') b.append(btn('soft', '↩️ فك الحظر', '↩️ Unblock', function () { act('/api/admin/seller', {contact: s.contact, action: 'unblock'}); }));
      else b.append(btn('no', '⛔ حظر', '⛔ Block', function () { act('/api/admin/seller', {contact: s.contact, action: 'block'}, T('تحظر هذا الرقم؟ منتجاته بتنشال.', 'Block this number? Their products will be removed.')); }));
      if (s.status === 'pending') b.prepend(btn('ok', '✅ موافقة', '✅ Approve', function () { act('/api/admin/seller', {contact: s.contact, action: 'approve'}); }));
      if (s.account) b.append(btn('soft', '🔑 كلمة سر جديدة', '🔑 New password', async function () {
        if (!confirm(T('تسوي كلمة سر مؤقتة لهذا البائع؟ بتطلع لك عشان ترسلها له.', 'Make a temporary password for this seller? You will see it to send to them.'))) return;
        try { var r = await call('/api/admin/reset', {contact: s.contact});
          prompt(T('كلمة السر المؤقتة (أرسلها للبائع على الواتساب):', 'Temporary password (send it to the seller on WhatsApp):'), r.password);
        } catch (e) { alert(e.message); } }));
      row.append(g, b); sel.append(row);
    });
  }
  async function load() {
    try {
      var d = await call('/api/admin/overview');
      $('login').hidden = true; $('app').hidden = false; $('out').hidden = false; render(d);
    } catch (e) {
      try { sessionStorage.removeItem('souq_admin'); } catch (x) {}
      key = null; $('app').hidden = true; $('login').hidden = false; $('out').hidden = true;
      $('lerr').textContent = String(e.message).indexOf('Wrong') >= 0 ? T('المفتاح غلط', 'Wrong key')
        : String(e.message).indexOf('ADMIN_KEY') >= 0 ? T('الإدارة مقفلة: لازم تحط ADMIN_KEY في Render', 'Admin is off: set ADMIN_KEY in Render')
        : String(e.message).indexOf('Too many') >= 0 ? T('محاولات كثيرة، انتظر شوي', 'Too many tries, wait a bit') : (key === null ? '' : e.message);
    }
  }
  $('lf').addEventListener('submit', function (e) {
    e.preventDefault(); key = $('key').value.trim(); $('key').value = '';
    try { sessionStorage.setItem('souq_admin', key); } catch (x) {}
    load();
  });
  $('out').onclick = function () { try { sessionStorage.removeItem('souq_admin'); } catch (x) {} key = null; location.reload(); };
  if (key) load();
})();
</script></body></html>"""

OFF_NOTE = ('<div class="note">{{⚠️ الموافقة على البائعين الجدد مقفلة لأن ADMIN_KEY مب محطوط. البلاغات تشتغل.|'
            '⚠️ New-seller approval is off because ADMIN_KEY is not set. Reports still work.}}</div>')


def render(approval: bool) -> str:
    html = PAGE.replace("__TOGGLE__", TOGGLE).replace("__NOTE__", "" if approval else OFF_NOTE)
    return fill(html)
