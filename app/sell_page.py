"""Seller screen (installable app): photo + voice → AI listing → edit → publish → QR."""
import json

from .ai import CATEGORIES
from .i18n import HEAD as LANG_HEAD, TOGGLE, fill, title_en
from .pwa import head_tags

_CATS = json.dumps({k: [ar, en] for k, (en, ar) in CATEGORIES.items()}, ensure_ascii=False)

SELL_HTML = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>البيع في سوق الظفرة</title>
""" + title_en("Sell on Dhafra Souq") + LANG_HEAD + head_tags("Dhafra Souq", "#7a3e1d") + """
<style>
  :root { --sand:#f6eddc; --palm:#3f6b3a; --date:#7a3e1d; --ink:#2b211b; --muted:#6f625a; --ok:#1f8f4e; }
  * { box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  body { margin:0; font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif; background:var(--sand);
         color:var(--ink); padding-bottom:env(safe-area-inset-bottom); }
  header { background:var(--date); color:#fff; padding:calc(14px + env(safe-area-inset-top)) 18px 14px;
           display:flex; align-items:center; justify-content:space-between; gap:10px; }
  header h1 { margin:0; font-size:19px; } header small { display:block; opacity:.8; font-size:12px; }
  header a { color:#fff; font-size:13px; text-decoration:none; border:1px solid #ffffff66; padding:6px 10px;
             border-radius:20px; white-space:nowrap; }
  main { max-width:520px; margin:0 auto; padding:14px; }
  .card { background:#fff; border-radius:14px; padding:14px; margin-bottom:12px; }
  .card h2 { margin:0 0 8px; font-size:16px; }
  button { color:var(--ink); }
  .styles { display:flex; flex-wrap:wrap; gap:6px; align-items:center; margin-top:8px; font-size:13px; color:var(--muted); }
  .styles button { font:inherit; font-size:13px; border:1px solid #d9cbb2; background:#fff; border-radius:14px; padding:5px 12px; cursor:pointer; }
  .phint { font-size:13px; color:var(--palm); margin:6px 0 0; }
  .hdr { display:flex; gap:8px; align-items:center; } .hdr .lang { color:#fff; padding:6px 12px; font-size:13px; }
  .big { display:flex; align-items:center; justify-content:center; gap:8px; width:100%; border:2px dashed #c9a77c;
         border-radius:12px; background:#fffaf2; color:var(--date); font-size:17px; padding:16px; cursor:pointer;
         font-family:inherit; }
  .big.on { border-style:solid; background:#fdecea; border-color:#c0392b; color:#c0392b; }
  #previews { display:grid; grid-template-columns:repeat(3,1fr); gap:6px; margin-top:10px; }
  #previews div { position:relative; }
  #previews img { width:100%; height:96px; object-fit:contain; border-radius:8px; display:block;
                  background:repeating-conic-gradient(#eee 0 25%, #fff 0 50%) 0 0 / 14px 14px; }
  #previews button { position:absolute; top:4px; left:4px; border:0; border-radius:50%; width:26px; height:26px;
                     background:rgba(0,0,0,.6); color:#fff; font-size:15px; line-height:26px; padding:0; cursor:pointer; }
  #previews .bgtoggle { top:auto; bottom:4px; left:4px; right:4px; width:auto; height:auto; border-radius:10px;
                        background:rgba(0,0,0,.62); font:inherit; font-size:11px; line-height:1.5; padding:3px 4px;
                        white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  #previews .main-tag { position:absolute; top:4px; right:4px; background:var(--palm); color:#fff; font-size:11px;
                        padding:1px 6px; border-radius:6px; }
  .hint { font-size:12px; color:var(--muted); margin-top:6px; }
  audio { width:100%; margin-top:10px; display:none; }
  label.f { display:block; font-size:13px; color:var(--muted); margin:10px 0 4px; }
  input[type=text], input[type=tel], input[type=number], textarea, select {
    width:100%; border:1px solid #d9cbb2; border-radius:10px; padding:10px; font-family:inherit; font-size:15px;
    background:#fff; }
  textarea { min-height:64px; resize:vertical; }
  .row { display:flex; gap:8px; } .row > div { flex:1; }
  .ltr { direction:ltr; text-align:left; }
  .main { width:100%; background:var(--palm); color:#fff; border:0; border-radius:14px; padding:16px;
          font-size:18px; font-family:inherit; cursor:pointer; margin-top:4px; }
  .main:disabled { background:#a9b8a6; }
  .ghost { background:none; border:1px solid #d9cbb2; border-radius:10px; padding:8px 12px; font-family:inherit;
           cursor:pointer; color:var(--ink); }
  .hidden { display:none !important; }
  body.out .intro, body.out #step1, body.out #step2, body.out #step3, body.out #mineCard { display:none !important; }
  .tabs { display:flex; gap:6px; background:#f3ead9; border-radius:12px; padding:4px; margin-bottom:6px; }
  .tabs button { flex:1; border:0; background:none; border-radius:10px; padding:10px; font:inherit; font-weight:600; cursor:pointer; color:var(--muted); }
  .tabs button.on { background:#fff; color:var(--date); box-shadow:0 1px 4px rgba(0,0,0,.08); }
  input[type=password] { width:100%; border:1px solid #d9cbb2; border-radius:10px; padding:10px; font-family:inherit; font-size:15px; background:#fff; }
  .pw { position:relative; } .pw button { position:absolute; inset-inline-end:6px; top:50%; transform:translateY(-50%);
        border:0; background:none; font-size:18px; cursor:pointer; padding:4px 6px; }
  .aerr { color:#b3261e; font-size:14px; min-height:1.2em; margin:8px 0 0; }
  .who { display:flex; align-items:center; justify-content:space-between; gap:8px; font-size:14px; flex-wrap:wrap; }
  .linkish { background:none; border:0; padding:0; color:var(--date, #7a3e1d); text-decoration:underline; font:inherit; cursor:pointer; }
  #forgotBox, #pwBox { margin-top:10px; } #forgotBox input, #pwBox input { width:100%; }
  .who b { direction:ltr; unicode-bidi:embed; }
  .wait { background:#fff4d6; border:1px solid #f0d58a; border-radius:12px; padding:10px 12px; font-size:14px; margin:0 0 12px; }
  input[readonly] { background:#f6f1e7; color:var(--muted); }
  .check { display:flex; gap:8px; align-items:flex-start; font-size:14px; margin-top:12px; }
  .done img.qr { width:200px; height:200px; display:block; margin:10px auto; }
  .links a { display:block; margin:8px 0; color:var(--palm); font-size:15px; overflow-wrap:anywhere; }
  .mine .item { display:flex; justify-content:space-between; align-items:center; gap:8px;
                border-bottom:1px solid #eee; padding:10px 0; font-size:14px; }
  .mine .item:last-child { border-bottom:0; }
  .stats { color:var(--muted); font-size:12px; }
  .note { font-size:12px; color:var(--muted); text-align:center; margin:10px 4px 20px; }
  .pc { display:none; } .intro { display:none; }
  /* computer / laptop: mouse pointer -> no camera button, choose files instead */
  @media (hover:hover) and (pointer:fine) { .phone-only { display:none; } .pc { display:inline; } .phone { display:none; } }
  /* wide screens: two-column layout instead of a stretched phone screen */
  @media (min-width:900px) {
    header { padding:18px max(28px, calc((100vw - 1100px) / 2)); }
    header h1 { font-size:24px; }
    main { max-width:1100px; padding:24px 28px; }
    .intro { display:flex; gap:14px; margin-bottom:18px; }
    .intro div { flex:1; background:#fff; border-radius:14px; padding:14px 16px; font-size:14px; }
    .intro b { display:block; font-size:22px; color:var(--palm); }
    #step1, #step2 { display:grid; grid-template-columns:1fr 1fr; gap:16px; align-items:start; }
    #step1 .card, #step2 .card { margin:0; }
    #step1 > .main, #step2 > .main, #step2 > p { grid-column:1 / -1; }
    #previews { grid-template-columns:repeat(4,1fr); }
    #previews img { height:110px; }
    #step3, #mineCard { max-width:720px; margin-left:auto; margin-right:auto; }
  }
  .spin { display:inline-block; animation:s 1s linear infinite; } @keyframes s { to { transform:rotate(360deg); } }
</style>
</head>
<body class="out">
<header>
  <div><h1><img src="/icon-64.png" alt="" width="30" height="30" style="width:30px;height:30px;border-radius:8px;vertical-align:middle;margin-inline-end:4px"> {{البيع في سوق الظفرة|Sell on Dhafra Souq}}</h1></div>
  <div class="hdr">""" + TOGGLE + """<a href="/">🛍️ {{السوق|Shop}}</a></div>
</header>
<main>
  <section id="auth" class="card hidden">
    <div class="tabs"><button type="button" class="on" data-tab="login">{{دخول|Sign in}}</button>
      <button type="button" data-tab="signup">{{حساب جديد|New account}}</button></div>
    <p class="hint" id="authHint">{{ادخل برقم الواتساب وكلمة السر عشان تبيع وتشوف منتجاتك من أي جهاز.|Sign in with your WhatsApp number and password to sell and see your products on any device.}}</p>
    <form id="authForm" autocomplete="on">
      <div id="nameWrap" class="hidden"><label class="f">{{الاسم|Name}}</label>
        <input type="text" id="aname" maxlength="60" autocomplete="name"></div>
      <label class="f">{{رقم الواتساب|WhatsApp number}}</label>
      <input type="tel" id="aphone" class="ltr" placeholder="05X XXX XXXX" inputmode="tel" autocomplete="username" required>
      <div id="shopWrap" class="hidden"><label class="f">{{اسم المحل أو المزرعة (اختياري)|Shop or farm name (optional)}}</label>
        <input type="text" id="ashop" maxlength="60" autocomplete="organization"></div>
      <label class="f">{{كلمة السر|Password}}</label>
      <div class="pw"><input type="password" id="apass" minlength="8" maxlength="128" autocomplete="current-password" required>
        <button type="button" id="peek" aria-label="Show password">👁️</button></div>
      <p class="hint hidden" id="pwRule">{{٨ حروف أو أرقام على الأقل.|At least 8 characters.}}</p>
      <p class="aerr" id="aerr"></p>
      <button class="main" id="authGo">{{دخول|Sign in}}</button>
    </form>
    <p class="hint"><button type="button" class="linkish" id="forgotOpen">{{نسيت كلمة السر؟|Forgot your password?}}</button></p>
    <form id="forgotBox" class="hidden" autocomplete="off">
      <p class="hint">{{اكتب رقم الواتساب، وبيوصلك رمز من ٦ أرقام. إذا ما وصلك على الواتساب، كلّم إدارة السوق وبيعطونك الرمز.|Enter your WhatsApp number and you'll get a 6-digit code. If it doesn't arrive on WhatsApp, contact the souq team and they'll give you the code.}}</p>
      <label class="f">{{رقم الواتساب|WhatsApp number}}</label>
      <input type="tel" id="fphone" class="ltr" placeholder="05X XXX XXXX" inputmode="tel">
      <button type="button" class="ghost" id="fsend" style="margin-top:8px">📲 {{أرسل لي الرمز|Send me the code}}</button>
      <p class="hint" id="fsent"></p>
      <label class="f">{{الرمز (٦ أرقام)|Code (6 digits)}}</label>
      <input type="text" id="fcode" class="ltr" inputmode="numeric" maxlength="6" autocomplete="one-time-code" placeholder="123456">
      <label class="f">{{كلمة السر الجديدة|New password}}</label>
      <input type="password" id="fnew" minlength="8" maxlength="128" autocomplete="new-password">
      <p class="hint">{{٨ حروف أو أرقام على الأقل.|At least 8 characters.}}</p>
      <p class="aerr" id="ferr"></p>
      <button class="main" id="fgo">{{غيّر كلمة السر وادخل|Change password and sign in}}</button>
    </form>
  </section>
  <div id="whoCard" class="card who hidden"><span>👤 <b id="whoPhone" dir="ltr"></b> <span id="whoShop" class="hint"></span></span>
    <span style="display:flex;gap:6px;flex-wrap:wrap"><button type="button" class="ghost" id="pwOpen">🔑 {{تغيير كلمة السر|Change password}}</button>
    <button type="button" class="ghost" id="logout">{{خروج|Sign out}}</button></span>
    <form id="pwBox" class="hidden" style="flex-basis:100%;margin-top:10px" autocomplete="off">
      <label class="f">{{كلمة السر الحالية|Current password}}</label><input type="password" id="pold" autocomplete="current-password">
      <label class="f">{{كلمة السر الجديدة|New password}}</label><input type="password" id="pnew" minlength="8" maxlength="128" autocomplete="new-password">
      <p class="aerr" id="perr"></p>
      <button class="main" id="pgo">{{احفظ كلمة السر الجديدة|Save the new password}}</button>
    </form></div>
  <div id="waitNote" class="wait hidden">⏳ {{حسابك جديد: أول منتج بينزل في السوق بعد موافقة الإدارة، وبعدها تنشر على طول.|New account: your first product appears after the souq team approves it; after that you publish straight away.}}</div>
  <div class="intro">
    <div><b>{{١|1}}</b>{{أضف صور منتجك (لين ٦)|Add photos of your product (up to 6)}}</div>
    <div><b>{{٢|2}}</b>{{تكلم أو اكتب الاسم والسعر|Say or type the name and price}}</div>
    <div><b>{{٣|3}}</b>{{الذكاء الاصطناعي يكتب الإعلان وتنشره مع QR|AI writes the listing; publish it with a QR code}}</div>
  </div>
  <section id="step1">
    <div class="card">
      <h2>{{١. صور المنتج (لين ٦)|1. Product photos (up to 6)}}</h2>
      <div class="row">
        <div class="phone-only"><label class="big" for="camera">📷 {{صوّر|Camera}}</label></div>
        <div><label class="big" for="gallery"><span class="phone">🖼️ {{من الألبوم|Gallery}}</span><span class="pc">🖼️ {{اختر صور من جهازك|Choose photos}}</span></label></div>
      </div>
      <input id="camera" type="file" accept="image/*" capture="environment" hidden>
      <input id="gallery" type="file" accept="image/*" multiple hidden>
      <div id="previews"></div>
      <p class="hint" id="photoHint">{{تقدر تضيف لين ٦ صور · الخلفية تنشال تلقائياً|You can add up to 6 photos · the background is removed automatically}}</p>
    </div>
    <div class="card">
      <h2>{{٢. تكلم عن منتجك|2. Describe it by voice}}</h2>
      <p style="margin:0 0 8px;font-size:14px">{{قول اسمه وسعره وشو يميزه|Say its name, price and what makes it special}}</p>
      <button type="button" id="rec" class="big">🎙️ {{سجّل|Record}}</button>
      <audio id="playback" controls></audio>
      <label class="f">{{أو اكتب|Or type}}</label>
      <textarea id="text" data-ph-ar="مثال: تمر خلاص من مزرعتنا في ليوا، الكيلو بـ 45 درهم" data-ph-en="e.g. Khalas dates from our farm in Liwa, 45 AED a kilo"></textarea>
    </div>
    <button id="make" class="main" disabled>✨ {{اكتب إعلاني بالذكاء الاصطناعي|Create my listing with AI}}</button>
  </section>

  <section id="step2" class="hidden">
    <div class="card">
      <h2>{{٣. راجع الإعلان|3. Check your listing}}</h2>
      <label class="f">{{الاسم بالعربي|Name (Arabic)}}</label><input type="text" id="name_ar" list="date-kinds"><datalist id="date-kinds"><!--DATE_KINDS--></datalist>
      <label class="f">{{الاسم بالإنجليزي|Name (English)}}</label><input type="text" id="name_en" class="ltr">
      <div class="row">
        <div><label class="f">{{السعر (درهم)|Price (AED)}}</label><input type="number" id="price_aed" min="0" step="0.5" inputmode="decimal"></div>
        <div><label class="f">{{الوحدة|Unit}}</label><input type="text" id="unit" placeholder="1 kg"></div>
      </div>
      <p class="phint" id="priceHint"></p>
      <label class="f">{{الفئة|Category}}</label><select id="category"></select>
      <label class="f">{{الوصف بالعربي|Description (Arabic)}}</label><textarea id="description_ar"></textarea>
      <label class="f">{{الوصف بالإنجليزي|Description (English)}}</label><textarea id="description_en" class="ltr"></textarea>
      <div class="styles"><span>✨ {{خل الذكاء الاصطناعي يعيد كتابة الوصف:|Let AI rewrite the description:}}</span>
        <button type="button" data-style="short">{{قصير|Short}}</button>
        <button type="button" data-style="heritage">{{تراثي|Heritage}}</button>
        <button type="button" data-style="tourist">{{للسياح|For tourists}}</button></div>
      <label class="f">💡 {{معلومة سريعة (الموسم أو الاستخدام)|Quick tip (season or use)}}</label>
      <input type="text" id="tip_ar" maxlength="200">
      <input type="text" id="tip_en" class="ltr" maxlength="200" style="margin-top:6px">
    </div>
    <div class="card">
      <h2>{{متى يقدر الزبون يطلب؟|When can customers order?}}</h2>
      <label class="check"><input type="checkbox" id="pickup" checked><span>🏪 {{الزبون يستلم مني (من محلي أو مزرعتي)|Customers pick up from me (my shop or farm)}}</span></label>
      <label class="check"><input type="checkbox" id="delivery"><span>🚚 {{أوصّله للبيت (الطلب على الواتساب)|I deliver to homes (order on WhatsApp)}}</span></label>
    </div>
    <div class="card">
      <h2>{{٤. محلك ورقم واتساب|4. Your shop and WhatsApp number}}</h2>
      <label class="f">{{اسم المحل أو المزرعة (اختياري)|Shop or farm name (optional)}}</label>
      <input type="text" id="shop" maxlength="60" data-ph-ar="مثال: مزرعة الظفرة للتمور" data-ph-en="e.g. Al Dhafra Date Farm">
      <label class="f">{{رقم واتساب للطلبات|WhatsApp number for orders}}</label>
      <input type="tel" id="whatsapp" class="ltr" placeholder="05X XXX XXXX" inputmode="tel" autocomplete="tel">
      <p class="hint hidden" id="waNote">{{هذا رقم حسابك، والطلبات بتوصلك عليه.|This is your account number; orders come to it.}}</p>
      <label class="check"><input type="checkbox" id="consent">
        <span>{{أوافق على ظهور رقمي في صفحة المنتج ليطلب مني الزوار مباشرة، وعلى <a href="/policy" target="_blank">الشروط والخصوصية</a>.|I agree my number appears on the product page so visitors can order from me, and to the <a href="/policy" target="_blank">terms &amp; privacy</a>.}}</span></label>
    </div>
    <button id="publish" class="main" disabled>🚀 {{انشر|Publish}}</button>
    <p style="text-align:center"><button class="ghost" id="back">↩︎ {{رجوع|Back}}</button></p>
  </section>

  <section id="step3" class="hidden">
    <div class="card done" style="text-align:center">
      <h2 id="doneLive">🎉 {{تم النشر!|Published!}}</h2>
      <div id="donePending" class="hidden">
        <h2>⏳ {{وصلنا منتجك!|We got your product!}}</h2>
        <p>{{بينزل في السوق بعد مراجعة سريعة من إدارة السوق، مرة وحدة بس لأول منتج. هذا عشان نحمي البائعين والزبائن من الاحتيال.|It will appear after a quick check by the souq team — only for your first product. This protects sellers and buyers from fraud.}}</p>
      </div>
      <img class="qr" id="qr" alt="QR">
      <div class="links" id="doneLinks">
        <a id="pageLink" target="_blank"></a>
        <a id="posterLink" target="_blank">🖨️ {{اطبع ملصق QR لمحلك|Print the QR poster for your shop}}</a>
      </div>
      <button class="ghost" id="share">📤 {{شارك|Share}}</button>
    </div>
    <button class="main" id="another">➕ {{أضف منتج آخر|Add another product}}</button>
  </section>

  <div id="mineCard" class="card hidden" style="margin-top:12px">
    <h2>{{منتجاتي|My products}}</h2>
    <div id="mine" class="mine"></div>
  </div>
  <p class="note">{{منتجاتك محفوظة في حسابك. لا نأخذ أي عمولة — الطلب يتم بينك وبين الزبون مباشرة.|Your products are saved in your account. No commission — orders go straight between you and the customer.}}</p>
</main>

<script>
const CATS = """ + _CATS + """;
const $ = id => document.getElementById(id);
const FIELDS = ["name_ar","name_en","price_aed","unit","category","description_ar","description_en","tip_ar","tip_en"];
function store(k, f) { try { return JSON.parse(localStorage.getItem(k)) ?? f; } catch (e) { return f; } }
function save(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
let key = store("souq_key", null);
if (!key) { key = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2) + Date.now()); save("souq_key", key); }
let photos = [], audio = null, audioType = "", draftId = null, recorder = null, chunks = [], lastUrl = "";

for (const [k, label] of Object.entries(CATS)) { const o = document.createElement("option"); o.value = k; o.textContent = T(label[0], label[1]); $("category").append(o); }
$("whatsapp").value = store("souq_phone", "");
$("shop").value = store("souq_shop", "");

function ready1() { $("make").disabled = !(photos.length || audio || $("text").value.trim()); }
function ready2() { $("publish").disabled = !($("consent").checked && $("whatsapp").value.replace(/\\D/g, "").length >= 9 && ($("name_ar").value.trim() || $("name_en").value.trim())); }
["whatsapp","name_ar","name_en"].forEach(id => $(id).addEventListener("input", ready2));
$("consent").addEventListener("change", ready2);
$("text").addEventListener("input", ready1);

const MAX_PHOTOS = 6;
async function addPhotos(e) {
  const files = [...e.target.files]; e.target.value = "";
  for (const f of files) {
    if (photos.length >= MAX_PHOTOS) { alert(T("الحد ٦ صور", "Up to 6 photos")); break; }
    if (!f.type.startsWith("image")) continue;
    $("photoHint").textContent = T("✨ نشيل الخلفية…", "✨ Removing the background…");
    const p = await shrink(f); p.source = f; photos.push(p);
  }
  drawPhotos(); ready1();
}
function drawPhotos() {
  const box = $("previews"); box.innerHTML = "";
  photos.forEach((b, i) => {
    const d = document.createElement("div"), img = document.createElement("img"), x = document.createElement("button");
    img.src = URL.createObjectURL(b); img.alt = "";
    x.type = "button"; x.textContent = "×"; x.setAttribute("aria-label", "Remove photo");
    x.onclick = () => { photos.splice(i, 1); drawPhotos(); ready1(); };
    d.append(img, x);
    if (b.cut || b.uncut) {                 // background removed: let the seller keep the original instead
      const u = document.createElement("button"); u.type = "button"; u.className = "bgtoggle";
      u.textContent = b.cut ? T("↺ رجّع الخلفية", "↺ Keep background") : T("✨ شيل الخلفية", "✨ Remove background");
      u.onclick = async () => { const nb = await shrink(b.source, !b.cut); nb.source = b.source; nb.uncut = !nb.cut; photos[i] = nb; drawPhotos(); };
      d.append(u);
    }
    if (i === 0) { const t = document.createElement("span"); t.className = "main-tag"; t.textContent = T("الرئيسية", "Main"); d.append(t); }
    box.append(d);
  });
  const cuts = photos.filter(b => b.cut).length;
  $("photoHint").textContent = photos.length ? `${photos.length} / ${MAX_PHOTOS} ` + T("صور", "photos")
    + (cuts ? T(" · ✨ شلنا الخلفية تلقائياً", " · ✨ background removed automatically") : "")
    : T("تقدر تضيف لين ٦ صور · الخلفية تنشال تلقائياً", "You can add up to 6 photos · the background is removed automatically");
}
$("camera").addEventListener("change", addPhotos);
$("gallery").addEventListener("change", addPhotos);
// Plain background (white, grey, black, one colour) behind the product → transparent, like the souq's photos.
// A busy background (a room, a table, hands) is left alone, so a real photo is never damaged.
function cutout(c) {
  const ctx = c.getContext("2d"), w = c.width, h = c.height, n = w * h, TOL = 12;
  let im; try { im = ctx.getImageData(0, 0, w, h); } catch (e) { return false; }
  const d = im.data;
  for (let i = 3; i < d.length; i += 40) if (d[i] < 250) return false;          // already transparent
  const br = [], bgc = [0, 0, 0], edge = [];
  for (let x = 0; x < w; x++) edge.push(x, (h - 1) * w + x);
  for (let y = 0; y < h; y++) edge.push(y * w, y * w + w - 1);
  for (let k = 0; k < 3; k++) { const v = edge.map(i => d[i * 4 + k]).sort((a, b) => a - b); bgc[k] = v[v.length >> 1]; }
  const dist = new Uint8Array(n);
  for (let i = 0; i < n; i++) dist[i] = Math.max(Math.abs(d[i*4] - bgc[0]), Math.abs(d[i*4+1] - bgc[1]), Math.abs(d[i*4+2] - bgc[2]));
  if (edge.filter(i => dist[i] <= TOL * 2).length / edge.length < 0.9) return false;   // not a plain background
  const bg = new Uint8Array(n), stack = new Int32Array(n); let top = 0, count = 0;
  for (const i of edge) if (dist[i] <= TOL && !bg[i]) { bg[i] = 1; stack[top++] = i; }
  while (top) {
    const i = stack[--top]; count++; const x = i % w;
    if (x > 0 && !bg[i-1] && dist[i-1] <= TOL) { bg[i-1] = 1; stack[top++] = i - 1; }
    if (x < w - 1 && !bg[i+1] && dist[i+1] <= TOL) { bg[i+1] = 1; stack[top++] = i + 1; }
    if (i >= w && !bg[i-w] && dist[i-w] <= TOL) { bg[i-w] = 1; stack[top++] = i - w; }
    if (i < n - w && !bg[i+w] && dist[i+w] <= TOL) { bg[i+w] = 1; stack[top++] = i + w; }
  }
  const frac = count / n; if (frac < 0.08 || frac > 0.92) return false;          // no clear product
  const erode = (src, r) => {               // keep a pixel only if all pixels within r are product
    const a = new Uint8Array(n), b = new Uint8Array(n);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let ok = 1;
      for (let k = -r; k <= r && ok; k++) { const xx = x + k; if (xx < 0 || xx >= w || !src[y*w+xx]) ok = 0; } a[y*w+x] = ok; }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let ok = 1;
      for (let k = -r; k <= r && ok; k++) { const yy = y + k; if (yy < 0 || yy >= h || !a[yy*w+x]) ok = 0; } b[y*w+x] = ok; }
    return b;
  };
  const fg = new Uint8Array(n); for (let i = 0; i < n; i++) fg[i] = bg[i] ? 0 : 1;
  const outer = erode(fg, 1), inner = erode(fg, 2);
  for (let i = 0; i < n; i++) {
    let a = 0;
    if (outer[i]) a = inner[i] ? 255 : Math.max(0, Math.min(255, Math.round((dist[i] - TOL) / (TOL * 3) * 255)));
    if (a > 0 && a < 250) for (let k = 0; k < 3; k++)                       // take the background colour out of soft edges
      d[i*4+k] = Math.max(0, Math.min(255, Math.round((d[i*4+k] * 255 - bgc[k] * (255 - a)) / a)));
    d[i*4+3] = a;
  }
  ctx.putImageData(im, 0, 0);
  return true;
}
// Any background (a table, a wall, a cloth): a small AI model finds the product, right here on the phone.
let aiSession = null;
function loadAI() {
  if (aiSession) return aiSession;
  aiSession = new Promise((res, rej) => {
    const go = async () => { try {
      ort.env.wasm.wasmPaths = "/ai/"; ort.env.wasm.numThreads = 1;
      res(await ort.InferenceSession.create("/ai/u2netp.onnx", {executionProviders: ["wasm"]}));
    } catch (e) { rej(e); } };
    if (window.ort) return go();
    const sc = document.createElement("script"); sc.src = "/ai/ort.wasm.min.js"; sc.onload = go; sc.onerror = rej; document.head.append(sc);
  });
  aiSession.catch(() => { aiSession = null; });
  return aiSession;
}
async function aiCutout(c) {
  const sess = await loadAI(), S = 320, w = c.width, h = c.height;
  const t = document.createElement("canvas"); t.width = S; t.height = S;
  const tx = t.getContext("2d"); tx.drawImage(c, 0, 0, S, S);
  const px = tx.getImageData(0, 0, S, S).data, n = S * S, inp = new Float32Array(3 * n);
  const mean = [0.485, 0.456, 0.406], std = [0.229, 0.224, 0.225];
  for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) inp[k * n + i] = (px[i * 4 + k] / 255 - mean[k]) / std[k];
  const out = await sess.run({[sess.inputNames[0]]: new ort.Tensor("float32", inp, [1, 3, S, S])});
  const m = out[sess.outputNames[0]].data;
  let lo = Infinity, hi = -Infinity; for (let i = 0; i < n; i++) { if (m[i] < lo) lo = m[i]; if (m[i] > hi) hi = m[i]; }
  if (!(hi - lo > 0.2)) return false;                                          // the model saw nothing
  let fg = 0, sure = 0; const a = new Uint8ClampedArray(n * 4);
  for (let i = 0; i < n; i++) {
    const v = (m[i] - lo) / (hi - lo); if (v > 0.5) fg++; if (v < 0.15 || v > 0.85) sure++;
    a[i * 4 + 3] = Math.round(Math.max(0, Math.min(1, (v - 0.25) / 0.5)) * 255);   // crisper edges
  }
  if (fg / n < 0.03 || fg / n > 0.97 || sure / n < 0.8) return false;        // no clear product → keep the photo as it is
  const mk = document.createElement("canvas"); mk.width = S; mk.height = S; mk.getContext("2d").putImageData(new ImageData(a, S, S), 0, 0);
  const ctx = c.getContext("2d"); ctx.save(); ctx.globalCompositeOperation = "destination-in";
  ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high"; ctx.drawImage(mk, 0, 0, w, h); ctx.restore();
  return true;
}
function shrink(file, cut = true) {
  return new Promise(res => { const img = new Image();
    img.onload = async () => { const k = Math.min(1, 1600 / Math.max(img.width, img.height));
      const c = document.createElement("canvas"); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      const draw = () => { const x = c.getContext("2d"); x.clearRect(0, 0, c.width, c.height); x.drawImage(img, 0, 0, c.width, c.height); };
      draw();
      let done = false; try { done = cut && cutout(c); } catch (e) { done = false; }   // plain background: exact edges
      if (cut && !done) { draw(); try { done = await aiCutout(c); } catch (e) { done = false; } }
      if (!done) draw();
      c.toBlob(b => { const out = b || file; out.cut = done; res(out); }, done ? "image/webp" : "image/jpeg", done ? .9 : .82); };
    img.onerror = () => res(file); img.src = URL.createObjectURL(file); });
}
["camera", "gallery"].forEach(id => { const el = $(id); const lab = el && el.closest("label");
  (lab || el) && (lab || el).addEventListener("click", () => { loadAI().catch(() => {}); }, {once: true}); });
$("rec").addEventListener("click", async () => {
  if (recorder && recorder.state === "recording") { recorder.stop(); return; }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: true});
    recorder = new MediaRecorder(stream); chunks = [];
    recorder.ondataavailable = e => e.data.size && chunks.push(e.data);
    recorder.onstop = () => { stream.getTracks().forEach(t => t.stop()); audioType = recorder.mimeType || "audio/webm";
      audio = new Blob(chunks, {type: audioType}); $("playback").src = URL.createObjectURL(audio); $("playback").style.display = "block";
      $("rec").classList.remove("on"); $("rec").textContent = "🎙️ " + T("إعادة التسجيل", "Record again"); ready1(); };
    recorder.start(); $("rec").classList.add("on"); $("rec").textContent = "⏹️ " + T("إيقاف", "Stop");
  } catch (e) { alert(T("لم نتمكن من استخدام الميكروفون", "Microphone not available")); }
});

$("make").addEventListener("click", async () => {
  $("make").disabled = true; $("make").innerHTML = '<span class="spin">⏳</span> ' + T("الذكاء الاصطناعي يكتب…", "AI is writing…");
  const fd = new FormData(); fd.append("seller_key", key); fd.append("text", $("text").value.trim());
  photos.forEach((b, i) => fd.append("photos", b, `photo${i + 1}.${(b.type || "").includes("webp") ? "webp" : (b.type || "").includes("png") ? "png" : "jpg"}`));
  if (audio) fd.append("audio", audio, "voice." + (audioType.includes("mp4") ? "m4a" : "webm"));
  try {
    const r = await fetch("/api/listing", {method: "POST", body: fd});
    if (!r.ok) throw Object.assign(new Error((await r.json().catch(() => ({}))).detail || ""), {code: r.status});
    const d = await r.json(); draftId = d.id;
    for (const f of FIELDS) $(f).value = d[f] ?? "";
    $("step1").classList.add("hidden"); $("step2").classList.remove("hidden"); ready2(); priceHint(); scrollTo(0, 0);
  } catch (e) { failed(e); }
  $("make").disabled = false; $("make").textContent = "✨ " + T("اكتب إعلاني بالذكاء الاصطناعي", "Create my listing with AI");
});
// A clear reason instead of "didn't work". If the sign-in was lost, show the sign-in box;
// the photos and the text stay on the page, so nothing has to be done again.
function failed(e) {
  const c = e && e.code, m = String((e && e.message) || "");
  if (c === 401) {
    signedOut(); $("aerr").innerHTML = both("انتهت جلستك، ادخل مرة ثانية (أو سوّ حساب جديد). صورك وكلامك محفوظين، بعدها اضغط الزر مرة ثانية.",
      "Your session ended — please sign in again (or create a new account). Your photos and text are kept; then press the button again.");
    $("auth").scrollIntoView({behavior: "smooth", block: "center"}); return;
  }
  alert(c === 429 ? T("محاولات كثيرة، انتظر دقايق وحاول مرة ثانية.", "Too many tries — wait a few minutes and try again.")
      : c === 413 ? T("الصور كبيرة، جرّب صور أقل.", "The photos are too big — try fewer photos.")
      : /image/i.test(m) ? T("أحد الملفات مب صورة، شيله وحاول مرة ثانية.", "One of the files isn't a photo — remove it and try again.")
      : c ? T("لم ينجح، حاول مرة أخرى.", "Didn't work, please try again.")
      : T("ما في اتصال بالإنترنت، تأكد وحاول مرة ثانية.", "No internet connection — check it and try again."));
}
// Real prices of similar products in the souq (facts, not advice).
async function priceHint() {
  const box = $("priceHint"); box.textContent = "";
  try {
    const h = await (await fetch(`/api/price-hint?category=${encodeURIComponent($("category").value)}&exclude=${draftId || 0}`)).json();
    if (h.count >= 2) box.textContent = T(`💡 أسعار منتجات مشابهة في السوق: من ${h.min} إلى ${h.max} درهم، والمتوسط ${h.median}.`,
      `💡 Similar products in the souq: AED ${h.min} to ${h.max}, median ${h.median}.`);
    else box.textContent = T("💡 ما في منتجات مشابهة كفاية في السوق عشان نقارن السعر.", "💡 Not enough similar products in the souq to compare prices yet.");
  } catch (e) {}
}
$("category").addEventListener("change", priceHint);
document.querySelectorAll("[data-style]").forEach(b => b.addEventListener("click", async () => {
  const all = document.querySelectorAll("[data-style]"); all.forEach(x => x.disabled = true);
  const old = b.innerHTML; b.textContent = "⏳";
  try {
    const body = {seller_key: key, style: b.dataset.style};
    for (const f of ["name_ar", "name_en", "description_ar", "description_en", "unit"]) body[f] = $(f).value;
    const r = await fetch(`/api/listing/${draftId}/rewrite`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    if (!r.ok) throw 0;
    const d = await r.json(); $("description_ar").value = d.description_ar; $("description_en").value = d.description_en;
  } catch (e) { alert(T("ما قدرنا نعيد الكتابة، حاول مرة ثانية", "Couldn't rewrite, please try again")); }
  b.innerHTML = old; all.forEach(x => x.disabled = false);
}));
$("delivery").checked = store("souq_delivery", false) === true;

$("back").addEventListener("click", () => { $("step2").classList.add("hidden"); $("step1").classList.remove("hidden"); });

$("publish").addEventListener("click", async () => {
  $("publish").disabled = true;
  const body = {seller_key: key, whatsapp: $("whatsapp").value, consent: $("consent").checked, shop: $("shop").value,
                pickup: $("pickup").checked, delivery: $("delivery").checked};
  for (const f of FIELDS) body[f] = $(f).value;
  body.price_aed = body.price_aed === "" ? null : Number(body.price_aed);
  try {
    const r = await fetch(`/api/listing/${draftId}/publish`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    if (!r.ok) throw Object.assign(new Error((await r.json().catch(() => ({}))).detail || ""), {code: r.status});
    const d = await r.json(); save("souq_phone", $("whatsapp").value); save("souq_shop", $("shop").value);
    save("souq_delivery", $("delivery").checked); lastUrl = d.url;
    const waiting = d.status === "pending";
    $("doneLive").classList.toggle("hidden", waiting); $("donePending").classList.toggle("hidden", !waiting);
    $("qr").classList.toggle("hidden", waiting); $("doneLinks").classList.toggle("hidden", waiting); $("share").classList.toggle("hidden", waiting);
    $("qr").src = d.qr; $("pageLink").href = d.url; $("pageLink").textContent = "🔗 " + d.url; $("posterLink").href = d.poster;
    $("step2").classList.add("hidden"); $("step3").classList.remove("hidden"); scrollTo(0, 0); loadMine();
  } catch (e) { if (e.code === 401 || e.code === 429 || !e.code) failed(e); else alert(T("لم يتم النشر", "Not published") + "\\n" + (e.message || "")); $("publish").disabled = false; }
});
$("share").addEventListener("click", () => {
  if (navigator.share) navigator.share({title: T("سوق الظفرة", "Dhafra Souq"), url: lastUrl}).catch(() => {});
  else { navigator.clipboard?.writeText(lastUrl); alert(T("تم نسخ الرابط", "Link copied")); }
});
$("another").addEventListener("click", () => location.reload());

async function loadMine() {
  try {
    const items = await fetch("/api/my", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({seller_key: key})}).then(r => r.json());
    if (!items.length) { $("mineCard").classList.add("hidden"); return; }
    $("mine").replaceChildren(...items.map(p => {
      const row = document.createElement("div"); row.className = "item";
      const info = document.createElement("div");
      const a = document.createElement("a"); if (p.status === "live") a.href = `/p/${p.id}`; a.textContent = T(p.name_ar || p.name_en, p.name_en || p.name_ar);
      const st = document.createElement("div"); st.className = "stats";
      st.textContent = p.status === "pending" ? T("⏳ ينتظر موافقة الإدارة", "⏳ Waiting for approval")
        : p.status === "review" ? T("🚩 مخفي للمراجعة بسبب بلاغات", "🚩 Hidden for review after reports")
        : `👀 ${p.views} · 📷 ${p.scans} · 🛒 ${p.order_clicks}`;
      info.append(a, st);
      const hide = document.createElement("button"); hide.className = "ghost"; hide.textContent = T("إخفاء", "Hide");
      hide.onclick = async () => { if (!confirm(T("إخفاء هذا المنتج؟", "Hide this product?"))) return;
        await fetch(`/api/listing/${p.id}/hide`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({seller_key: key})}); loadMine(); };
      row.append(info, hide); return row;
    }));
    $("mineCard").classList.remove("hidden");
  } catch (e) {}
}

// ---- Account: sign in / sign up ----
// Fixed texts in both languages, so they follow the language button without a reload.
const both = (ar, en) => `<span class="t-ar">${ar}</span><span class="t-en">${en}</span>`;
let tab = "login";
function setTab(t) {
  tab = t;
  document.querySelectorAll("[data-tab]").forEach(b => b.classList.toggle("on", b.dataset.tab === t));
  $("shopWrap").classList.toggle("hidden", t !== "signup"); $("pwRule").classList.toggle("hidden", t !== "signup");
  $("nameWrap").classList.toggle("hidden", t !== "signup"); $("aname").required = t === "signup";
  $("apass").autocomplete = t === "signup" ? "new-password" : "current-password";
  $("authGo").innerHTML = t === "signup" ? both("سوّ حسابي", "Create my account") : both("دخول", "Sign in");
  $("aerr").textContent = "";
}
document.querySelectorAll("[data-tab]").forEach(b => b.addEventListener("click", () => setTab(b.dataset.tab)));
$("peek").addEventListener("click", () => { $("apass").type = $("apass").type === "password" ? "text" : "password"; });
function signedIn(u) {
  document.body.classList.remove("out");
  $("auth").classList.add("hidden"); $("whoCard").classList.remove("hidden");
  $("whoPhone").textContent = u.phone; $("whoShop").textContent = [u.name, u.shop].filter(Boolean).map(x => "· " + x).join(" ");
  $("waitNote").classList.toggle("hidden", !(u.approval && u.status === "pending"));
  $("whatsapp").value = u.phone; $("whatsapp").readOnly = true; $("waNote").classList.remove("hidden");
  if (u.shop && !$("shop").value) $("shop").value = u.shop;
  fetch("/api/auth/link", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({seller_key: key})})
    .catch(() => {}).finally(loadMine);
  ready2();
}
function signedOut() {
  document.body.classList.add("out");
  $("auth").classList.remove("hidden"); $("whoCard").classList.add("hidden"); $("waitNote").classList.add("hidden");
  $("whatsapp").readOnly = false; $("waNote").classList.add("hidden");
  if (!$("aphone").value) $("aphone").value = store("souq_phone", "");
}
// ---- Forgot password: a 6-digit code, then a new password ----
$("forgotOpen").addEventListener("click", () => {
  $("forgotBox").classList.toggle("hidden"); if (!$("fphone").value) $("fphone").value = $("aphone").value;
  $("forgotBox").scrollIntoView({behavior: "smooth", block: "center"});
});
const postJ = (u, b) => fetch(u, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(b)});
$("fsend").addEventListener("click", async () => {
  $("ferr").textContent = ""; $("fsent").textContent = ""; $("fsend").disabled = true;
  try {
    const r = await postJ("/api/auth/forgot", {phone: $("fphone").value});
    const d = await r.json().catch(() => ({}));
    if (r.status === 404) $("ferr").innerHTML = both("هذا الرقم ما عنده حساب. سوّ حساب جديد من «حساب جديد».", "This number has no account — create one under “New account”.");
    else if (r.status === 429) $("ferr").innerHTML = both("محاولات كثيرة، انتظر ١٥ دقيقة.", "Too many tries, wait 15 minutes.");
    else if (!r.ok) $("ferr").innerHTML = both("اكتب رقم واتساب صحيح.", "Enter a valid WhatsApp number.");
    else $("fsent").innerHTML = d.sent ? both("✅ أرسلنا الرمز على الواتساب.", "✅ We sent the code on WhatsApp.")
                                       : both("✅ جاهز. اطلب الرمز من إدارة السوق على الواتساب، واكتبه تحت.", "✅ Ready. Ask the souq team for the code on WhatsApp, then type it below.");
  } catch (x) { $("ferr").innerHTML = both("ما في اتصال، حاول مرة ثانية.", "No connection, try again."); }
  $("fsend").disabled = false;
});
$("forgotBox").addEventListener("submit", async e => {
  e.preventDefault(); $("ferr").textContent = ""; $("fgo").disabled = true;
  try {
    const r = await postJ("/api/auth/reset", {phone: $("fphone").value, code: $("fcode").value, new: $("fnew").value});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) {
      const m = String(d.detail || "");
      $("ferr").innerHTML = m.includes("8") ? both("كلمة السر لازم ٨ حروف على الأقل.", "Password must be at least 8 characters.")
        : m.includes("expired") ? both("الرمز انتهى، اطلب رمز جديد.", "The code expired — ask for a new one.")
        : m.includes("Too many") || r.status === 429 ? both("محاولات كثيرة، اطلب رمز جديد.", "Too many tries — ask for a new code.")
        : m.includes("number") ? both("اكتب رقم واتساب صحيح.", "Enter a valid WhatsApp number.")
        : both("الرمز غلط، تأكد منه.", "Wrong code — check it.");
    } else {
      save("souq_phone", $("fphone").value); $("forgotBox").classList.add("hidden"); $("fcode").value = ""; $("fnew").value = "";
      signedIn(d); $("aerr").textContent = "";
    }
  } catch (x) { $("ferr").innerHTML = both("ما في اتصال، حاول مرة ثانية.", "No connection, try again."); }
  $("fgo").disabled = false;
});
// ---- Change password while signed in ----
$("pwOpen").addEventListener("click", () => $("pwBox").classList.toggle("hidden"));
$("pwBox").addEventListener("submit", async e => {
  e.preventDefault(); $("perr").textContent = ""; $("pgo").disabled = true;
  try {
    const r = await postJ("/api/auth/password", {old: $("pold").value, new: $("pnew").value});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) $("perr").innerHTML = String(d.detail || "").includes("8") ? both("كلمة السر الجديدة لازم ٨ حروف على الأقل.", "The new password must be at least 8 characters.")
      : r.status === 401 ? both("كلمة السر الحالية غلط.", "The current password is wrong.") : both("ما نجح، حاول مرة ثانية.", "Didn't work, try again.");
    else { $("pold").value = ""; $("pnew").value = ""; $("pwBox").classList.add("hidden");
           $("perr").textContent = ""; alert(T("✅ تغيّرت كلمة السر.", "✅ Password changed.")); }
  } catch (x) { $("perr").innerHTML = both("ما في اتصال، حاول مرة ثانية.", "No connection, try again."); }
  $("pgo").disabled = false;
});
$("authForm").addEventListener("submit", async e => {
  e.preventDefault(); $("aerr").textContent = ""; $("authGo").disabled = true;
  const body = {phone: $("aphone").value, password: $("apass").value, shop: $("ashop").value, name: $("aname").value};
  try {
    const r = await fetch(tab === "signup" ? "/api/auth/signup" : "/api/auth/login",
      {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) {
      const m = {401: both("كلمة السر غلط. إذا نسيتها اضغط «نسيت كلمة السر؟».", "Wrong password. If you forgot it, tap “Forgot your password?”."),
                 404: both("هذا الرقم ما عنده حساب. اضغط «حساب جديد» وسوّ حساب.", "This number has no account — tap “New account” to create one."),
                 409: both("هذا الرقم عنده حساب، ادخل من «دخول».", "This number already has an account — use Sign in."),
                 429: both("محاولات كثيرة، انتظر ١٥ دقيقة.", "Too many tries, wait 15 minutes."),
                 403: both("هذا الرقم ما يقدر يبيع في السوق.", "This number can't sell on the souq.")}[r.status];
      $("aerr").innerHTML = m || (String(d.detail || "").includes("name") ? both("اكتب اسمك.", "Enter your name.")
                                  : String(d.detail || "").includes("8") ? both("كلمة السر لازم ٨ حروف على الأقل.", "Password must be at least 8 characters.")
                                  : String(d.detail || "").includes("number") ? both("اكتب رقم واتساب صحيح.", "Enter a valid WhatsApp number.") : both("ما نجح، حاول مرة ثانية.", "Didn't work, try again."));
      return;
    }
    save("souq_phone", $("aphone").value); $("apass").value = ""; signedIn(d);
  } catch (x) { $("aerr").innerHTML = both("ما في اتصال، حاول مرة ثانية.", "No connection, try again."); }
  finally { $("authGo").disabled = false; }
});
$("logout").addEventListener("click", async () => {
  await fetch("/api/auth/logout", {method: "POST"}).catch(() => {}); location.reload();
});
setTab("login");
fetch("/api/auth/me").then(r => r.ok ? r.json() : null).then(u => u ? signedIn(u) : signedOut()).catch(signedOut);
</script>
</body>
</html>
"""

from . import dates as _dates  # noqa: E402
SELL_HTML = fill(SELL_HTML).replace(
    "<!--DATE_KINDS-->", "".join(f'<option value="{v[1]}">' for v in _dates.VARIETIES))
