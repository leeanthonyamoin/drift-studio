"""Channel-agnostic conversation engine (OpenAI Chat Completions + function tools).

Every channel (web chat now; Chatwoot / Messenger / IG later) calls
`handle_message` with a Conversation and the visitor's text and gets a reply.

Each stored Message holds one Chat Completions message dict exactly as it is
sent to the API, and history is only ever appended to. The stable system
prompt is not stored: it is prepended on every request so the prefix stays
identical for OpenAI's automatic prompt caching.
"""

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

import openai
from sqlalchemy.orm import Session

from app.assistant.prompts import SYSTEM_PROMPT, time_context
from app.assistant.tools import OPENAI_TOOLS, ToolContext, run_tool
from app.config import Settings, get_settings
from app.models import Conversation, Message, utcnow

log = logging.getLogger(__name__)

FALLBACK_REPLY = (
    "Sorry, I can't help with that one here. For anything about the studio, please message "
    "Drift Studio's owner directly."
)
ERROR_REPLY = "Sorry, I'm having trouble right now. Please try again in a bit."
TURN_LIMIT_REPLY = (
    "This chat has reached its message limit. Please start a new chat, or message the studio "
    "Drift Studio's owner directly."
)


class CompletionsClient(Protocol):
    """The slice of openai.OpenAI().chat.completions the engine uses (lets tests fake it)."""

    def create(self, **kwargs: Any) -> Any: ...


@dataclass
class EngineReply:
    text: str
    tools_called: list[str] = field(default_factory=list)


def new_conversation(db: Session, channel: str = "web", external_id: str | None = None, ip_hash: str | None = None) -> Conversation:
    conv = Conversation(id=str(uuid.uuid4()), channel=channel, external_id=external_id, ip_hash=ip_hash)
    db.add(conv)
    db.commit()
    return conv


def _history(conv: Conversation) -> list[dict[str, Any]]:
    return [m.content for m in conv.messages]


def _append(db: Session, conv: Conversation, message: dict[str, Any], response: Any = None) -> None:
    msg = Message(conversation_id=conv.id, role=message["role"], content=message)
    if response is not None:
        msg.stop_reason = response.choices[0].finish_reason
        usage = getattr(response, "usage", None)
        if usage is not None:
            msg.input_tokens = usage.prompt_tokens
            msg.output_tokens = usage.completion_tokens
    conv.messages.append(msg)
    db.flush()


def _assistant_message(choice_message: Any) -> dict[str, Any]:
    """Rebuild the assistant message with only the fields the API accepts back."""
    out: dict[str, Any] = {"role": "assistant", "content": choice_message.content}
    calls = [c for c in (choice_message.tool_calls or []) if getattr(c, "type", "function") == "function"]
    if calls:
        out["tool_calls"] = [
            {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
            for c in calls
        ]
    return out


def _format_now(now: datetime) -> str:
    return now.strftime("%A, %d %B %Y, %I:%M %p").replace(" 0", " ")


class Engine:
    def __init__(self, client: CompletionsClient | None = None, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._client = client

    @property
    def client(self) -> CompletionsClient:
        if self._client is None:
            key = self.settings.openai_api_key
            # OpenAI() raises OpenAIError when no key resolves (OPENAI_API_KEY unset).
            self._client = (openai.OpenAI(api_key=key) if key else openai.OpenAI()).chat.completions
        return self._client

    def _create(self, messages: list[dict[str, Any]]) -> Any:
        if not self.settings.openai_model:
            raise openai.OpenAIError("OPENAI_MODEL is not set")
        kwargs: dict[str, Any] = {
            "model": self.settings.openai_model,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *messages],
            "tools": OPENAI_TOOLS,
            "max_completion_tokens": self.settings.openai_max_completion_tokens,
            "store": self.settings.openai_store,
        }
        if self.settings.openai_reasoning_effort:
            kwargs["reasoning_effort"] = self.settings.openai_reasoning_effort
        return self.client.create(**kwargs)

    def handle_message(self, db: Session, conv: Conversation, text: str, now: datetime | None = None) -> EngineReply:
        """`now` is studio-local (naive). Commits the conversation before returning."""
        now = now or datetime.now(self.settings.tz).replace(tzinfo=None)

        if conv.turn_count >= self.settings.max_turns_per_conversation:
            return EngineReply(TURN_LIMIT_REPLY)

        conv.turn_count += 1
        conv.last_message_at = utcnow()
        _append(db, conv, {"role": "user", "content": text})
        _append(db, conv, {"role": "system", "content": time_context(_format_now(now))})
        db.commit()

        ctx = ToolContext(db=db, conversation_id=conv.id, now=now)
        tools_called: list[str] = []

        for _ in range(self.settings.max_tool_rounds):
            try:
                response = self._create(_history(conv))
            except openai.RateLimitError:
                log.warning("openai rate limited")
                return self._finish(db, conv, ERROR_REPLY, tools_called)
            except openai.APIStatusError as exc:
                log.error("openai API error %s: %s", exc.status_code, exc.message)
                return self._finish(db, conv, ERROR_REPLY, tools_called)
            except openai.APIConnectionError:
                log.error("openai connection error")
                return self._finish(db, conv, ERROR_REPLY, tools_called)
            except openai.OpenAIError as exc:
                log.error("could not call OpenAI (%s); are OPENAI_API_KEY and OPENAI_MODEL set?", exc)
                return self._finish(db, conv, ERROR_REPLY, tools_called)

            choice = response.choices[0]
            if choice.finish_reason == "content_filter" or getattr(choice.message, "refusal", None):
                log.info("refusal or content filter in conversation %s", conv.id)
                return self._finish(db, conv, FALLBACK_REPLY, tools_called)

            message = _assistant_message(choice.message)
            _append(db, conv, message, response)

            if message.get("tool_calls"):
                for call in message["tool_calls"]:
                    name = call["function"]["name"]
                    tools_called.append(name)
                    try:
                        args = json.loads(call["function"]["arguments"] or "{}")
                    except json.JSONDecodeError:
                        output = json.dumps({"error": "arguments were not valid JSON"})
                    else:
                        output, _ = run_tool(ctx, name, args)
                    _append(db, conv, {"role": "tool", "tool_call_id": call["id"], "content": output})
                db.commit()
                continue

            reply = (message.get("content") or "").strip()
            db.commit()
            return EngineReply(reply or FALLBACK_REPLY, tools_called)

        log.warning("tool round limit reached in conversation %s", conv.id)
        return self._finish(db, conv, ERROR_REPLY, tools_called)

    def _finish(self, db: Session, conv: Conversation, text: str, tools_called: list[str]) -> EngineReply:
        """Record a canned reply as an assistant turn so the history stays well-formed."""
        last = conv.messages[-1].content if conv.messages else None
        if last and last.get("role") == "assistant" and last.get("tool_calls"):
            # Tool calls with no results yet: answer them so the history stays valid.
            for call in last["tool_calls"]:
                _append(db, conv, {"role": "tool", "tool_call_id": call["id"], "content": json.dumps({"error": "aborted"})})
        if not conv.messages or conv.messages[-1].role != "assistant" or conv.messages[-1].content.get("tool_calls"):
            _append(db, conv, {"role": "assistant", "content": text})
        db.commit()
        return EngineReply(text, tools_called)
