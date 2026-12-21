"""POST /v1/turns: the only route that does work. Only the backend may call it."""

import secrets
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict

from app.assistant.engine import Engine
from app.config import get_settings

router = APIRouter(prefix="/v1", tags=["turns"])
_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = Engine()
    return _engine


def require_service_token(x_service_token: str = Header(default="")) -> None:
    expected = get_settings().assistant_service_token
    if not expected:
        raise HTTPException(503, "ASSISTANT_SERVICE_TOKEN is not set.")
    if not secrets.compare_digest(x_service_token.encode(), expected.encode()):
        raise HTTPException(401, "Bad service token.")


class ChatMessage(BaseModel):
    """One stored chat message, passed through to the model untouched."""

    model_config = ConfigDict(extra="allow")
    role: Literal["user", "assistant", "system", "tool"]


class TurnIn(BaseModel):
    messages: list[ChatMessage]
    now: datetime  # studio-local (Manila) wall time, no offset


class AppendedOut(BaseModel):
    message: dict[str, Any]
    stop_reason: str | None
    input_tokens: int | None
    output_tokens: int | None


class TurnOut(BaseModel):
    append: list[AppendedOut]
    reply: str | None


@router.post("/turns", response_model=TurnOut, dependencies=[Depends(require_service_token)])
def take_turn(body: TurnIn, engine: Engine = Depends(get_engine)) -> TurnOut:
    if not body.messages:
        raise HTTPException(422, "messages is empty.")
    if len(body.messages) > get_settings().max_turn_messages:
        raise HTTPException(422, "Conversation is too long.")
    messages = [m.model_dump() for m in body.messages]
    turn = engine.take_turn(messages, body.now.replace(tzinfo=None))
    return TurnOut(append=[AppendedOut(**vars(a)) for a in turn.append], reply=turn.reply)
