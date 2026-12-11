"""One language at a time: Arabic (default) or English, switched by a button and remembered.

Pages are rendered with both languages inside <span class="t-ar"> / <span class="t-en">;
CSS shows only the chosen one, so switching never needs a different server page.
"""
import re
from html import escape

HEAD = """<style>
  html[lang=ar] .t-en, html[lang=en] .t-ar { display:none !important; }
  .lang { font:inherit; font-size:14px; font-weight:600; cursor:pointer; border-radius:22px; padding:8px 14px;
          border:1px solid currentColor; background:transparent; color:inherit; white-space:nowrap; }
</style>
<script>
(function () {
  var q = null, l = null;
  try { q = new URLSearchParams(location.search).get('lang'); } catch (e) {}
  try { l = localStorage.getItem('lang'); } catch (e) {}
  l = (q || l) === 'en' ? 'en' : 'ar';
  try { localStorage.setItem('lang', l); } catch (e) {}
  var h = document.documentElement; h.lang = l; h.dir = l === 'ar' ? 'rtl' : 'ltr';
  window.T = function (ar, en) { return document.documentElement.lang === 'en' ? en : ar; };
  window.setLang = function (x) {
    try { localStorage.setItem('lang', x); } catch (e) {}
    var u = new URL(location.href); u.searchParams.delete('lang'); location.replace(u.toString());
  };
  function apply() {
    document.querySelectorAll('[data-ph-ar]').forEach(function (e) {
      e.placeholder = T(e.getAttribute('data-ph-ar'), e.getAttribute('data-ph-en'));
    });
    document.querySelectorAll('[data-alt-ar]').forEach(function (e) {
      e.alt = T(e.getAttribute('data-alt-ar'), e.getAttribute('data-alt-en'));
    });
    var t = document.querySelector('meta[name=title-en]');
    if (t && l === 'en') { document.title = t.content; }
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', apply); } else { apply(); }
})();
</script>"""

TOGGLE = ('<button type="button" class="lang" aria-label="Language" '
          "onclick=\"setLang(document.documentElement.lang==='ar'?'en':'ar')\">"
          '<span class="t-ar">English</span><span class="t-en">عربي</span></button>')


def L(ar: str, en: str) -> str:
    """Both languages; only the chosen one is shown. Pass already-escaped HTML."""
    return f'<span class="t-ar">{ar}</span><span class="t-en">{en}</span>'


def Le(ar, en) -> str:
    """Like L() but escapes user text; falls back to the other language when one is empty."""
    ar, en = (ar or "").strip(), (en or "").strip()
    return L(escape(ar or en), escape(en or ar))


_PAIR = re.compile(r"\{\{(.*?)\|(.*?)\}\}", re.S)


def fill(html: str) -> str:
    """Turn {{arabic|english}} markers in a template into language spans."""
    return _PAIR.sub(lambda m: L(m.group(1), m.group(2)), html)


def title_en(text: str) -> str:
    return f'<meta name="title-en" content="{escape(text)}">'
