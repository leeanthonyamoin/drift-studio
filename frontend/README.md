<p align="center"><img src="public/brand/drift-wordmark.png" alt="Drift Studio" width="360"></p>

# Drift Studio Frontend

The website for Drift Studio, a dance studio in Taytay, Rizal that offers dance classes, workshops, Zumba and studio rental. It has three parts:

- **The public site:** Home, Classes, Studio rental, Contact and FAQs, all read from the backend.
- **The owner screens** at `/owner`: leads and chat history, classes, bookings, studio details, FAQs, announcements, data health and the embed code.
- **The chat widget:** a bubble in the corner, built as its own small script that any site can embed.

> Demo assistant. Nothing here is a real booking.

It is one of three repos:

| Repo | Job |
|---|---|
| **drift-studio-frontend** (this one) | The site, the owner screens and the embeddable chat widget |
| [drift-studio-backend](https://github.com/leeanthonyamoin/drift-studio-backend) | The REST API, and the only code that touches the database |
| [drift-studio-assistant](https://github.com/leeanthonyamoin/drift-studio-assistant) | The LLM logic: prompts, tool definitions and the OpenAI call |

```mermaid
flowchart LR
    S[Site pages] -->|/api/v1/public| B[Backend]
    O[Owner screens] -->|/api/v1/owner + session cookie| B
    W[Chat widget] -->|/api/v1/chat| B
    B --> A[Assistant]
```

Everything talks to the backend only, never to the assistant. See [ADR 0002](docs/adr/0002-three-services-backend-fronts-chat.md).

## Stack

Vite, React 19, TypeScript and react-router. The widget is plain TypeScript with no React, so it stays small (about 5 KB gzipped) and can't clash with the page it's embedded in: it renders inside a shadow root.

API types in `src/api/schema.d.ts` are generated from the backend's OpenAPI schema. With the backend running:

```powershell
npm run gen:api
```

## Layout

| Path | Job |
|---|---|
| `src/api/` | `client.ts` is the only `fetch`; `index.ts` has the typed calls; `schema.d.ts` is generated |
| `src/site/` | The public pages and their layout |
| `src/owner/` | The owner screens: `OwnerLayout` checks the session and shows the login form when there is none |
| `src/widget/` | The chat widget: `api.ts` (backend), `history.ts` (what the box showed), `render.ts` (safe text to DOM), `panel.ts` (UI), `boot.ts` (one per page), `drift-chat.ts` (embeddable entry) |
| `src/lib/` | Loading data and display formats |
| `src/styles/` | `site.css` for the public pages; owner styles live in `src/owner/owner.css`, scoped to `.owner-app` |

## Owner login

The owner signs in on `/owner` with the username and password from the backend's `.env`. The backend sets an HttpOnly session cookie, so the page never sees a token. That only works when the browser sees `/api` on the same site as the page: in development, Vite proxies `/api` to the backend. In production, serve both behind one host, or proxy `/api` the same way.

## Run it locally

Start the backend first (see its README), then:

```powershell
npm install
copy .env.example .env
npm run dev
```

Open http://localhost:5173. `API_PROXY_TARGET` in `.env` says where the backend runs (default `http://localhost:8000`).

## Embedding the widget elsewhere

The owner's **Embed** screen shows the snippet:

```html
<script type="module" src="https://<frontend>/widget/drift-chat.js" data-api="https://<backend>"></script>
```

In development the dev server serves it at `/widget/drift-chat.js` too. The backend must list the other site in `WIDGET_ALLOWED_ORIGINS`.

## Build

```powershell
npm run build
```

This type-checks, then builds the site into `dist/` and the widget into `dist/widget/drift-chat.js`. `npm run preview` serves the build on port 4173, with the same `/api` proxy.

## Tests

```powershell
npm test
```

Vitest with Testing Library and jsdom. `fetch` is mocked, so no backend is needed.
