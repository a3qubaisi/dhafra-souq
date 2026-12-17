# Dhafra Souq · سوق الظفرة

**Tatweer Hackathon Edition 2 · Track 2: Community**
Team Lafy: Abdulla Alqubaisi, Eissa Alqubaisi, Reem Alqubaisi

**▶️ Demo video:** [docs/demo.mp4](docs/demo.mp4) — under 3 minutes: the problem, a real run of the working app on a phone (same code as deployed), proof from testers, and the plan.

**📎 Submission files:** [Pitch deck (8 slides)](docs/pitch-deck.pdf) · [Demo video](docs/demo.mp4) · [Existing solutions](docs/existing-solutions.md) · [Evidence from testers](docs/evidence.md) · [AI tools used](docs/ai-tools.md)


Hundreds of thousands of people visit Al Dhafra every year, with Liwa Festival the
biggest event, but most of what they spend leaves when they do. Dhafra Souq lets any
farm or family business in Al Dhafra put a product online in one minute from WhatsApp,
with no shop, website or English needed. Visitors scan a QR code at the stall and keep
ordering directly from the seller on WhatsApp long after the festival ends.

## Who in Al Dhafra gains, and what they gain

- **Farms and date producers, honey keepers, home cooks, Sadu and craft makers, tour guides:**
  a bilingual product page and a printable QR poster, made from a voice note.
- **Young people from the region:** they can run listings for elders and earn by helping
  sellers (the WhatsApp flow is simple enough to teach in minutes).
- **Proof it works:** every page counts views, QR scans and order requests per product,
  so we can show real demand (see `docs/evidence.md`).

## How it works

1. A seller sends a photo plus a voice note or message, for example
   "تمر خلاص من ليوا، كيلو بـ 45 درهم".
2. AI (or offline rules) writes the listing in Arabic and English, with category and price.
   It never invents a price the seller didn't give.
3. The seller checks the draft, sends corrections if needed, and replies **نعم / YES**.
4. They get their product page and a QR poster to print for the stall.
5. Visitors scan the QR or browse the catalog, then tap *Order on WhatsApp*, which opens
   a chat with the seller and a ready-made message.

WhatsApp commands: `منتجاتي` / `MY` (products and stats), `حذف 3` / `REMOVE 3` (hide),
`إلغاء` / `CANCEL` (drop draft), `مساعدة` / `HELP`.

## Privacy and consent

- A product goes live only after the seller replies YES, and the draft tells them their
  WhatsApp number will be shown so visitors can order.
- Sellers can hide any product at any time; only they can hide their own products.
- Visitors' data is not collected; orders happen directly between visitor and seller.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # optional: add keys
uvicorn app.main:app --reload
```

Open http://localhost:8000 for the catalog. Run the tests with `pytest`.

## Connect Telegram (free, recommended for testing)

1. In Telegram, message **@BotFather**, send `/newbot`, and pick a name and username.
2. Copy the token BotFather gives you into the app's `TELEGRAM_BOT_TOKEN` setting.
3. Make sure `PUBLIC_BASE_URL` is set. On startup the app connects the bot to
   `https://<your-app>/telegram` automatically, with a secret header so only Telegram can call it.

The same commands and AI work on Telegram and WhatsApp.

## Connect WhatsApp (Twilio)

1. Twilio console → Messaging → Try it out → *Send a WhatsApp message*; join the sandbox.
2. Set *When a message comes in* to `https://<your-app>/whatsapp` (POST).
3. Add `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` and `PUBLIC_BASE_URL` to the app settings.

## Deploy (Render)

Push to GitHub, then on Render choose *New → Blueprint* and select this repo. Add your keys
under *Environment*. On the free plan the database resets on restart, so add a Render disk
before collecting real evidence.

## Built with

Python, FastAPI, SQLite, qrcode, Twilio WhatsApp API, OpenAI (vision + speech-to-text).
AI tools used are listed in `docs/ai-tools.md`.

## License

MIT, open source as required by the Tatweer Hackathon.


## Trust & safety

- **Seller accounts.** Sellers sign up with their WhatsApp number and a password and can sign in from any device. Passwords are stored with scrypt and a per-account salt; five wrong tries lock the account for 15 minutes; sessions are HttpOnly, SameSite=Lax cookies (Secure on HTTPS). The order number is always the account's own number. Forgot password: the admin issues a temporary one from `/admin`. Products made on a phone before signing up move into the account on first sign-in.

- **New sellers are checked once.** When `ADMIN_KEY` is set, a seller's first product waits until the market admin approves the number at `/admin`; after that their products go live straight away. Blocked numbers can't publish, and their products are taken down.
- **Buyers can report a product** (scam, not as described, number isn't the seller's, offensive). One report per person; three different people take the product down until the admin reviews it.
- **Pay on pickup** advice is shown next to every order button.
- **Photos are cleaned**: only real images are stored, and they are re-saved without hidden data such as GPS location.
- **Limits and headers**: per-visitor rate limits on AI drafts, questions, reports and admin sign-in; `nosniff`, `DENY` framing and a strict referrer policy on every page.
