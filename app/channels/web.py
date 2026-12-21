"""Web chat channel: POST /api/chat.

A future Chatwoot / Messenger / IG channel is another module like this one:
map the incoming message to a Conversation (channel + external_id) and call
Engine.handle_message.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assistant.engine import Engine, new_conversation
from app.config import get_settings
from app.db import get_db
from app.models import Conversation
from app.ratelimit import RateLimiter, client_ip, hash_ip

router = APIRouter()
_settings = get_settings()
limiter = RateLimiter(_settings.rate_limit_per_minute, _settings.rate_limit_per_day)
_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = Engine()
    return _engine


class ChatIn(BaseModel):
    message: str = Field(min_length=1)
    conversation_id: str | None = None


class ChatOut(BaseModel):
    conversation_id: str
    reply: str


@router.post("/api/chat", response_model=ChatOut)
def chat(body: ChatIn, request: Request, db: Session = Depends(get_db), engine: Engine = Depends(get_engine)) -> ChatOut:
    settings = get_settings()
    text = body.message.strip()
    if not text:
        raise HTTPException(422, "Message is empty.")
    if len(text) > settings.max_message_chars:
        raise HTTPException(422, f"Please keep messages under {settings.max_message_chars} characters.")

    ip_hash = hash_ip(client_ip(request, settings), settings.ip_hash_salt)
    if not limiter.allow(ip_hash):
        raise HTTPException(429, "Too many messages. Please wait a moment and try again.")

    conv = db.get(Conversation, body.conversation_id) if body.conversation_id else None
    # The random conversation id is the visitor's only handle; mobile IPs change too often to bind to.
    if conv is None or conv.channel != "web":
        conv = new_conversation(db, channel="web", ip_hash=ip_hash)

    reply = engine.handle_message(db, conv, text)
    return ChatOut(conversation_id=conv.id, reply=reply.text)
