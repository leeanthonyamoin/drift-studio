<p align="center"><img src="frontend/public/brand/drift-wordmark.png" alt="Drift Studio" width="360"></p>

# Drift Studio

The website, owner screens and AI chat assistant for Drift Studio, a dance studio in Taytay, Rizal that offers dance classes, workshops, Zumba and studio rental. Visitors book classes on the site or in the chat, and ask the chat about classes, open spots, prices and rental; it answers from facts the owner has confirmed and passes everything else to staff.

> Demo assistant. Nothing here is a real booking.

It is three services in one repo:

| Folder | Job | Built with |
|---|---|---|
| [frontend](frontend/README.md) | The site, the owner screens and the embeddable chat widget | React, TypeScript, Vite |
| [backend](backend/README.md) | The REST API, and the only code that touches the database | FastAPI, SQLAlchemy, Postgres |
| [assistant](assistant/README.md) | The LLM logic: prompts, tool definitions and the OpenAI call | FastAPI, OpenAI |

```mermaid
flowchart LR
    F[Frontend: site, owner screens, chat widget] -->|/api/v1| B[Backend]
    B --> DB[(Postgres)]
    B -->|POST /v1/turns + service token| A[Assistant]
    A -->|Chat Completions + tools| O[OpenAI]
```

Dependencies run one way only. The assistant decides what to say and which tools to call; the backend runs those tools against the database and stores every message. The assistant never sees the database, and the frontend never talks to the assistant.

More: [glossary](GLOSSARY.md), [why three services](docs/adr/0002-three-services-backend-fronts-chat.md), [why one repo](docs/adr/0003-one-repo-for-the-three-services.md).

## Set up

You need Python 3.12, Node and an OpenAI API key. Copy the example settings:

```powershell
copy assistant\.env.example assistant\.env
copy backend\.env.example backend\.env
copy frontend\.env.example frontend\.env
```

- In `assistant\.env`, fill in `OPENAI_API_KEY` and `OPENAI_MODEL`.
- Put the same long random `ASSISTANT_SERVICE_TOKEN` in `assistant\.env` and `backend\.env`.
- In `backend\.env`, set `ADMIN_PASSWORD` for the owner screens (it makes the login on the first start; [changing it later](backend/README.md#owner-login) is a command), and change `POSTGRES_PASSWORD` and `IP_HASH_SALT`.

## Run it with Docker

Docker runs Postgres, the backend and the assistant. From this folder:

```powershell
docker compose --env-file backend/.env up --build
```

Then start the frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The site doesn't link to the owner screens: log in at http://localhost:5173/owner_login.

## Run it without Docker

Each service runs on its own, with the backend on SQLite. Start the [assistant](assistant/README.md#run-it-locally), then the [backend](backend/README.md#run-it-locally), then the [frontend](frontend/README.md#run-it-locally).

## Deploy

The site, backend and database can run on free plans at Cloudflare, Render and Neon, with the chat as an optional extra. See [the deploy guide](docs/deploy.md).

## Tests

Each folder has its own tests, and none of them need a network or an API key:

| Folder | Command |
|---|---|
| `assistant`, `backend` | `.venv\Scripts\python -m pytest` |
| `frontend` | `npm test` |
