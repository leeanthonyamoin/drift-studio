"""Leads inbox and chat history: every saved Lead and Conversation, with full transcripts."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.owner._base import OWNER, OwnerIn
from app.manage import leads
from app.models import Conversation, Lead

router = APIRouter(dependencies=OWNER, tags=["owner: leads"])


class LeadOut(BaseModel):
    id: int
    conversation_id: str | None
    kind: str
    handoff_reason: str | None
    name: str | None
    contact: str | None
    question: str | None
    rental_date: date | None
    start_time: str | None
    duration_hours: float | None
    pax: int | None
    purpose: str | None
    space_id: str | None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LeadsOut(BaseModel):
    leads: list[LeadOut]
    statuses: list[str]


class StatusIn(OwnerIn):
    status: str


class ConversationSummary(BaseModel):
    id: str
    channel: str
    turn_count: int
    started_at: datetime
    last_message_at: datetime
    lead_count: int


class TranscriptEntry(BaseModel):
    role: str  # user | assistant | system | tool
    kind: str  # text | call | result
    text: str
    at: datetime


class ConversationOut(BaseModel):
    id: str
    channel: str
    started_at: datetime
    entries: list[TranscriptEntry]
    leads: list[LeadOut]


@router.get("/leads", response_model=LeadsOut)
def list_leads(kind: str | None = None, db: Session = Depends(get_db)) -> LeadsOut:
    rows = leads.inbox(db, kind=kind)
    return LeadsOut(leads=[LeadOut.model_validate(r) for r in rows], statuses=list(leads.STATUSES))


@router.patch("/leads/{lead_id}", response_model=LeadOut)
def set_status(lead_id: int, body: StatusIn, db: Session = Depends(get_db)) -> Lead:
    return leads.set_status(db, lead_id, body.status)


@router.delete("/leads/{lead_id}", status_code=204)
def delete_lead(lead_id: int, db: Session = Depends(get_db)) -> Response:
    leads.remove(db, lead_id)
    return Response(status_code=204)


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(db: Session = Depends(get_db)) -> list[ConversationSummary]:
    convs = db.scalars(select(Conversation).order_by(Conversation.last_message_at.desc()).limit(100)).all()
    counts = dict(db.execute(select(Lead.conversation_id, func.count(Lead.id)).group_by(Lead.conversation_id)).all())
    return [
        ConversationSummary(
            id=c.id,
            channel=c.channel,
            turn_count=c.turn_count,
            started_at=c.started_at,
            last_message_at=c.last_message_at,
            lead_count=counts.get(c.id, 0),
        )
        for c in convs
    ]


def _entries(conv: Conversation) -> list[TranscriptEntry]:
    entries = []
    for m in conv.messages:
        msg = m.content if isinstance(m.content, dict) else {"role": m.role, "content": str(m.content)}
        if msg.get("role") == "tool":
            entries.append(TranscriptEntry(role="tool", kind="result", text=str(msg.get("content"))[:1500], at=m.created_at))
            continue
        if msg.get("content"):
            entries.append(TranscriptEntry(role=m.role, kind="text", text=str(msg["content"]), at=m.created_at))
        for call in msg.get("tool_calls") or []:
            fn = call.get("function", {})
            entries.append(TranscriptEntry(role="tool", kind="call", text=f"{fn.get('name')}({fn.get('arguments')})", at=m.created_at))
    return entries


@router.get("/conversations/{conv_id}", response_model=ConversationOut)
def conversation(conv_id: str, db: Session = Depends(get_db)) -> ConversationOut:
    conv = db.get(Conversation, conv_id)
    if conv is None:
        raise HTTPException(404, "That conversation no longer exists.")
    return ConversationOut(
        id=conv.id,
        channel=conv.channel,
        started_at=conv.started_at,
        entries=_entries(conv),
        leads=[LeadOut.model_validate(lead) for lead in conv.leads],
    )


@router.delete("/conversations/{conv_id}", status_code=204)
def delete_conversation(conv_id: str, db: Session = Depends(get_db)) -> Response:
    conv = db.get(Conversation, conv_id)
    if conv is not None:
        db.delete(conv)
        db.commit()
    return Response(status_code=204)
