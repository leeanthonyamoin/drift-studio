"""The conversation loop: store the visitor's message, ask the assistant for a turn,
run any tools it asks for, store everything, and return the reply.

Each stored Message holds one chat message dict exactly as the assistant gets it
back, and history is only ever appended to.
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.chat.assistant_client import AppendedMessage, AssistantClient, AssistantError
from app.chat.tools import ToolContext, run_tool_call
from app.config import Settings
from app.models import Conversation, Message, utcnow

log = logging.getLogger(__name__)

ERROR_REPLY = "Sorry, I'm having trouble right now. Please try again in a bit."
TURN_LIMIT_REPLY = (
    "This chat has reached its message limit. Please start a new chat, or message "
    "Drift Studio's owner directly."
)


@dataclass
class ChatReply:
    text: str
    tools_called: list[str] = field(default_factory=list)


def new_conversation(db: Session, channel: str = "web", external_id: str | None = None, ip_hash: str | None = None) -> Conversation:
    conv = Conversation(id=str(uuid.uuid4()), channel=channel, external_id=external_id, ip_hash=ip_hash)
    db.add(conv)
    db.commit()
    return conv


def _append(conv: Conversation, item: AppendedMessage) -> None:
    conv.messages.append(
        Message(
            conversation_id=conv.id,
            role=item.message["role"],
            content=item.message,
            stop_reason=item.stop_reason,
            input_tokens=item.input_tokens,
            output_tokens=item.output_tokens,
        )
    )


def _history(conv: Conversation) -> list[dict[str, Any]]:
    return [m.content for m in conv.messages]


class ChatService:
    def __init__(self, assistant: AssistantClient, settings: Settings):
        self.assistant = assistant
        self.settings = settings

    def handle_message(self, db: Session, conv: Conversation, text: str, now: datetime | None = None) -> ChatReply:
        """`now` is studio-local (naive). Commits the conversation before returning."""
        now = now or datetime.now(self.settings.tz).replace(tzinfo=None)
        if conv.turn_count >= self.settings.max_turns_per_conversation:
            return ChatReply(TURN_LIMIT_REPLY)

        conv.turn_count += 1
        conv.last_message_at = utcnow()
        _append(conv, AppendedMessage({"role": "user", "content": text}))
        db.commit()

        ctx = ToolContext(db=db, conversation_id=conv.id, now=now)
        tools_called: list[str] = []
        for _ in range(self.settings.max_tool_rounds):
            try:
                turn = self.assistant.turn(_history(conv), now)
            except AssistantError as exc:
                log.error("assistant turn failed in conversation %s: %s", conv.id, exc)
                return self._finish(db, conv, ERROR_REPLY, tools_called)

            for item in turn.append:
                _append(conv, item)
            calls = turn.tool_calls
            if calls:
                for call in calls:
                    tools_called.append(str((call.get("function") or {}).get("name", "")))
                    output = run_tool_call(ctx, call)
                    _append(conv, AppendedMessage({"role": "tool", "tool_call_id": call.get("id"), "content": output}))
                db.commit()
                continue

            reply = (turn.reply or "").strip()
            if not reply:
                return self._finish(db, conv, ERROR_REPLY, tools_called)
            db.commit()
            return ChatReply(reply, tools_called)

        log.warning("tool round limit reached in conversation %s", conv.id)
        return self._finish(db, conv, ERROR_REPLY, tools_called)

    def _finish(self, db: Session, conv: Conversation, text: str, tools_called: list[str]) -> ChatReply:
        """Record a canned reply as an assistant turn so the history stays well-formed."""
        last = conv.messages[-1].content if conv.messages else None
        if last and last.get("role") == "assistant" and last.get("tool_calls"):
            # Tool calls with no results yet: answer them so the history stays valid.
            for call in last["tool_calls"]:
                _append(conv, AppendedMessage({"role": "tool", "tool_call_id": call.get("id"), "content": '{"error": "aborted"}'}))
        if conv.messages[-1].role != "assistant" or conv.messages[-1].content.get("tool_calls"):
            _append(conv, AppendedMessage({"role": "assistant", "content": text}))
        db.commit()
        return ChatReply(text, tools_called)
