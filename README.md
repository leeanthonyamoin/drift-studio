<p align="center"><img src="docs/brand/drift-logo-wide.webp" alt="Drift Studio" width="520"></p>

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

## Drift Studio's facts

[`data/studio.json`](data/studio.json) comes from the owner's "Drift Studio 101" flyer: tagline, what the
studio offered, class levels, the 120 sqm space and sound system, the address (2nd floor, Holidays Shopping
Studio & Live Studio Building, Manila East Homes, Taytay), phone 0900 123 4567 (a placeholder, not a real
number), email, and @driftstudioph on Facebook, Instagram and TikTok. The social links are built from that
handle.

Still `TODO_VERIFY`, so the assistant hands these off: rental rate and capacity, opening hours, minimum
booking and notice, payment methods, cancellation and house rules, parking, map link, and how class
booking worked. Fill them in, then reseed:

| Section | What to add |
|---|---|
| `studio`, `location`, `contact` | address, hours, map link, phone / Viber, email, `social` as `{ "instagram": "...", "facebook": "..." }` |
| `classes` | styles offered, how booking worked, payment methods, policies |
| `venues[0].spaces` | one entry per room: `id`, `name`, `size_sqm`, `rate_php_per_hour`, `approx_capacity_pax` (or `max_capacity_pax`) |
| `venues[0]` | `hours`, `minimum_booking_hours`, `minimum_notice_hours`, `booking_url` |
| `rental_policies` | permitted uses, payment, cancellation and rescheduling rules, house rules |
| `camps` | any multi-week programs, in the same shape as `tests/fixtures/studio_fixture.json` |
| `faqs` | question + answer pairs |

```bash
docker compose exec app python -m scripts.seed
```

The admin "Data health" page shows what is still missing.

## Sample class schedule

Drift Studio never had an online store, so [`data/products.json`](data/products.json) is a **sample
schedule made up for the demo**. It uses the same `products.json` shape as a Shopify store, so the
existing parser reads it unchanged. The coaches (MAVI, NIKKO, TRISH, ZANDRO, SOLEIL, JOAQUIN, BEA, KAI,
RENEE), workshop titles and prices (₱350 classes, ₱200 Zumba, ₱600 workshops) are invented. The weekly
plan lives in [`scripts/make_demo_catalog.py`](scripts/make_demo_catalog.py). It is loaded on every
seed; since there's no store, classes have no register link, and the assistant offers the studio's
contact channels instead.

The current file covers 6 weeks from Mon, Dec 21, 2026. When those dates pass, generate fresh ones and
reseed:

```bash
python -m scripts.make_demo_catalog            # 6 weeks from this week's Monday
docker compose exec app python -m scripts.seed
```

## Architecture

```mermaid
flowchart LR
    V[Visitor<br/>mobile browser] -->|POST /api/chat| W[Web channel<br/>FastAPI]
    W --> E[Conversation engine<br/>LLM tool loop]
    E <-->|Chat Completions + function tools| C[(OpenAI<br/>model from .env)]
    E --> T[Tools]
    T -->|read| F[(Postgres<br/>facts)]
    T -->|write| L[(Postgres<br/>leads · conversations)]
    J[data/studio.json<br/>owner-confirmed facts] -->|seed| F
    P[data/products.json<br/>sample class schedule] -->|seed| F
    A[Admin view<br/>HTTP Basic] --> L
    A --> F
```

| Piece | Where |
|---|---|
| Drift Studio facts | [`data/studio.json`](data/studio.json) → `python -m scripts.seed` |
| Read-only fact queries (only confirmed facts, plus `unknown`) | [`app/facts/queries.py`](app/facts/queries.py) |
| Leads: handoffs and rental inquiries | [`app/assistant/handoff.py`](app/assistant/handoff.py) |
| Tool definitions + dispatcher | [`app/assistant/tools.py`](app/assistant/tools.py) |
| System prompt | [`app/assistant/prompts.py`](app/assistant/prompts.py) |
| LLM tool loop (channel-agnostic) | [`app/assistant/engine.py`](app/assistant/engine.py) |
| Web chat + branding | [`app/static/`](app/static), logos in [`docs/brand/`](docs/brand) |
| Admin view | [`app/admin/`](app/admin) |
| Sample class schedule + generator | [`data/products.json`](data/products.json), [`scripts/make_demo_catalog.py`](scripts/make_demo_catalog.py) |
| Catalog loader, optional Shopify sync (off) | [`app/sync/`](app/sync), see [ADR 0001](docs/adr/0001-classes-synced-from-shopify-catalog.md) |
| Vocabulary | [`GLOSSARY.md`](GLOSSARY.md) |

### Brand

| | |
|---|---|
| Near-black | `#1b1b1b` |
| Orange | `#ff6a00` |
| Concrete grey | `#dcdcd9` |

The D mark is redrawn as a vector in [`app/static/brand/drift-mark.svg`](app/static/brand/drift-mark.svg)
(used for the favicon and header). The original logo images are in [`docs/brand/`](docs/brand).

## Run it locally

Requirements: Docker Desktop and an OpenAI API key.

```bash
cp .env.example .env
# edit .env: set OPENAI_API_KEY, OPENAI_MODEL, ADMIN_PASSWORD, POSTGRES_PASSWORD, IP_HASH_SALT
docker compose up --build
```

- Chat: http://localhost:8000
- Admin: http://localhost:8000/admin (user `admin`, password from `.env`)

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
