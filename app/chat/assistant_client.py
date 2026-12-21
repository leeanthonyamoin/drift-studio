"""Client for the assistant service's `POST /v1/turns`.

Contract (the assistant never sees the database and never calls back):

    request:  {"messages": [...stored chat messages...], "now": "2026-12-21T19:00:00"}
              header X-Service-Token: <ASSISTANT_SERVICE_TOKEN>
    response: {"append": [{"message": {...}, "stop_reason": "stop",
                           "input_tokens": 10, "output_tokens": 5}, ...],
               "reply": "text for the visitor" | null}

`append` is every message the backend must store, in order (an assistant message,
and on a new visitor turn a system time note before it). When the last appended
assistant message has `tool_calls`, `reply` is null: the backend runs the tools,
stores their results and calls again.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

import httpx

from app.config import Settings

# The assistant may only add these. Visitor text and tool results come from the backend.
ALLOWED_ROLES = ("assistant", "system")


class AssistantError(Exception):
    """The assistant could not be reached or answered with something unusable."""


@dataclass
class AppendedMessage:
    message: dict[str, Any]
    stop_reason: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass
class TurnResult:
    append: list[AppendedMessage]
    reply: str | None

    @property
    def tool_calls(self) -> list[dict[str, Any]]:
        last = self.append[-1].message if self.append else {}
        return list(last.get("tool_calls") or []) if last.get("role") == "assistant" else []


class AssistantClient(Protocol):
    def turn(self, messages: list[dict[str, Any]], now: datetime) -> TurnResult: ...


def parse_turn(data: Any) -> TurnResult:
    """Check the assistant's answer before anything is stored."""
    if not isinstance(data, dict) or not isinstance(data.get("append"), list):
        raise AssistantError("turn response has no append list")
    append = []
    for item in data["append"]:
        msg = item.get("message") if isinstance(item, dict) else None
        if not isinstance(msg, dict) or msg.get("role") not in ALLOWED_ROLES:
            raise AssistantError("turn response appended a message with a role it may not add")
        append.append(
            AppendedMessage(
                message=msg,
                stop_reason=item.get("stop_reason"),
                input_tokens=item.get("input_tokens"),
                output_tokens=item.get("output_tokens"),
            )
        )
    reply = data.get("reply")
    if reply is not None and not isinstance(reply, str):
        raise AssistantError("turn reply must be text or null")
    return TurnResult(append=append, reply=reply)


class HttpAssistantClient:
    def __init__(self, settings: Settings, http: httpx.Client | None = None):
        self.url = settings.assistant_url.rstrip("/") + "/v1/turns"
        self.token = settings.assistant_service_token
        self.http = http or httpx.Client(timeout=settings.assistant_timeout_seconds)

    def turn(self, messages: list[dict[str, Any]], now: datetime) -> TurnResult:
        try:
            res = self.http.post(
                self.url,
                json={"messages": messages, "now": now.isoformat(timespec="minutes")},
                headers={"X-Service-Token": self.token},
            )
        except httpx.HTTPError as exc:
            raise AssistantError(f"could not reach the assistant: {exc}") from exc
        if res.status_code != 200:
            raise AssistantError(f"assistant answered {res.status_code}")
        try:
            data = res.json()
        except ValueError as exc:
            raise AssistantError("assistant answer was not JSON") from exc
        return parse_turn(data)
