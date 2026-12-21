"""One assistant turn: the conversation so far in, the next messages out.

Stateless. The backend (drift-studio-backend) stores every message, runs the
tools the model asks for and calls again with their results. Nothing here
touches a database or calls the backend.

On a new visitor message (the history ends with a user message), a system note
with the current Manila time is added before the model's reply. The stable
system prompt is never stored: it is prepended on every request so the prefix
stays identical for OpenAI's automatic prompt caching.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

import openai

from app.assistant.prompts import SYSTEM_PROMPT, time_context
from app.assistant.tools import OPENAI_TOOLS
from app.config import Settings, get_settings

log = logging.getLogger(__name__)

FALLBACK_REPLY = (
    "Sorry, I can't help with that one here. For anything about the studio, please message "
    "Drift Studio's owner directly."
)
ERROR_REPLY = "Sorry, I'm having trouble right now. Please try again in a bit."


class CompletionsClient(Protocol):
    """The slice of openai.OpenAI().chat.completions the engine uses (lets tests fake it)."""

    def create(self, **kwargs: Any) -> Any: ...


@dataclass
class Appended:
    """One message for the backend to store, with what the model reported about it."""

    message: dict[str, Any]
    stop_reason: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass
class Turn:
    append: list[Appended] = field(default_factory=list)
    reply: str | None = None  # None while the last appended message asks for tools

    @property
    def tool_names(self) -> list[str]:
        last = self.append[-1].message if self.append else {}
        return [c["function"]["name"] for c in last.get("tool_calls") or []]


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


def format_now(now: datetime) -> str:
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

    def take_turn(self, messages: list[dict[str, Any]], now: datetime) -> Turn:
        """`now` is studio-local (naive). Always returns a Turn the backend can store as-is."""
        turn = Turn()
        if messages and messages[-1].get("role") == "user":
            turn.append.append(Appended({"role": "system", "content": time_context(format_now(now))}))

        try:
            response = self._create([*messages, *(a.message for a in turn.append)])
        except openai.RateLimitError:
            log.warning("openai rate limited")
            return self._canned(turn, ERROR_REPLY)
        except openai.APIStatusError as exc:
            log.error("openai API error %s: %s", exc.status_code, exc.message)
            return self._canned(turn, ERROR_REPLY)
        except openai.APIConnectionError:
            log.error("openai connection error")
            return self._canned(turn, ERROR_REPLY)
        except openai.OpenAIError as exc:
            log.error("could not call OpenAI (%s); are OPENAI_API_KEY and OPENAI_MODEL set?", exc)
            return self._canned(turn, ERROR_REPLY)

        choice = response.choices[0]
        if choice.finish_reason == "content_filter" or getattr(choice.message, "refusal", None):
            log.info("refusal or content filter")
            return self._canned(turn, FALLBACK_REPLY)

        message = _assistant_message(choice.message)
        usage = getattr(response, "usage", None)
        turn.append.append(
            Appended(
                message,
                stop_reason=choice.finish_reason,
                input_tokens=usage.prompt_tokens if usage else None,
                output_tokens=usage.completion_tokens if usage else None,
            )
        )
        if message.get("tool_calls"):
            return turn

        reply = (message.get("content") or "").strip()
        if not reply:
            turn.append[-1] = Appended({"role": "assistant", "content": FALLBACK_REPLY}, stop_reason=choice.finish_reason)
            reply = FALLBACK_REPLY
        turn.reply = reply
        return turn

    @staticmethod
    def _canned(turn: Turn, text: str) -> Turn:
        """End the turn with a fixed reply, stored as an assistant message so the history stays valid."""
        turn.append.append(Appended({"role": "assistant", "content": text}))
        turn.reply = text
        return turn
