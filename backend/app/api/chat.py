"""Visitor chat: POST /api/v1/chat. The widget's only write endpoint."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.chat.assistant_client import HttpAssistantClient
from app.chat.service import ChatService, new_conversation
from app.config import get_settings
from app.models import Conversation
from app.ratelimit import RateLimiter, client_ip, hash_ip

router = APIRouter(tags=["chat"])
_settings = get_settings()
limiter = RateLimiter(_settings.rate_limit_per_minute, _settings.rate_limit_per_day, "chat")
everyone = RateLimiter(60, _settings.chat_messages_per_day, "chat-total")
_service: ChatService | None = None


def get_chat_service() -> ChatService:
    global _service
    if _service is None:
        settings = get_settings()
        _service = ChatService(HttpAssistantClient(settings), settings)
    return _service


class ChatIn(BaseModel):
    message: str = Field(min_length=1)
    conversation_id: str | None = None


class ChatOut(BaseModel):
    conversation_id: str
    reply: str


@router.post("/chat", response_model=ChatOut)
def chat(body: ChatIn, request: Request, db: Session = Depends(get_db), service: ChatService = Depends(get_chat_service)) -> ChatOut:
    settings = get_settings()
    if not settings.chat_enabled:
        raise HTTPException(404, "The chat is switched off.")
    text = body.message.strip()
    if not text:
        raise HTTPException(422, "Message is empty.")
    if len(text) > settings.max_message_chars:
        raise HTTPException(422, f"Please keep messages under {settings.max_message_chars} characters.")

    ip_hash = hash_ip(client_ip(request, settings), settings.ip_hash_salt)
    if not limiter.allow(ip_hash):
        raise HTTPException(429, "Too many messages. Please wait a moment and try again.")
    if not everyone.allow("all"):
        raise HTTPException(429, "The chat is busy right now. Please try again later.")

    conv = db.get(Conversation, body.conversation_id) if body.conversation_id else None
    # The random conversation id is the visitor's only handle; mobile IPs change too often to bind to.
    if conv is None or conv.channel != "web":
        conv = new_conversation(db, channel="web", ip_hash=ip_hash)

    reply = service.handle_message(db, conv, text)
    return ChatOut(conversation_id=conv.id, reply=reply.text)
