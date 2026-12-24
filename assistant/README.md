# Drift Studio Assistant

The chat assistant for Drift Studio, a dance studio in Taytay, Rizal that offers dance classes, workshops, Zumba and studio rental. It holds the prompt, the tool definitions and the OpenAI call, and nothing else. It has no database and never calls the other services.

> The assistant can book a class once the visitor agrees to the details; the backend checks that they did. It never books or confirms a rental.

It is one of the three services in this repo; the [main README](../README.md) shows how they fit together.

```mermaid
flowchart LR
    W[Chat widget] -->|POST /api/v1/chat| B[Backend]
    B -->|POST /v1/turns + service token| A[Assistant]
    A -->|Chat Completions + tools| O[OpenAI]
    B --> DB[(Postgres)]
```

The widget sends messages to the backend. The backend sends this service the conversation so far; the assistant returns either a reply or the tools it wants to call. The backend runs the tools against the database, stores everything and calls again with the results. See [ADR 0002](../docs/adr/0002-three-services-backend-fronts-chat.md).

## The one route

`POST /v1/turns`, with the header `X-Service-Token: {ASSISTANT_SERVICE_TOKEN}`:

```json
{ "messages": [{"role": "user", "content": "Any classes on Saturday?"}], "now": "2026-12-21T19:05" }
```

`now` is Manila wall time. The answer lists every message the backend must store, in order, and the reply when there is one:

```json
{
  "append": [
    {"message": {"role": "system", "content": "Current date and time in Manila: Monday, 21 December 2026, 7:05 PM."}, "stop_reason": null, "input_tokens": null, "output_tokens": null},
    {"message": {"role": "assistant", "content": null, "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "search_classes", "arguments": "{\"date_from\": \"2026-12-26\", \"date_to\": \"2026-12-26\"}"}}]}, "stop_reason": "tool_calls", "input_tokens": 812, "output_tokens": 31}
  ],
  "reply": null
}
```

- A new visitor message (history ending in a `user` message) gets a system note with the current time first.
- `reply` is `null` while the last message asks for tools. Otherwise it is the text for the visitor.
- OpenAI errors, refusals and empty answers still end with an assistant message and a polite canned reply, so the stored history is always valid.
- The service refuses every turn when `ASSISTANT_SERVICE_TOKEN` is empty, and has no public docs.

`GET /healthz` answers `{"status": "ok"}`.

## Layout

| Path | Job |
|---|---|
| `app/assistant/prompts.py` | The stable system prompt (no dates, so it stays cacheable) and the time note |
| `app/assistant/tools.py` | Tool names, descriptions and argument schemas. The backend runs them |
| `app/assistant/engine.py` | One turn: history in, messages to store and the reply out |
| `app/turns.py` | The HTTP route and the service-token check |

The tool names must match the backend's `app/chat/tools.py`; a test on each side checks the list.

## Run it locally

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --port 8001
```

Fill in `OPENAI_API_KEY`, `OPENAI_MODEL` and `ASSISTANT_SERVICE_TOKEN` (the same value as the backend's `.env`). With `gpt-6-luna`, set `OPENAI_REASONING_EFFORT=none`: it refuses function tools with any other effort.

To run it with the backend and Postgres in Docker, see the [main README](../README.md#run-it-with-docker).

## Python packages

The Docker image installs the exact versions in `requirements.lock`, checked against their hashes. After changing `requirements.txt`, or to update packages, run this here (needs [uv](https://docs.astral.sh/uv/)) and commit the result:

```powershell
uv pip compile requirements.txt --universal --python-version 3.12 --generate-hashes --upgrade -o requirements.lock
```

## Tests

```powershell
.venv\Scripts\python -m pytest
```

They use a fake OpenAI client, so they need no key and no network.
