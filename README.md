<p align="center"><img src="docs/brand/drift-wordmark.png" alt="Drift Studio" width="420"></p>

# Drift Studio Assistant: an AI front desk for a dance studio

> Nothing the assistant does books, holds or confirms anything.

Drift Studio is a 120 sqm dance studio in Taytay, Rizal, with a quality sound system. It offers
**dance classes** (Beginner, Intermediate and Advance levels), **dance workshops**, **Zumba** and **studio
rentals** for training, rehearsals, performances and events. This is a mobile-first web chat that answers the questions its front desk gets all day.
Visitors can write in English, Tagalog or Taglish, for example:

- "Magkano po ang class?"
- "Can I book a rehearsal on Saturday?"
- "Pwede bang i-rent ang studio for a birthday?"

The assistant replies in clear, professional English, switching to Tagalog only when a visitor asks for it.

It **supports** staff (instant FAQ answers, after-hours replies, tidy rental inquiries) and **never
replaces** them. Anything it can't answer from confirmed facts, plus payment problems, complaints,
refunds, events and special requests, is saved as a Lead for a person.

---

## How it stays honest

- **Facts are data, not model memory.** Studio facts live in [`data/studio.json`](data/studio.json),
  seeded into Postgres. The model looks them up with tool calls and only writes the wording.
- **Unknown means "I'm not sure".** Every value not yet confirmed is `TODO_VERIFY`. Tools leave those out
  and return an `unknown` list instead, so the assistant hands off rather than guesses. A test checks that
  no tool output ever contains `TODO_VERIFY`.
- **Rental inquiries, never bookings.** The assistant collects date, time, duration, headcount and
  purpose, suggests Spaces that fit, and estimates the cost from the listed rate (worked out in code).
  Events and short-notice requests always go to staff.
- **An admin view** with leads, full conversation logs (including every tool call), and a "Data health"
  page listing every missing fact.

## The page

The home page (`/`) shows the Drift Studio logo, any active announcements, and the owner buttons. The
chat is a **widget**: an orange bubble in the bottom-right corner that opens a chat box, like Chatwoot.
On phones the chat box opens full screen.

| Owner button | Screen | What it changes |
|---|---|---|
| Update class details | `/admin/classes` | Add, edit or remove classes on the schedule |
| Update booking schedule | `/admin/bookings` | Confirmed rentals, plus the rental requests inbox (**Book it** turns a request into a booking) |
| Update studio details | `/admin/studio` | About, location, contact and class-booking facts; venue hours and booking rules; each room's size, rate and capacity |
| FAQ editor | `/admin/faqs` | Questions and answers the assistant can quote |
| Announcements | `/admin/announcements` | Notices with a date range, shown on the page and given to the assistant |
| Leads & chat history | `/admin` | Handoffs and rental requests with contacts, and full transcripts |
| Widget embed code | `/admin/embed` | The snippet that puts the chat bubble on another website |

Every owner screen asks for the admin login from `.env` (`ADMIN_USERNAME` / `ADMIN_PASSWORD`). With no
password set, the owner screens are switched off.

**Bookings and the assistant:** the assistant can see which times are *taken* (never who booked them)
and tells visitors when a requested time overlaps. It never says a time is free, because only you can
confirm that.

### Embedding the widget elsewhere

Copy the snippet from **Widget embed code**:

```html
<script type="module" src="https://<your app>/static/widget/drift-chat.js" data-api="https://<your app>"></script>
```

Then list that website in `.env` so the browser lets it call the assistant, and restart the app:

```bash
WIDGET_ALLOWED_ORIGINS=https://driftstudio.example
```

## Where the data lives

The database is the source of truth. The owner screens save straight to it.

[`data/studio.json`](data/studio.json) and [`data/products.json`](data/products.json) are **starter
data**: they load on the first run only (`python -m scripts.seed` skips them when the database already
has facts and classes), so your edits survive restarts and redeploys. To start over from the files:

```bash
docker compose exec app python -m scripts.seed --force   # replaces facts, FAQs and classes; keeps bookings and announcements
```

The starter facts come from the owner's "Drift Studio 101" flyer: tagline, what the studio offers, class
levels, the 120 sqm space, phone 0900 123 4567 (a placeholder, not a real number), email, and
@driftstudioph on Facebook, Instagram and TikTok. The owner's rental rates sheet adds the address (2nd floor,
Holidays Shopping Studio & Live Studio Building, Brgy. 3 Manila East, Compound Don Hilario Cruz Ave, Taytay),
the hourly rates by use, capacity (30 max, PHP 25 per extra person per hour), what's included, the
4 ft x 8 ft mirror panels and the JBL PartyBox 320 speaker.

Still unknown, so the assistant hands these off until you fill them in on **Update studio details**:
opening hours, minimum booking and notice, payment methods, cancellation and house rules, parking, map
link, and how class booking works. **Data health** (`/admin/data`) lists every gap.

### Sample class schedule

Drift Studio has no online store, so [`data/products.json`](data/products.json) is a **sample schedule
made up for the demo**, in the same `products.json` shape as a Shopify store. The coaches (MAVI, NIKKO,
TRISH, ZANDRO, SOLEIL, JOAQUIN, BEA, KAI, RENEE), workshop titles and prices (₱350 classes, ₱200 Zumba,
₱600 workshops) are invented; [`scripts/make_demo_catalog.py`](scripts/make_demo_catalog.py) generates
it. Classes have no register link, so the assistant offers the studio's contact channels instead. Classes
you add on **Update class details** are never removed by a catalog reload.

## Architecture

Each module has one job: services in `app/manage/` hold the rules and talk to the database, the owner
routers in `app/admin/` only handle HTTP, and the widget's files each do one thing.

```mermaid
flowchart LR
    V[Visitor] -->|chat bubble| WG[Widget<br/>app/static/widget]
    WG -->|POST /api/chat| W[Web channel]
    W --> E[Conversation engine<br/>LLM tool loop]
    E <-->|function tools| C[(OpenAI)]
    E --> T[Tools]
    T -->|read| DB[(Postgres<br/>facts · classes · bookings · announcements)]
    T -->|write| L[(leads · conversations)]
    O[Owner] -->|login| A[Owner screens<br/>app/admin]
    A --> M[Services<br/>app/manage]
    M --> DB
    M --> L
    S[data/*.json<br/>starter data] -->|first run| DB
```

| Piece | Where |
|---|---|
| Home page + view-only pages (classes, rental, contact, FAQs) | [`app/pages/`](app/pages), [`app/static/site.css`](app/static/site.css) |
| Chat widget: entry · API client · reply rendering · UI · styles | [`app/static/widget/`](app/static/widget): `drift-chat.js`, `api.js`, `render.js`, `panel.js`, `widget.css` |
| Owner screens (one router per screen) + login | [`app/admin/`](app/admin) |
| Owner services: classes, bookings, studio, FAQs, announcements, leads, embed | [`app/manage/`](app/manage) |
| First-run seeding | [`app/facts/bootstrap.py`](app/facts/bootstrap.py), [`scripts/seed.py`](scripts/seed.py) |
| Read-only fact queries (only confirmed facts, plus `unknown`) | [`app/facts/queries.py`](app/facts/queries.py) |
| Leads: handoffs and rental inquiries | [`app/assistant/handoff.py`](app/assistant/handoff.py) |
| Tool definitions + dispatcher | [`app/assistant/tools.py`](app/assistant/tools.py) |
| System prompt | [`app/assistant/prompts.py`](app/assistant/prompts.py) |
| LLM tool loop (channel-agnostic) | [`app/assistant/engine.py`](app/assistant/engine.py) |
| Catalog loader, optional Shopify sync (off) | [`app/sync/`](app/sync), see [ADR 0001](docs/adr/0001-classes-synced-from-shopify-catalog.md) |
| Vocabulary | [`GLOSSARY.md`](GLOSSARY.md) |

### Brand

| | |
|---|---|
| Near-black | `#1b1b1b` |
| Orange | `#ff6a00` |
| Concrete grey | `#dcdcd9` |

The logos the app serves are transparent PNGs in [`app/static/brand/`](app/static/brand): `drift-wordmark.png`
(homepage and owner header), `drift-mark.png` (favicon and chat widget) and `drift-lockup.png` (stacked, not used yet).
They are dark on transparent, so place them on light backgrounds. Older logo images are in [`docs/brand/`](docs/brand).

## Run it locally

Requirements: Docker Desktop and an OpenAI API key.

```bash
cp .env.example .env
# edit .env: set OPENAI_API_KEY, OPENAI_MODEL, ADMIN_PASSWORD, POSTGRES_PASSWORD, IP_HASH_SALT
docker compose up --build
```

- Home page + chat widget: http://localhost:8000
- Owner screens: the buttons on the home page (user `admin`, password from `.env`)

### Tests

The tests use SQLite in memory and a fake OpenAI client, so they need no API key, database or network.
Class tests use `tests/fixtures/products_snapshot.json`, the Drift sample schedule from Dec 21, 2026.
Most fact tests run against `tests/fixtures/studio_fixture.json`, a **made-up**, fully filled-in
Drift-style sample studio (two venues, four halls plus an annex room, rental rules, a past camp called
OFFBEAT, FAQs) with placeholder addresses, `0900` numbers and `drift.example` links, so every rental and
camp path has data to exercise.
`tests/test_drift_data.py` checks the real Drift Studio facts and catalog.

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt     # macOS/Linux: .venv/bin/pip
.venv/Scripts/python -m pytest
```

### Deploy (Cloudflare Tunnel)

The app port is bound to `127.0.0.1` only. Point a Cloudflare Tunnel at `http://localhost:8000` and set
`TRUST_PROXY_HEADERS=true` in `.env` so rate limits use the visitor's `CF-Connecting-IP`.
