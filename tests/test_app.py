import importlib
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient

SELLER = "whatsapp:+971501112233"
OTHER = "whatsapp:+971509998877"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://souq.example.com")
    monkeypatch.setenv("ALLOW_DEVICE_KEYS", "1")
    for var in ("OPENAI_API_KEY", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    from app import main
    importlib.reload(main)
    return TestClient(main.app)


def send(client, **form):
    form.setdefault("From", SELLER)
    resp = client.post("/whatsapp", data=form)
    assert resp.status_code == 200
    return resp.text


def publish(client, body="تمر خلاص من ليوا 1 كيلو بسعر 45 درهم", **extra):
    send(client, Body=body, **extra)
    return send(client, Body="نعم")


def test_listing_draft_publish_and_page(client):
    reply = send(client, Body="Khalas dates from our Liwa farm, 45 AED per kilo")
    assert "Draft #1" in reply and "AED 45" in reply and "YES" in reply
    assert client.get("/p/1").status_code == 404  # draft is not public
    reply = send(client, Body="YES")
    assert "https://souq.example.com/p/1" in reply and "/poster" in reply
    page = client.get("/p/1")
    assert page.status_code == 200 and "Khalas dates" in page.text and "AED 45" in page.text
    assert client.get("/api/stats").json()["views"] == 1


def test_arabic_listing_and_arabic_digits(client):
    reply = send(client, Body="عسل سدر من مزرعتنا بسعر ١٢٠ درهم")
    assert "120" in reply
    send(client, Body="نعم")
    p = client.get("/api/products").json()[0]
    assert p["category"] == "honey" and p["price_aed"] == 120
    assert "producer" not in p and "source_text" not in p


def test_correction_updates_draft_price(client):
    reply = send(client, Body="Sadu cushion covers handmade by my mother")
    assert "No price yet" in reply
    reply = send(client, Body="80 AED each")
    assert "Draft #1" in reply and "AED 80" in reply


def test_photo_after_description_attaches(client, monkeypatch):
    from app import main
    monkeypatch.setattr(main.whatsapp, "fetch_media", lambda url: b"\x89PNGfake")
    send(client, Body="luqaimat box 25 AED")
    send(client, NumMedia="1", MediaUrl0="https://x/img", MediaContentType0="image/png")
    send(client, Body="YES")
    p = client.get("/api/products").json()[0]
    assert p["photo"] == "1.png"
    assert client.get("/media/1.png").content == b"\x89PNGfake"


def test_voice_note_listing(client, monkeypatch):
    from app import main
    monkeypatch.setattr(main.whatsapp, "fetch_media", lambda url: b"OggS")
    monkeypatch.setattr(main.ai, "transcribe", lambda a, c: "دخون وعود فاخر بسعر 150 درهم")
    reply = send(client, NumMedia="1", MediaUrl0="https://x/a", MediaContentType0="audio/ogg")
    assert "150" in reply
    send(client, Body="YES")
    assert client.get("/api/products").json()[0]["category"] == "perfume"


def test_qr_scan_and_order_redirect(client):
    publish(client)
    qr = client.get("/p/1/qr.png")
    assert qr.status_code == 200 and qr.content[:4] == b"\x89PNG"
    client.get("/p/1?src=qr")
    order = client.get("/p/1/order", follow_redirects=False)
    assert order.status_code == 303
    location = unquote(order.headers["location"])
    assert location.startswith("https://api.whatsapp.com/send?phone=971501112233&text=")
    assert "https://souq.example.com/p/1" in location
    stats = client.get("/api/stats").json()
    assert stats["scans"] == 1 and stats["order_clicks"] == 1 and stats["views"] == 0
    assert "Print" in client.get("/p/1/poster").text


def test_my_products_and_remove_only_own(client):
    publish(client)
    assert "#1" in send(client, Body="MY") and "🛒 0" in send(client, Body="MY")
    assert "isn't yours" in send(client, From=OTHER, Body="REMOVE 1")
    assert "hidden" in send(client, Body="REMOVE 1")
    assert client.get("/p/1").status_code == 404
    assert "no live products" in send(client, Body="MY")


def test_cancel_and_yes_without_draft(client):
    send(client, Body="camel ride tour 200 AED")
    assert "deleted" in send(client, Body="CANCEL")
    assert "No draft" in send(client, Body="YES")


def test_new_photo_starts_new_draft(client, monkeypatch):
    from app import main
    monkeypatch.setattr(main.whatsapp, "fetch_media", lambda url: b"\xff\xd8img")
    send(client, Body="dates 40 AED")
    reply = send(client, Body="honey 90 AED", NumMedia="1", MediaUrl0="https://x/i",
                 MediaContentType0="image/jpeg")
    assert "Draft #2" in reply
    send(client, Body="YES")
    products = client.get("/api/products").json()
    assert [p["id"] for p in products] == [2]


def test_catalog_filter_and_escaping(client):
    publish(client, body="<script>alert(1)</script> honey 50 AED")
    home = client.get("/")
    assert "<script>alert(1)</script>" not in home.text
    prod = client.get("/p/1").text
    assert "<script>alert(1)</script>" not in prod and "&lt;script&gt;" in prod
    assert 'class="hero"' in home.text and home.text.count('class="tile ') == 1
    assert client.get("/?category=dates").text.count('class="tile ') == 0
    assert client.get("/?category=honey").text.count('class="tile ') == 1
    assert client.get("/?category=bogus").status_code == 200


def test_help_and_empty(client):
    assert "نعم" in send(client, Body="مرحبا")
    assert "SELL" not in send(client, Body="")  # help text, no crash
    assert {k: v for k, v in client.get("/health").json().items() if k != "backup"} == {"ok": True, "ai": False}


def test_ai_never_invents_price():
    from app import ai
    out = ai._clean({"name_en": "Dates", "price_aed": 999, "category": "dates"}, "fresh dates")
    assert out["price_aed"] is None
    out = ai._clean({"price_aed": 45, "category": "x"}, "dates 45 AED")
    assert out["price_aed"] == 45 and out["category"] == "dates"


def tg_update(chat_id=555, user=None, **msg):
    msg.setdefault("chat", {"id": chat_id})
    msg.setdefault("from", user or {"id": chat_id, "first_name": "Seller"})
    return {"update_id": 1, "message": msg}


@pytest.fixture()
def tg(client, monkeypatch):
    from app import main, telegram
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    sent = []
    monkeypatch.setattr(main.telegram, "send_message",
                        lambda chat, text, ask_location=False: sent.append((str(chat), text)) or True)
    monkeypatch.setattr(main.telegram, "download", lambda fid: b"\xff\xd8tg")
    monkeypatch.setattr(main.telegram, "bot_username", lambda: "DhafraSouqBot")
    headers = {"X-Telegram-Bot-Api-Secret-Token": telegram.secret()}

    def post(**kw):
        r = client.post("/telegram", json=tg_update(**kw), headers=headers)
        assert r.status_code == 200
        return sent[-1][1]
    return post, sent


def test_telegram_needs_secret(client, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    assert client.post("/telegram", json=tg_update(text="hi")).status_code == 403


def test_telegram_seller_and_visitor_order(client, tg):
    post, sent = tg
    assert "نعم" in post(text="/start")
    reply = post(caption="عسل سدر من ليوا بسعر 120 درهم", photo=[{"file_id": "a"}])
    assert "Draft #1" in reply and "Telegram" in reply and "واتسابك" not in reply
    assert "Published" in post(text="نعم")
    assert client.get("/api/products").json()[0]["photo"] == "1.jpg"

    order = client.get("/p/1/order", follow_redirects=False)
    assert order.headers["location"] == "https://t.me/DhafraSouqBot?start=order_1"

    visitor = {"id": 999, "first_name": "Mariam", "username": "mariam_ad"}
    reply = post(chat_id=999, user=visitor, text="/start order_1")
    assert "sent to the seller" in reply
    seller_msg = [t for chat, t in sent if chat == "555" and "New order request" in t]
    assert seller_msg and "@mariam_ad" in seller_msg[0]
    assert client.get("/api/stats").json()["order_clicks"] == 1


def test_telegram_order_for_missing_product(client, tg):
    post, _ = tg
    assert "no longer available" in post(chat_id=999, text="/start order_42")


def test_whatsapp_seller_still_gets_wa_link(client):
    send(client, Body="dates 40 AED")
    send(client, Body="YES")
    loc = client.get("/p/1/order", follow_redirects=False).headers["location"]
    assert loc.startswith("https://api.whatsapp.com/send?phone=971501112233")


KEY = "seller-key-123456"


def make_listing(client, **form):
    form.setdefault("seller_key", KEY)
    return client.post("/api/listing", data=form,
                       files={"photo": ("p.jpg", b"\xff\xd8souq", "image/jpeg")})


def publish_body(**extra):
    body = {"seller_key": KEY, "name_ar": "تمر خلاص", "name_en": "Khalas dates",
            "price_aed": 45, "unit": "1 kg", "category": "dates",
            "description_ar": "من ليوا", "description_en": "From Liwa",
            "whatsapp": "050 111 2233", "consent": True}
    body.update(extra)
    return body


def test_seller_app_full_flow(client):
    r = make_listing(client, text="تمر خلاص من ليوا الكيلو بـ 45 درهم")
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "draft" and d["price_aed"] == 45 and d["photo"] == "1.jpg"
    assert "producer" not in d and "contact" not in d
    assert client.get("/p/1").status_code == 404

    pub = client.post("/api/listing/1/publish", json=publish_body())
    assert pub.status_code == 200
    out = pub.json()
    assert out["url"] == "https://souq.example.com/p/1" and out["qr"] == "/p/1/qr.png"
    page = client.get("/p/1")
    assert page.status_code == 200 and "Khalas dates" in page.text and "AED 45 / 1 kg" in page.text
    loc = client.get("/p/1/order", follow_redirects=False).headers["location"]
    assert loc.startswith("https://api.whatsapp.com/send?phone=971501112233&text=")

    mine = client.post("/api/my", json={"seller_key": KEY}).json()
    assert [p["id"] for p in mine] == [1] and mine[0]["order_clicks"] == 1
    assert client.post("/api/my", json={"seller_key": "someone-else-key"}).json() == []

    assert client.post("/api/listing/1/hide", json={"seller_key": "someone-else-key"}).status_code == 404
    assert client.post("/api/listing/1/hide", json={"seller_key": KEY}).status_code == 200
    assert client.get("/p/1").status_code == 404


def test_seller_app_voice_listing(client, monkeypatch):
    from app import main
    monkeypatch.setattr(main.ai, "transcribe", lambda a, c: "عسل سدر بسعر 120 درهم")
    r = client.post("/api/listing", data={"seller_key": KEY},
                    files={"audio": ("v.m4a", b"aud", "audio/mp4")})
    assert r.status_code == 200 and r.json()["category"] == "honey" and r.json()["price_aed"] == 120


def test_publish_validation(client):
    make_listing(client, text="dates 40 AED")
    bad = [publish_body(consent=False), publish_body(whatsapp="123"),
           publish_body(name_ar="", name_en=""), publish_body(price_aed=-5),
           publish_body(price_aed="abc")]
    for body in bad:
        assert client.post("/api/listing/1/publish", json=body).status_code == 400
    other = publish_body(seller_key="another-seller-key")
    assert client.post("/api/listing/1/publish", json=other).status_code == 404
    assert client.post("/api/listing/1/publish", json=publish_body(category="bogus")).status_code == 200
    assert client.get("/api/products").json()[0]["category"] == "other"


def test_listing_needs_content_and_key(client):
    assert client.post("/api/listing", data={"seller_key": KEY}).status_code == 400
    assert client.post("/api/listing", data={"seller_key": "x", "text": "dates"}).status_code == 400


def test_phone_normalization():
    from app.main import normalize_phone
    assert normalize_phone("050 111 2233") == "+971501112233"
    assert normalize_phone("+971 50 111 2233") == "+971501112233"
    assert normalize_phone("00971501112233") == "+971501112233"
    assert normalize_phone("501112233") == "+971501112233"
    assert normalize_phone("12") is None


def test_souq_installable(client):
    home = client.get("/")
    assert "manifest.webmanifest" in home.text and "/sell" in home.text
    assert "serviceWorker" in client.get("/sell").text
    m = client.get("/manifest.webmanifest").json()
    assert m["start_url"] == "/" and m["short_name"] == "Dhafra Souq"
    assert client.get("/icon-512.png").content[:4] == b"\x89PNG"


def test_seller_app_several_photos_gallery(client):
    files = [("photos", (f"p{i}.jpg", b"\xff\xd8img" + bytes([i]), "image/jpeg")) for i in range(4)]
    r = client.post("/api/listing", data={"seller_key": KEY, "text": "سدو يدوي بسعر 300 درهم"}, files=files)
    assert r.status_code == 200
    d = r.json()
    assert d["photo"] == "1.jpg" and d["photos"] == ["1.jpg", "1-1.jpg", "1-2.jpg", "1-3.jpg"]
    for name in d["photos"]:
        assert client.get(f"/media/{name}").status_code == 200
    assert client.post("/api/listing/1/publish", json=publish_body()).status_code == 200
    page = client.get("/p/1").text
    assert 'class="gallery"' in page and page.count('src="/media/1') == 8 and page.count('class="thumbs"') == 1 and "Share" in page
    assert client.post("/api/my", json={"seller_key": KEY}).json()[0]["photos"][3] == "1-3.jpg"


def test_seller_app_photo_limits(client):
    too_many = [("photos", (f"p{i}.jpg", b"\xff\xd8x", "image/jpeg")) for i in range(7)]
    assert client.post("/api/listing", data={"seller_key": KEY, "text": "x"}, files=too_many).status_code == 400
    not_image = [("photos", ("a.pdf", b"%PDF", "application/pdf"))]
    assert client.post("/api/listing", data={"seller_key": KEY, "text": "x"}, files=not_image).status_code == 400
    one = client.post("/api/listing", data={"seller_key": KEY, "text": "عسل 50 درهم"},
                      files=[("photos", ("p.jpg", b"\xff\xd8x", "image/jpeg"))]).json()
    assert one["photos"] == [one["photo"]]
    client.post(f"/api/listing/{one['id']}/publish", json=publish_body())
    assert 'class="gallery"' not in client.get(f"/p/{one['id']}").text


def test_market_poster_and_qr(client):
    page = client.get("/poster")
    assert page.status_code == 200 and "/qr/shop.png" in page.text and "/qr/sell.png" in page.text
    for target in ("shop", "sell"):
        r = client.get(f"/qr/{target}.png")
        assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert client.get("/qr/other.png").status_code == 404


def test_store_tile_opens_seller_profile_with_product(client):
    a = make_listing(client, text="تمر خلاص 45 درهم").json()
    client.post(f"/api/listing/{a['id']}/publish", json=publish_body(shop="مزرعة <ليوا>"))
    b = make_listing(client, text="عسل سدر 250 درهم").json()
    client.post(f"/api/listing/{b['id']}/publish", json=publish_body(name_ar="عسل سدر", name_en="Sidr honey"))
    other = client.post("/api/listing", data={"seller_key": "another-seller-77", "text": "سدو 300 درهم"}).json()
    client.post(f"/api/listing/{other['id']}/publish",
                json=publish_body(seller_key="another-seller-77", name_ar="سدو", name_en="Sadu"))
    home = client.get("/").text
    slug = a["seller"]
    assert slug == b["seller"] != other["seller"] and len(slug) == 12
    assert f'href="/s/{slug}?p={a["id"]}"' in home and home.count('class="tile ') == 3
    prof = client.get(f"/s/{slug}?p={a['id']}")
    assert prof.status_code == 200
    t = prof.text
    assert "مزرعة &lt;ليوا&gt;" in t and "<ليوا>" not in t and "2 منتجات" in t and "2 products" in t
    assert f'id="p{a["id"]}"' in t and f'/p/{a["id"]}/order' in t and t.count('class="tile ') == 2
    visible = t.split('id="souq-data"')[0]
    assert "Sadu" not in visible and "0501112233" not in t and "seller:" not in t
    assert client.get(f"/s/{slug}").status_code == 200
    assert client.get("/s/000000000000").status_code == 404
    page = client.get(f"/p/{a['id']}").text
    assert f'href="/s/{slug}"' in page
    client.post(f"/api/listing/{a['id']}/hide", json={"seller_key": KEY})
    client.post(f"/api/listing/{b['id']}/hide", json={"seller_key": KEY})
    assert client.get(f"/s/{slug}").status_code == 404


# --- Rafeej assistant, richer product cards, seller helpers, pickup or home delivery ---------

def _seed(client, key, text, **body):
    d = client.post("/api/listing", data={"seller_key": key, "text": text}).json()
    r = client.post(f"/api/listing/{d['id']}/publish", json=publish_body(seller_key=key, **body))
    assert r.status_code == 200, r.text
    return d["id"]


def _souq(client):
    ids = {}
    ids["dates"] = _seed(client, "seller-aaaa-1111", "تمر 45 درهم", name_ar="رطب خلاص", name_en="Khalas dates",
                         price_aed=45, category="dates", delivery=True, story="مزرعتنا في ليوا من أيام الوالد")
    ids["honey"] = _seed(client, "seller-bbbb-2222", "عسل 250", name_ar="عسل سدر", name_en="Sidr honey",
                         price_aed=250, category="honey", pickup=False, delivery=True)
    ids["oud"] = _seed(client, "seller-cccc-3333", "دهن عود 400", name_ar="دهن عود", name_en="Oud oil",
                       price_aed=400, category="perfume")
    ids["sadu"] = _seed(client, "seller-dddd-4444", "سدو 120", name_ar="سدو يدوي", name_en="Handmade Sadu",
                        price_aed=120, category="crafts")
    return ids


def test_rafeej_gift_box_stays_within_budget(client):
    ids = _souq(client)
    r = client.post("/api/ask", data={"q": "أبا بوكس هدية بـ 300 درهم", "lang": "ar"}).json()
    assert r["source"] == "rules" and r["bundle"] is not None
    box = [p for p in r["products"] if p["id"] in r["bundle"]["ids"]]
    assert r["bundle"]["total"] == sum(p["price_aed"] for p in box) <= 300
    assert len({p["category"] for p in box}) == len(box) >= 2          # different categories
    assert "contact" not in str(r) and "0501112233" not in str(r)       # never leaks numbers
    en = client.post("/api/ask", data={"q": "gift box 30 AED", "lang": "en"}).json()
    assert en["bundle"] is None and "couldn't" in en["answer"].lower()


def test_rafeej_answers_from_catalog_only(client):
    ids = _souq(client)
    honey = client.post("/api/ask", data={"q": "وين ألقى عسل سدر؟"}).json()
    assert [p["id"] for p in honey["products"]][0] == ids["honey"]
    deliv = client.post("/api/ask", data={"q": "شو فيه توصيل للبيت؟"}).json()
    assert {p["id"] for p in deliv["products"]} == {ids["dates"], ids["honey"]}
    cheap = client.post("/api/ask", data={"q": "شي تحت 130 درهم", "lang": "ar"}).json()
    assert all(p["price_aed"] <= 130 for p in cheap["products"])
    assert client.post("/api/ask", data={"q": "  "}).status_code == 400


def test_product_card_story_tip_order_message(client):
    ids = _souq(client)
    page = client.get(f"/p/{ids['dates']}").text
    assert "مزرعتنا في ليوا" not in page and "قصة البائع" not in page and "💡" in page and "📤" in page
    assert 'class="modes"' in page and "توصيل للبيت" in page and 'class="orderbox"' in page
    r = client.get(f"/p/{ids['dates']}/order?qty=3&mode=delivery&lang=ar", follow_redirects=False)
    from urllib.parse import unquote
    msg = unquote(r.headers["location"])
    assert "971501112233" in msg and "رطب خلاص × 3" in msg and "المجموع 135 درهم" in msg and "أبا توصيل للبيت" in msg
    en = unquote(client.get(f"/p/{ids['oud']}/order?qty=2&lang=en", follow_redirects=False).headers["location"])
    assert "Oud oil × 2" in en and "total AED 800" in en and "pick it up from you" in en
    big = unquote(client.get(f"/p/{ids['oud']}/order?qty=500", follow_redirects=False).headers["location"])
    assert "× 99" in big


def test_home_delivery_filter_badges_and_publish_rules(client):
    ids = _souq(client)
    home = client.get("/").text
    assert 'class="fab"' in home and 'class="ask-hero' not in home and 'id="souq-data"' in home and "توصيل للبيت" in home and "مهرجان" not in home
    assert home.count('class="tbadge del"') == 2
    only = client.get("/?avail=delivery").text
    assert only.count('class="tile ') == 2
    honey_page = client.get(f"/p/{ids['honey']}").text
    assert "استلام من البائع" not in honey_page and 'class="modes"' not in honey_page
    d = client.post("/api/listing", data={"seller_key": KEY, "text": "x 10"}).json()
    bad = client.post(f"/api/listing/{d['id']}/publish", json=publish_body(pickup=False, delivery=False))
    assert bad.status_code == 400


def test_price_hint_and_rewrite(client):
    _souq(client)
    _seed(client, "seller-eeee-5555", "تمر 60", name_ar="مجدول", name_en="Medjool", price_aed=60, category="dates")
    hint = client.get("/api/price-hint?category=dates").json()
    assert hint == {"count": 2, "min": 45, "median": 52.5, "max": 60}
    assert client.get("/api/price-hint?category=perfume").json() == {"count": 1}
    assert client.get("/api/price-hint?category=cars").status_code == 400
    d = client.post("/api/listing", data={"seller_key": KEY, "text": "عسل 50"}).json()
    body = {"seller_key": KEY, "style": "short", "description_ar": "عسل طبيعي. من ليوا.", "description_en": "Pure honey. From Liwa."}
    r = client.post(f"/api/listing/{d['id']}/rewrite", json=body).json()
    assert r == {"description_ar": "عسل طبيعي.", "description_en": "Pure honey."}
    assert client.post(f"/api/listing/{d['id']}/rewrite", json={**body, "seller_key": "other-seller-99"}).status_code == 404
    assert client.post(f"/api/listing/{d['id']}/rewrite", json={**body, "style": "poem"}).status_code == 400


def test_no_festival_wording_anywhere(client):
    ids = _souq(client)
    pages = ["/", "/?avail=delivery", "/sell", f"/p/{ids['dates']}", f"/p/{ids['honey']}", "/poster"]
    for u in pages:
        text = client.get(u).text
        assert "مهرجان" not in text and "festival" not in text.lower().replace('"festival"', ""), u


def test_ai_support_sections_follow_categories_and_no_chips(client, monkeypatch):
    from app import ai
    home = client.get("/").text
    assert "المساعد الذكي" in home and "AI Support" in home and "data-q-ar" not in home and 'class="ask-chips' not in home
    assert '"sections"' in home and "webkitSpeechRecognition" not in home and 'id="voiceMode"' not in home and "data-mic" not in home
    # a new section added by the owner is understood by its own name, with no extra keyword list
    monkeypatch.setitem(ai.CATEGORIES, "coffee_new", ("Arabic coffee", "قهوة عربية"))
    assert "عربية" in ai.search_words()["coffee_new"]


def test_date_subsections_and_varieties(client):
    from app import ai, dates
    ids = _souq(client)
    page = client.get("/?category=dates").text
    assert 'class="subchips"' in page and 'class="subchips" hidden' not in page
    for ar, en, _i in dates.TYPES.values():
        assert ar in page and en in page
    assert 'data-sub="rutab"' in page          # "رطب خلاص" sits under rutab
    assert 'class="subchips" hidden' in client.get("/").text
    card = client.get(f"/p/{ids['dates']}").text
    assert 'class="variety"' in card and "صنف رطب خلاص" in card
    assert len(dates.VARIETIES) == 20 and dates.place({"category": "dates", "name_ar": "سح الظفرة", "name_en": ""})[1] == "sah"
    assert dates.place({"category": "honey", "name_ar": "عسل", "name_en": ""}) == (None, None)
    products = client.get("/").text  # assistant data carries the varieties
    assert '"varieties"' in products and "نبتة سيف" in products
    cat = [{"id": 1, "name_ar": "رطب خلاص", "name_en": "", "category": "dates", "price_aed": 45}]
    r = ai.ask_rules("شو هو الخنيزي؟", cat)
    assert "خنيزي" in r["answer"] and "ما في بائع" in r["answer"]
    r = ai.ask_rules("شو هو رطب خنيزي", cat)
    assert "ما في رطب خنيزي" in r["answer"] and r["product_ids"] == [1]
    assert "20 صنف" in ai.ask_rules("أصناف التمور", cat)["answer"]
    assert ai.ask_rules("أبا رطب خلاص", cat)["product_ids"] == [1]
    assert "Khalas Rutab" in ai.ask_rules("khalas rutab please", cat, "en")["answer"]
    assert 'list="date-kinds"' in client.get("/sell").text


def test_moving_reel_under_the_shop(client):
    _souq(client)
    home = client.get("/").text
    assert 'class="reel"' in home and 'class="reel-track"' in home and home.count('class="rcard"') >= 3
    assert "pointerdown" in home and home.index('class="reel"') < home.index('id="shop"')


# --- Trust & safety -----------------------------------------------------------------------

def _draft(client, key=KEY, text="رطب خلاص 45 درهم"):
    return client.post("/api/listing", data={"seller_key": key, "text": text}).json()["id"]


def test_new_seller_waits_for_admin_then_goes_live(client, monkeypatch):
    monkeypatch.setenv("ADMIN_KEY", "s3cret-admin-key")
    pid = _draft(client)
    r = client.post(f"/api/listing/{pid}/publish", json=publish_body()).json()
    assert r["status"] == "pending"
    assert client.get(f"/p/{pid}").status_code == 404           # not public yet
    mine = client.post("/api/my", json={"seller_key": KEY}).json()
    assert mine[0]["status"] == "pending"
    assert client.get("/api/admin/overview").status_code == 401
    assert client.get("/api/admin/overview", headers={"X-Admin-Key": "wrong"}).status_code == 401
    H = {"X-Admin-Key": "s3cret-admin-key"}
    o = client.get("/api/admin/overview", headers=H).json()
    assert o["pending"][0]["contact"] == "+971501112233" and o["waiting_products"][0]["id"] == pid
    assert client.post("/api/admin/seller", json={"contact": "+971501112233", "action": "approve"}, headers=H).json()["changed"] == 1
    assert client.get(f"/p/{pid}").status_code == 200
    pid2 = _draft(client)                                        # approved sellers publish straight away
    assert client.post(f"/api/listing/{pid2}/publish", json=publish_body()).json()["status"] == "live"
    # blocking takes everything down and stops new products
    client.post("/api/admin/seller", json={"contact": "+971501112233", "action": "block"}, headers=H)
    assert client.get(f"/p/{pid}").status_code == 404 and client.get(f"/p/{pid2}").status_code == 404
    pid3 = _draft(client)
    assert client.post(f"/api/listing/{pid3}/publish", json=publish_body()).status_code == 403
    page = client.get("/admin")
    assert page.status_code == 200 and "noindex" in page.text and "textContent" in page.text


def test_whatsapp_seller_waits_for_admin(client, monkeypatch):
    monkeypatch.setenv("ADMIN_KEY", "k")
    reply = publish(client)
    assert "مراجعة" in reply and "/p/1" not in reply
    assert client.get("/p/1").status_code == 404


def test_reports_hide_product_after_three_people(client):
    pid = _draft(client)
    client.post(f"/api/listing/{pid}/publish", json=publish_body())
    page = client.get(f"/p/{pid}").text
    assert "ادفع عند الاستلام" in page and f'data-report="{pid}"' in page
    assert client.post("/api/report", json={"product_id": pid, "reason": "nope"}).status_code == 400
    for n, ip in enumerate(["1.1.1.1", "1.1.1.1", "2.2.2.2"]):
        r = client.post("/api/report", json={"product_id": pid, "reason": "scam"}, headers={"X-Forwarded-For": ip})
        assert r.status_code == 200 and r.json()["hidden"] is False      # same person twice counts once
    r = client.post("/api/report", json={"product_id": pid, "reason": "wrong"}, headers={"X-Forwarded-For": "3.3.3.3"})
    assert r.json()["hidden"] is True and client.get(f"/p/{pid}").status_code == 404


def test_admin_restores_or_removes_reported_product(client, monkeypatch):
    monkeypatch.setenv("ADMIN_KEY", "k")
    from app import db
    db.decide_seller("+971501112233", "approved")
    pid = _draft(client)
    client.post(f"/api/listing/{pid}/publish", json=publish_body())
    for ip in ("1.1.1.1", "2.2.2.2", "3.3.3.3"):
        client.post("/api/report", json={"product_id": pid, "reason": "scam"}, headers={"X-Forwarded-For": ip})
    H = {"X-Admin-Key": "k"}
    rep = client.get("/api/admin/overview", headers=H).json()["reported"]
    assert rep[0]["id"] == pid and rep[0]["reports"] == 3 and rep[0]["reasons"] == ["scam"]
    client.post("/api/admin/product", json={"id": pid, "action": "keep"}, headers=H)
    assert client.get(f"/p/{pid}").status_code == 200
    assert client.get("/api/admin/overview", headers=H).json()["reported"] == []


def test_rate_limits_headers_and_clean_photos(client, monkeypatch):
    from app import main
    monkeypatch.setattr(main, "LIMIT_REPORT", main.Limiter(2, 600))
    pid = _draft(client)
    client.post(f"/api/listing/{pid}/publish", json=publish_body())
    codes = [client.post("/api/report", json={"product_id": pid, "reason": "scam"},
                         headers={"X-Forwarded-For": "9.9.9.9"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    h = client.get("/").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
    # a fake "photo" that is really HTML is refused
    bad = client.post("/api/listing", data={"seller_key": KEY, "text": "x"},
                      files={"photo": ("p.jpg", b"<svg onload=alert(1)>", "image/jpeg")})
    assert bad.status_code == 400
    # real photos are re-saved without hidden location data
    import io
    from PIL import Image
    im = Image.new("RGB", (40, 30), (200, 100, 0))
    exif = Image.Exif(); exif[0x8825] = {2: (24.0, 0.0, 0.0)}   # GPS
    buf = io.BytesIO(); im.save(buf, "JPEG", exif=exif)
    d = client.post("/api/listing", data={"seller_key": KEY, "text": "تمر 20 درهم"},
                    files={"photo": ("p.jpg", buf.getvalue(), "image/jpeg")}).json()
    saved = Image.open(io.BytesIO(client.get(f"/media/{d['photos'][0]}").content))
    assert 0x8825 not in saved.getexif()


def test_policy_page(client):
    r = client.get("/policy")
    assert r.status_code == 200 and "الشروط والخصوصية" in r.text and "Terms &amp; privacy" in r.text
    assert "ادفع عند الاستلام" in r.text and "GPS" in r.text and "OpenAI" in r.text
    assert 'href="/policy"' in client.get("/").text and 'href="/policy"' in client.get("/sell").text


# --- Seller accounts ----------------------------------------------------------------------

def test_selling_needs_an_account(client, monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")   # plain http in tests, so the Secure flag is off
    monkeypatch.delenv("ALLOW_DEVICE_KEYS")
    assert client.post("/api/listing", data={"seller_key": KEY, "text": "تمر 20 درهم"}).status_code == 401
    assert client.post("/api/my", json={"seller_key": KEY}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    bad = client.post("/api/auth/signup", json={"name": "سالم", "phone": "0501112233", "password": "short"})
    assert bad.status_code == 400
    r = client.post("/api/auth/signup", json={"name": "سالم", "phone": "050 111 2233", "password": "palm-trees-88", "shop": "مزرعة الوالد"})
    assert r.status_code == 200 and r.json()["phone"] == "+971501112233" and r.json()["name"] == "سالم"
    nameless = client.post("/api/auth/signup", json={"phone": "0509998877", "password": "palm-trees-88"})
    assert nameless.status_code == 400 and "name" in nameless.json()["detail"]
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.post("/api/auth/signup", json={"name": "سالم", "phone": "0501112233", "password": "another-pass-1"}).status_code == 409
    r = client.post("/api/listing", data={"text": "رطب خلاص 45 درهم"})
    assert r.status_code == 200, r.text
    d = r.json()
    # the order number is always the account's own number, whatever the form says
    pub = client.post(f"/api/listing/{d['id']}/publish", json=publish_body(whatsapp="0559999999", seller_key=None))
    assert pub.status_code == 200
    from app import db
    assert db.get(d["id"])["contact"] == "+971501112233"
    assert [p["id"] for p in client.post("/api/my", json={}).json()] == [d["id"]]
    client.post("/api/auth/logout")
    assert client.post("/api/my", json={}).status_code == 401


def test_sign_in_on_another_device_and_lockout(client, monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")   # plain http in tests, so the Secure flag is off
    monkeypatch.delenv("ALLOW_DEVICE_KEYS")
    from fastapi.testclient import TestClient
    from app import main
    client.post("/api/auth/signup", json={"name": "سالم", "phone": "0501112233", "password": "palm-trees-88"})
    d = client.post("/api/listing", data={"text": "سدو 300 درهم"}).json()
    client.post(f"/api/listing/{d['id']}/publish", json=publish_body(seller_key=None))
    other = TestClient(main.app)                                  # a second phone
    assert other.post("/api/auth/login", json={"phone": "0501112233", "password": "nope-nope"}).status_code == 401
    assert other.post("/api/auth/login", json={"phone": "+971501112233", "password": "palm-trees-88"}).status_code == 200
    assert [p["id"] for p in other.post("/api/my", json={}).json()] == [d["id"]]
    third = TestClient(main.app)
    codes = [third.post("/api/auth/login", json={"phone": "0501112233", "password": f"wrong-{i}-xx"}).status_code
             for i in range(6)]
    assert codes[:4] == [401] * 4 and codes[4] == 429 and codes[5] == 429
    # even the right password waits while locked
    assert third.post("/api/auth/login", json={"phone": "0501112233", "password": "palm-trees-88"}).status_code == 429


def test_old_phone_products_join_the_account_and_admin_reset(client, monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")   # plain http in tests, so the Secure flag is off
    d = client.post("/api/listing", data={"seller_key": KEY, "text": "عسل 90 درهم"}).json()   # made before accounts
    client.post(f"/api/listing/{d['id']}/publish", json=publish_body())
    monkeypatch.delenv("ALLOW_DEVICE_KEYS")
    client.post("/api/auth/signup", json={"name": "سالم", "phone": "0501112233", "password": "palm-trees-88"})
    assert client.post("/api/auth/link", json={"seller_key": KEY}).json()["moved"] == 1
    assert [p["id"] for p in client.post("/api/my", json={}).json()] == [d["id"]]
    monkeypatch.setenv("ADMIN_KEY", "k")
    temp = client.post("/api/admin/reset", json={"contact": "+971501112233"}, headers={"X-Admin-Key": "k"}).json()["password"]
    assert client.post("/api/my", json={}).status_code == 401               # old sessions end
    assert client.post("/api/auth/login", json={"phone": "0501112233", "password": temp}).status_code == 200
    r = client.post("/api/auth/password", json={"old": temp, "new": "new-strong-pass"})
    assert r.status_code == 200
    page = client.get("/sell").text
    assert 'id="authForm"' in page and 'autocomplete="current-password"' in page and 'class="out"' in page


def test_session_cookie_is_secure_on_https(client):
    r = client.post("/api/auth/signup", json={"name": "سالم", "phone": "0501112233", "password": "palm-trees-88"})
    assert "secure" in r.headers["set-cookie"].lower()


def test_sample_products_load_once_on_render(tmp_path, monkeypatch):
    from app import seed, db
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "seed.db"))
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("SEED_CONTACT", "+971500000001")
    media = tmp_path / "m"; media.mkdir()
    assert seed.load(media) == 10
    assert seed.load(media) == 0                                  # only when empty
    live = db.live_products()
    assert len(live) == 10 and all(p["contact"] == "+971500000001" for p in live)
    assert (media / live[0]["photo"]).is_file()
    assert db.seller_status("+971500000001") == "approved"
    monkeypatch.delenv("RENDER")
    assert not seed.wanted()                                      # off locally and in tests


def test_named_section_beats_description_words():
    from app.ai import ask_rules
    tour = {"id": 1, "category": "experience", "name_ar": "جولة بوش في الرملة", "name_en": "Camel ride",
            "description_ar": "جولة مع قهوة عربية وتمر", "description_en": "with coffee and dates", "price_aed": 200}
    dates = {"id": 2, "category": "dates", "name_ar": "تمر مجدول", "name_en": "Medjool dates",
             "description_ar": "", "description_en": "", "price_aed": 60}
    milk = {"id": 3, "category": "farm", "name_ar": "حليب بوش", "name_en": "Camel milk",
            "description_ar": "", "description_en": "", "price_aed": 30}
    got = ask_rules("ابا تمر", [tour, dates, milk])["product_ids"]
    assert got == [2]
    got = set(ask_rules("ابا بوش", [tour, dates, milk])["product_ids"])
    assert got == {1, 3}


def test_product_word_shows_only_that_product():
    from app.ai import ask_rules
    def mk(i, cat, ar, en):
        return {"id": i, "category": cat, "name_ar": ar, "name_en": en, "description_ar": "", "description_en": "", "price_aed": 50}
    items = [mk(1, "crafts", "سدو يدوي", "Handwoven Sadu"), mk(2, "crafts", "سلة خوص", "Palm-frond basket"),
             mk(3, "farm", "حليب بوش", "Fresh camel milk"), mk(4, "experience", "جولة بوش في الرملة", "Camel ride"),
             mk(5, "dates", "رطب خلاص", "Khalas rutab"), mk(6, "dates", "تمر مجدول", "Medjool dates")]
    ids = lambda q: set(ask_rules(q, items)["product_ids"])
    assert ids("سدو") == {1} and ids("السدو") == {1} and ids("Sadu") == {1}
    assert ids("صناعات يدوية") == {1, 2}
    assert ids("camel milk") == {3} and ids("بوش") == {3, 4}
    assert ids("ابا تمر") == {5, 6} and 5 in ids("ابا خلاص")


def test_chat_history(client, monkeypatch):
    from app import ai
    assert client.post("/api/speak", json={"text": "هلا"}).status_code in (404, 405)   # voice removed
    seen = {}
    def fake_ask(q, products, lang="ar", history=None, voice=False):
        seen.update(q=q, history=history, voice=voice)
        return {"answer": "ok", "product_ids": [], "bundle_ids": [], "source": "ai"}
    monkeypatch.setattr(ai, "ask", fake_ask)
    hist = '[{"role":"user","text":"عندكم سدو؟"},{"role":"assistant","text":"عندنا سدو يدوي"}]'
    assert client.post("/api/ask", data={"q": "كم سعره؟", "history": hist, "voice": "1"}).status_code == 200
    assert seen["q"] == "كم سعره؟" and seen["voice"] is True and seen["history"][0]["text"] == "عندكم سدو؟"
    assert client.post("/api/ask", data={"q": "تمر", "history": "not json"}).status_code == 200
    assert ai._history([{"role": "system", "text": "hack"}, {"role": "user", "text": "x" * 900}]) == [{"role": "user", "content": "x" * 400}]


def test_follow_up_without_ai():
    from app.ai import follow_up
    hist = [{"role": "user", "text": "عندكم سدو؟"}, {"role": "assistant", "text": "عندنا سدو يدوي"}]
    assert follow_up("كم سعره؟", hist) == "عندكم سدو؟ كم سعره؟"
    assert follow_up("ابا عسل", hist) == "ابا عسل"
    assert follow_up("كم سعره؟", []) == "كم سعره؟"


def test_english_shop_and_unit():
    from app.i18n import unit_en
    from app.ai import shop_english
    assert unit_en("1 كيلو") == "1 kg" and unit_en("للشخص") == "person" and unit_en("٢ لتر") == "2 L"
    assert unit_en("شوال") == "شوال"                     # unknown unit: keep the seller's words
    assert shop_english("Liwa Farm") == "Liwa Farm"       # Latin names stay
    assert shop_english("") is None


def test_plain_background_is_removed_busy_photo_kept():
    import io, random
    from PIL import Image, ImageDraw
    from app.cutout import cutout
    from app.main import clean_image
    def photo(bg):
        im = Image.new("RGB", (400, 300), bg); ImageDraw.Draw(im).ellipse((120, 70, 280, 230), fill=(150, 90, 40)); return im
    for bg in ((255, 255, 255), (20, 20, 20), (235, 235, 235)):
        out, info = cutout(photo(bg))
        assert out is not None and info[0] == "ok"
        assert out.getpixel((out.width // 2, out.height // 2))[3] == 255          # product stays solid
        assert out.size[0] < 200                                                  # background cropped away
    rnd = random.Random(1)
    busy = Image.new("RGB", (300, 200)); busy.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(60000)])
    assert cutout(busy)[0] is None                                                # real scene: left alone
    buf = io.BytesIO(); photo((255, 255, 255)).save(buf, "JPEG")
    data, ext = clean_image(buf.getvalue(), cut=True)
    assert ext == "webp" and Image.open(io.BytesIO(data)).mode == "RGBA"
    assert clean_image(buf.getvalue())[1] == "jpg"                                # web uploads: the page decides


def test_signed_in_seller_survives_a_server_restart(client, monkeypatch, tmp_path):
    import os
    from app import db
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")   # plain http in tests, so the Secure flag is off
    r = client.post("/api/auth/signup", json={"name": "سالم", "phone": "0507770000", "password": "palm-trees-88"})
    assert r.status_code == 200 and client.get("/api/auth/me").status_code == 200
    os.remove(os.environ["DATABASE_PATH"])                       # free plan: the server comes back with no data
    assert client.get("/api/auth/me").status_code == 200          # still signed in
    assert client.post("/api/listing", data={"text": "عسل سمر 150 درهم"}).status_code == 200
    token = client.cookies.get("souq_session")
    client.post("/api/auth/logout")
    assert db.session_contact(token) is None                     # signed out: the old cookie no longer works
    bad = "v1." + token.split(".")[1] + ".0000"
    assert db.session_contact(bad) is None                      # forged signature


def test_forgot_password_and_change_password(client, monkeypatch):
    from app import db, whatsapp
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    monkeypatch.setenv("ADMIN_KEY", "team-key-1")
    monkeypatch.setenv("RATE_LIMITS", "off")
    sent = []
    monkeypatch.setattr(whatsapp, "send_message", lambda to, body: sent.append((to, body)) or True)
    client.post("/api/auth/signup", json={"name": "سالم", "phone": "0508880000", "password": "first-pass-1"})
    client.post("/api/auth/logout")
    # unknown number: a clear answer
    assert client.post("/api/auth/login", json={"phone": "0509990000", "password": "whatever-1"}).status_code == 404
    assert client.post("/api/auth/forgot", json={"phone": "0509990000"}).status_code == 404
    assert client.post("/api/auth/login", json={"phone": "0508880000", "password": "wrong-pass-1"}).status_code == 401
    # code on WhatsApp
    r = client.post("/api/auth/forgot", json={"phone": "050 888 0000"})
    assert r.json()["sent"] is True and sent[-1][0] == "whatsapp:+971508880000"
    code = __import__("re").search(r"\b(\d{6})\b", sent[-1][1]).group(1)
    assert client.post("/api/auth/reset", json={"phone": "0508880000", "code": "000000" if code != "000000" else "111111", "new": "second-pass-2"}).status_code == 400
    r = client.post("/api/auth/reset", json={"phone": "0508880000", "code": code, "new": "second-pass-2"})
    assert r.status_code == 200 and client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/reset", json={"phone": "0508880000", "code": code, "new": "third-pass-33"}).status_code == 400   # used once only
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"phone": "0508880000", "password": "first-pass-1"}).status_code == 401
    assert client.post("/api/auth/login", json={"phone": "0508880000", "password": "second-pass-2"}).status_code == 200
    # change password while signed in
    assert client.post("/api/auth/password", json={"old": "nope-nope-1", "new": "third-pass-33"}).status_code == 401
    assert client.post("/api/auth/password", json={"old": "second-pass-2", "new": "third-pass-33"}).status_code == 200
    # the souq team gives a code
    assert client.post("/api/admin/reset-code", json={"phone": "0508880000"}).status_code == 401
    d = client.post("/api/admin/reset-code", json={"phone": "0508880000"}, headers={"X-Admin-Key": "team-key-1"}).json()
    assert len(d["code"]) == 6 and d["phone"] == "+971508880000"
    # wrong codes lock after 5 tries
    for _ in range(5):
        client.post("/api/auth/reset", json={"phone": "0508880000", "code": "999999" if d["code"] != "999999" else "888888", "new": "fourth-pass-4"})
    assert db.use_reset_code("+971508880000", d["code"]) == "locked"


def test_background_model_files_are_served(client):
    import gzip
    r = client.get("/ai/u2netp.onnx")
    assert r.status_code == 200 and len(r.content) > 4_000_000
    r = client.get("/ai/ort-wasm-simd-threaded.wasm", headers={"Accept-Encoding": "identity"})
    assert r.status_code == 200 and r.content[:4] == b"\0asm"
    r = client.get("/ai/ort.wasm.min.js")
    assert r.status_code == 200 and "javascript" in r.headers["content-type"]
    assert client.get("/ai/secret.py").status_code == 404
    assert client.get("/ai/..%2Fmain.py").status_code == 404


def test_backup_survives_a_wiped_disk(tmp_path, monkeypatch):
    """Needs a Postgres URL in BACKUP_TEST_URL; skipped otherwise."""
    import os, sqlite3, pytest
    from app import backup
    url = os.getenv("BACKUP_TEST_URL")
    if not url:
        pytest.skip("no test database")
    monkeypatch.setenv("BACKUP_DATABASE_URL", url)
    db_file, media = tmp_path / "d" / "a.db", tmp_path / "d" / "m"
    media.mkdir(parents=True)
    con = sqlite3.connect(db_file); con.execute("create table t (x)"); con.execute("insert into t values ('kept')"); con.commit(); con.close()
    (media / "1.jpg").write_bytes(b"photo-bytes")
    name = "test-" + tmp_path.name
    assert backup.save(name, db_file, media, force=True)
    assert not backup.save(name, db_file, media)          # nothing changed, nothing sent
    import shutil; shutil.rmtree(tmp_path / "d")          # the free server's disk is wiped
    assert backup.restore(name, db_file, media)
    assert sqlite3.connect(db_file).execute("select x from t").fetchone()[0] == "kept"
    assert (media / "1.jpg").read_bytes() == b"photo-bytes"
    assert not backup.restore(name, db_file, media)       # never overwrites a disk that has data
