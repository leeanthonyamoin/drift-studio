# Three services: the backend owns the data and fronts the chat

The single app is split into three repos: **drift-studio-frontend** (the page, owner screens and embeddable widget), **drift-studio-backend** (the REST `/api/v1` API and the only code that touches the database) and **drift-studio-assistant** (the LLM logic). The widget sends chat messages to the backend, never to the assistant. The backend calls the assistant's stateless `POST /v1/turns`, which returns either a reply or a list of tool calls. The backend runs those tool calls against the database and calls again, up to a fixed limit. Dependencies run one way only (frontend → backend → assistant), so the assistant has no database, no secrets beyond the OpenAI key, and no route back into the backend.

## Considered Options

- **Widget talks to the assistant directly, and the assistant calls a backend `/internal` API for its tools.** Rejected: it creates a two-way dependency between backend and assistant and two public origins for the widget, and the assistant would need database-shaped knowledge to be tested.
- **The backend does everything (prompts and the OpenAI call too).** Rejected: it would put the LLM logic back inside the data service, which the split is meant to separate.

## Consequences

- Each tool call costs one extra backend → assistant round trip. That's fine at a studio's volume; batch tool calls in one turn if it ever matters.
- Tool definitions live in the assistant, but tool execution lives in the backend. A new tool needs a change in both repos, and they must agree on its name and arguments.
- Owner login is an HttpOnly cookie set by the backend, so the frontend must reach `/api` from the same site (Vite's proxy in dev).
