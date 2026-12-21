"""Leads & chat history: every saved Lead and Conversation, with full transcripts."""

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.admin.auth import require_admin, same_origin
from app.admin.templating import back, render
from app.db import get_db
from app.manage import leads
from app.manage.errors import InvalidInput
from app.models import Conversation, Lead

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


@router.get("", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    convs = db.scalars(select(Conversation).order_by(Conversation.last_message_at.desc()).limit(100)).all()
    lead_counts = dict(db.execute(select(Conversation.id, func.count(Lead.id)).join(Lead).group_by(Conversation.id)).all())
    return render(request, "dashboard.html", leads=leads.inbox(db), conversations=convs, lead_counts=lead_counts, statuses=leads.STATUSES)


@router.get("/conversations/{conv_id}", response_class=HTMLResponse)
def conversation(conv_id: str, request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    conv = db.get(Conversation, conv_id)
    if conv is None:
        raise HTTPException(404)
    entries = []
    for m in conv.messages:
        msg = m.content if isinstance(m.content, dict) else {"role": m.role, "content": str(m.content)}
        if msg.get("role") == "tool":
            entries.append({"role": "tool", "kind": "result", "text": str(msg.get("content"))[:1500], "at": m.created_at})
            continue
        if msg.get("content"):
            entries.append({"role": m.role, "kind": "text", "text": msg["content"], "at": m.created_at})
        for call in msg.get("tool_calls") or []:
            fn = call.get("function", {})
            entries.append({"role": "tool", "kind": "call", "text": f"{fn.get('name')}({fn.get('arguments')})", "at": m.created_at})
    return render(request, "conversation.html", conv=conv, entries=entries)


@router.post("/leads/{lead_id}/status")
def set_status(lead_id: int, request: Request, status: str = Form(...), next: str = Form("/admin"), db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    target = next if next.startswith("/admin") else "/admin"
    try:
        leads.set_status(db, lead_id, status)
    except InvalidInput as exc:
        return back(target, error=str(exc))
    return back(target, ok="Status updated.")


@router.post("/leads/{lead_id}/delete")
def delete_lead(lead_id: int, request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    leads.remove(db, lead_id)
    return back("/admin", ok="Lead deleted.")


@router.post("/conversations/{conv_id}/delete")
def delete_conversation(conv_id: str, request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    same_origin(request)
    conv = db.get(Conversation, conv_id)
    if conv is not None:
        db.delete(conv)
        db.commit()
    return back("/admin", ok="Conversation deleted.")
