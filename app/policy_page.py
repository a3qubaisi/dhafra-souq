"""Terms of use and privacy policy of Dhafra Souq, one language at a time."""
from .i18n import fill

UPDATED = ("١٢ ديسمبر ٢٠٢٦", "12 December 2026")

SECTIONS = [
    ("📜", "عن السوق", "About the souq", [
        ("سوق الظفرة منصة تعرض منتجات مزارع وأسر الظفرة، وتوصل الزبون بالبائع مباشرة على الواتساب.",
         "Dhafra Souq shows products from Al Dhafra's farms and families and connects buyers straight to sellers on WhatsApp."),
        ("السوق ما يبيع ولا يشتري، وما يستلم فلوس، وما ياخذ عمولة. الاتفاق والدفع والتسليم كلها بين الزبون والبائع.",
         "The souq does not buy or sell, take payments or charge commission. Price, payment and delivery are agreed between buyer and seller."),
        ("زر الدفع الإلكتروني (Apple Pay والبطاقات) حالياً تجريبي، وما ينخصم فيه أي مبلغ حقيقي.",
         "The online pay button (Apple Pay and cards) is a test for now; no real money is charged."),
    ]),
    ("🏪", "شروط البائع", "Rules for sellers", [
        ("تبيع منتجاتك أنت، وتكتب الوصف والسعر والصور بصدق.",
         "Sell only your own products, with honest descriptions, prices and photos."),
        ("رقم الواتساب لازم يكون رقمك، وتوافق إنه يظهر للزبائن عشان يطلبون منك.",
         "The WhatsApp number must be yours, and you agree it is shown to buyers so they can order."),
        ("ممنوع: أي شي مخالف لقوانين الدولة، الأسلحة، المخدرات والأدوية، الكحول والتبغ، المقلد، الحيوانات البرية أو المحمية، وأي محتوى غير لائق.",
         "Not allowed: anything against UAE law, weapons, drugs or medicines, alcohol and tobacco, counterfeits, wild or protected animals, and offensive content."),
        ("الأكل والحليب والمنتجات الغذائية مسؤولية البائع: النظافة والتخزين والتراخيص المطلوبة.",
         "Sellers are responsible for food safety: hygiene, storage and any licences required."),
        ("أول منتج لكل بائع جديد تراجعه إدارة السوق قبل ما ينزل. وللإدارة حق إخفاء أي منتج أو حظر أي رقم يخالف الشروط.",
         "A new seller's first product is checked by the souq team before it appears. The souq may hide any product or block any number that breaks these rules."),
        ("تقدر تخفي منتجك بأي وقت من صفحة \"منتجاتي\".", "You can hide your product at any time from \"My products\"."),
    ]),
    ("🛍️", "نصايح للزبون", "Advice for buyers", [
        ("ادفع عند الاستلام، ولا تحوّل فلوس قبل ما تستلم المنتج.",
         "Pay when you receive the product. Never transfer money before you get it."),
        ("شيك على المنتج عند الاستلام، واسأل البائع عن أي تفاصيل قبل الطلب.",
         "Check the product when you receive it, and ask the seller anything before ordering."),
        ("إذا شفت منتج مشبوه أو فيه احتيال، اضغط \"🚩 بلّغ عن هذا المنتج\" في صفحته. لو بلّغ عنه ثلاثة أشخاص يختفي لين تراجعه الإدارة.",
         "If something looks wrong, tap \"🚩 Report this product\" on its page. After three different people report it, it is hidden until the souq team reviews it."),
    ]),
    ("🔒", "الخصوصية", "Privacy", [
        ("من البائع نحفظ: رقم الواتساب، اسم المحل، ومعلومات المنتج وصوره، وعدد المشاهدات والطلبات.",
         "From sellers we keep: the WhatsApp number, shop name, product details and photos, and counts of views and orders."),
        ("الصور تنحفظ من جديد ونشيل منها المعلومات المخفية مثل الموقع الجغرافي (GPS) اللي يحطه التلفون.",
         "Photos are re-saved without hidden data such as the GPS location that phones add."),
        ("الرسالة الصوتية تتحول لنص عشان يكتب المساعد الذكي الإعلان، وما نحفظ التسجيل نفسه.",
         "Voice notes are turned into text so the AI can write the listing. We do not keep the recording."),
        ("الصور والنص والأسئلة تنرسل لخدمة ذكاء اصطناعي (OpenAI) عشان تكتب الإعلانات وتجاوب الزبائن.",
         "Photos, text and questions are sent to an AI service (OpenAI) to write listings and answer buyers."),
        ("الزبون ما يسوي حساب، وما نحفظ اسمه ولا رقمه. البلاغات تنحفظ بدون اسم، مع بصمة مشفرة تمنع تكرار البلاغ من نفس الشخص.",
         "Buyers have no account and we do not keep their name or number. Reports are stored without names, with a hashed fingerprint that stops repeat reports from the same person."),
        ("اللغة ومفتاح البائع ينحفظون في متصفحك على جهازك. ما نستخدم إعلانات ولا نبيع أي بيانات لأي جهة.",
         "Your language and seller key are kept in your browser on your device. We show no ads and never sell any data."),
        ("تبي نمسح بياناتك؟ أخفِ منتجاتك من \"منتجاتي\"، وكلّم إدارة السوق ونمسح رقمك ومنتجاتك.",
         "Want your data deleted? Hide your products from \"My products\" and contact the souq team to remove your number and products."),
    ]),
]


def body() -> str:
    parts = []
    for icon, ar, en, items in SECTIONS:
        lis = "".join(f"<li>{{{{{a}|{e}}}}}</li>" for a, e in items)
        parts.append(f'<section class="pol"><h2>{icon} {{{{{ar}|{en}}}}}</h2><ul>{lis}</ul></section>')
    return fill(
        '<div class="pol-head"><h1>📜 {{الشروط والخصوصية|Terms &amp; privacy}}</h1>'
        f'<p class="muted">{{{{آخر تحديث: {UPDATED[0]}|Last updated: {UPDATED[1]}}}}}</p></div>'
        + "".join(parts)
        + '<p class="muted pol-foot">{{باستخدامك لسوق الظفرة توافق على هذه الشروط.|By using Dhafra Souq you agree to these terms.}}</p>')


STYLE = """<style>
  .pol-head { text-align:center; padding:96px 0 8px; }
  .pol-head h1 { color:var(--date); margin:0 0 6px; font-size:30px; }
  .pol { background:#fff; border-radius:20px; padding:18px 22px; margin:14px 0; box-shadow:0 4px 14px rgba(60,30,10,.06); }
  .pol h2 { margin:0 0 8px; font-size:19px; color:var(--date); }
  .pol ul { margin:0; padding-inline-start:20px; line-height:1.8; }
  .pol li { margin:4px 0; }
  .pol-foot { text-align:center; margin:18px 0 30px; }
</style>"""
