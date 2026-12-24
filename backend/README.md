# Drift Studio Backend

The REST API and database for Drift Studio, a dance studio in Taytay, Rizal that offers dance classes, workshops, Zumba and studio rental. It is one of the three services in this repo; the [main README](../README.md) shows how they fit together.

```mermaid
flowchart LR
    W[Site and chat widget] -->|/api/v1| B[Backend]
    O[Owner screens] -->|/api/v1 + session cookie| B
    B --> DB[(Postgres)]
    B -->|POST /v1/turns + service token| A[Assistant]
```

Dependencies run one way only. The widget sends messages to the backend. The backend asks the assistant for a turn, runs any tools it asks for against the database, and stores every message. The assistant never sees the database. See [ADR 0002](../docs/adr/0002-three-services-backend-fronts-chat.md).

## API

Everything lives under `/api/v1`. The OpenAPI schema is at `/api/v1/openapi.json` and the interactive docs at `/api/docs`; both are off when `COOKIE_SECURE=true`.

| Area | Routes | Who |
|---|---|---|
| Public | `GET /public/home`, `/classes`, `/contact`, `/rental`, `/faqs` | Anyone |
| Class booking | `POST /public/classes/{id}/bookings` `{name, contact, spots}` | Anyone (rate limited) |
| Chat | `POST /chat` `{message, conversation_id?}` → `{conversation_id, reply}` | Anyone (rate limited; 404 unless `CHAT_ENABLED=true`) |
| Auth | `POST /auth/login` `{username, password, code?}`, `POST /auth/logout`, `GET /auth/me` | Owner |
| Owner | `/owner/summary`, `/leads`, `/conversations`, `/classes`, `/coaches`, `/class-bookings`, `/bookings`, `/studio`, `/faqs`, `/announcements`, `/data-health`, `/sync`, `/embed` | Owner (cookie) |

Owner input that can't be saved comes back as `422` with a `detail` message written for the owner to read.

### Owner login

`POST /auth/login` checks the owner account in the database and sets an HttpOnly, SameSite=Lax cookie (`drift_owner`, path `/api`). Sessions are stored server-side, so logging out really ends them. Every owner change must come from the same host (or an origin in `OWNER_ALLOWED_ORIGINS`), and login attempts are rate limited. With no account, every owner route answers 404.

The account is made on the first start from `ADMIN_USERNAME` / `ADMIN_PASSWORD` in `.env`, with the password stored as a salted scrypt hash. After that those two settings are ignored. To change the login, which also ends every open session:

```powershell
.venv\Scripts\python -m scripts.set_password
docker compose --env-file backend/.env exec backend python -m scripts.set_password   # with Docker, from the repo's root
```

For two-step login, run `python -m scripts.totp_secret`, add the key to an authenticator app and set it as `OWNER_TOTP_SECRET`. The login page then asks for a 6-digit code after the password. If the phone is lost, empty the setting.

Every owner change, login and failed login is written to the `audit_events` table (who, what, when; kept for a year).

In development the frontend reaches `/api` through Vite's proxy, so the cookie stays same-site.

### The assistant contract

The backend calls `POST {ASSISTANT_URL}/v1/turns` with the header `X-Service-Token: {ASSISTANT_SERVICE_TOKEN}`:

```json
{ "messages": [{"role": "user", "content": "Any classes on Saturday?"}], "now": "2026-12-21T19:05" }
```

and gets back the messages to store, plus the reply when there is one:

```json
{
  "append": [{"message": {"role": "assistant", "content": "Yes! ..."}, "stop_reason": "stop", "input_tokens": 812, "output_tokens": 64}],
  "reply": "Yes! ..."
}
```

When the last appended message has `tool_calls`, `reply` is `null`. The backend runs those tools ([app/chat/tools.py](app/chat/tools.py)), stores the results and calls again, up to `MAX_TOOL_ROUNDS` times. The assistant may only add `assistant` and `system` messages; anything else is refused.

### Class bookings

A class with a capacity can be booked on the site. A booking holds its spots at once, and can't go over the capacity. The assistant reads the same live count (`spots_left` in `search_classes`) and can book with `book_class`: the first call only returns the details to read back, and the backend saves the booking when the same details come again after the visitor's next message ([app/chat/class_booking.py](app/chat/class_booking.py)). The owner can't lower a class's capacity below what's booked, or remove a class that has bookings.

One room is stored as several Spaces, one per use, each with its own rate. A rental for any use blocks the whole room.

## Where the data lives

The database is the source of truth. `data/studio.json` (facts) and `data/products.json` (the sample class schedule) are starter data, loaded on the first start only; after that the owner edits everything through the API. `python -m scripts.seed --force` reloads the starter data and keeps bookings and announcements.

## Layout

| Path | Job |
|---|---|
| `app/api/` | HTTP only: one router per area, and one per owner screen under `owner/` |
| `app/manage/` | Owner-side services: validate input and read or write the database, no HTTP |
| `app/chat/` | The conversation loop, the assistant client and tool execution |
| `app/facts/` | Fact queries the tools and public pages share, and seeding |
| `app/public_views.py` | What the public pages show |
| `app/auth.py` | The owner account and sessions |
| `app/sync/` | Optional class sync from a Shopify `products.json` catalog |

## Run it locally

Without Docker, on SQLite:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
.venv\Scripts\python -m scripts.dev_sqlite
```

Then open http://127.0.0.1:8000/api/docs. Set `ADMIN_PASSWORD` in `.env` before the first start to use the owner routes. Chat needs `CHAT_ENABLED=true` and the assistant running on port 8001 with the same `ASSISTANT_SERVICE_TOKEN`.

To run it with Postgres and the assistant in Docker, see the [main README](../README.md#run-it-with-docker).

## Requests about personal data

To export or delete what is stored about one person, set `DATABASE_URL` to the live database and run:

```powershell
.venv\Scripts\python -m scripts.person_data "their contact"            # prints it
.venv\Scripts\python -m scripts.person_data "their contact" --delete   # prints it, asks, then deletes it
```

## Python packages

The Docker image installs the exact versions in `requirements.lock`, checked against their hashes. After changing `requirements.txt`, or to update packages, run this here (needs [uv](https://docs.astral.sh/uv/)) and commit the result:

```powershell
uv pip compile requirements.txt --universal --python-version 3.12 --generate-hashes --upgrade -o requirements.lock
```

## Tests

```powershell
.venv\Scripts\python -m pytest
```

The tests run on in-memory SQLite with a made-up studio (`tests/fixtures/studio_fixture.json`) and a fake assistant, so they need no network and no OpenAI key.
