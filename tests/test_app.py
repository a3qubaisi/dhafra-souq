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
    assert location.startswith("https://wa.me/971501112233?text=")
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
    assert "<script>alert(1)</script>" not in home.text and "&lt;script&gt;" in home.text
    assert "Local sellers" in home.text
    assert client.get("/?category=dates").text.count('class="card"') == 0
    assert client.get("/?category=honey").text.count('class="card"') == 1
    assert client.get("/?category=bogus").status_code == 200


def test_help_and_empty(client):
    assert "نعم" in send(client, Body="مرحبا")
    assert "SELL" not in send(client, Body="")  # help text, no crash
    assert client.get("/health").json() == {"ok": True, "ai": False}


def test_ai_never_invents_price():
    from app import ai
    out = ai._clean({"name_en": "Dates", "price_aed": 999, "category": "dates"}, "fresh dates")
    assert out["price_aed"] is None
    out = ai._clean({"price_aed": 45, "category": "x"}, "dates 45 AED")
    assert out["price_aed"] == 45 and out["category"] == "dates"
