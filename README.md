# Drift Studio Backend

The REST API and database for Drift Studio, a dance studio in Taytay, Rizal that offers dance classes, workshops, Zumba and studio rental. It is one of three repos:

| Repo | Job |
|---|---|
| [drift-studio-frontend](https://github.com/leeanthonyamoin/drift-studio-frontend) | The site, the owner screens and the embeddable chat widget |
| **drift-studio-backend** (this one) | The REST API, and the only code that touches the database |
| [drift-studio-assistant](https://github.com/leeanthonyamoin/drift-studio-assistant) | The LLM logic: prompts, tool definitions and the OpenAI call |

```mermaid
flowchart LR
    W[Site and chat widget] -->|/api/v1| B[Backend]
    O[Owner screens] -->|/api/v1 + session cookie| B
    B --> DB[(Postgres)]
    B -->|POST /v1/turns + service token| A[Assistant]
```

Dependencies run one way only. The widget sends messages to the backend. The backend asks the assistant for a turn, runs any tools it asks for against the database, and stores every message. The assistant never sees the database. See [ADR 0002](docs/adr/0002-three-services-backend-fronts-chat.md).

## API

Everything lives under `/api/v1`. The OpenAPI schema is at `/api/v1/openapi.json` and the interactive docs at `/api/docs`.

| Area | Routes | Who |
|---|---|---|
| Public | `GET /public/home`, `/classes`, `/contact`, `/rental`, `/faqs` | Anyone |
| Chat | `POST /chat` `{message, conversation_id?}` → `{conversation_id, reply}` | Anyone (rate limited) |
| Auth | `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` | Owner |
| Owner | `/owner/summary`, `/leads`, `/conversations`, `/classes`, `/bookings`, `/studio`, `/faqs`, `/announcements`, `/data-health`, `/sync`, `/embed` | Owner (cookie) |

Owner input that can't be saved comes back as `422` with a `detail` message written for the owner to read.

### Owner login

`POST /auth/login` checks `ADMIN_USERNAME` / `ADMIN_PASSWORD` from `.env` and sets an HttpOnly, SameSite=Lax cookie (`drift_owner`, path `/api`). Sessions are stored server-side, so logging out really ends them. Every owner change must come from the same host (or an origin in `OWNER_ALLOWED_ORIGINS`), and login attempts are rate limited. With no `ADMIN_PASSWORD`, every owner route answers 404.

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
| `app/auth.py` | Password check and owner sessions |
| `app/sync/` | Optional class sync from a Shopify `products.json` catalog |

## Run it locally

Without Docker, on SQLite:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
.venv\Scripts\python -m scripts.dev_sqlite
```

Then open http://127.0.0.1:8000/api/docs. Set `ADMIN_PASSWORD` in `.env` to use the owner routes. Chat needs the assistant running on port 8001 with the same `ASSISTANT_SERVICE_TOKEN`.

With Docker (Postgres, backend and assistant; `drift-studio-assistant` must sit next to this folder):

```powershell
docker compose up --build
```

## Tests

```powershell
.venv\Scripts\python -m pytest
```

The tests run on in-memory SQLite with a made-up studio (`tests/fixtures/studio_fixture.json`) and a fake assistant, so they need no network and no OpenAI key.
