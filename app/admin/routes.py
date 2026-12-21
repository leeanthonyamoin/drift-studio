"""Admin view: leads, conversations, data gaps and class sync status.

HTTP Basic auth with the password from .env. If ADMIN_PASSWORD is empty the
admin view is switched off.
"""

import secrets
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Camp, Conversation, Faq, Lead, StudioClass, StudioFact, SyncRun, Venue
from app.sync.shopify import run_sync

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
security = HTTPBasic(realm="Drift Studio assistant admin")
LEAD_STATUSES = ("new", "contacted", "closed")


def require_admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    settings = get_settings()
    if not settings.admin_password:
        raise HTTPException(404)
    ok_user = secrets.compare_digest(credentials.username.encode(), settings.admin_username.encode())
    ok_pass = secrets.compare_digest(credentials.password.encode(), settings.admin_password.encode())
    if not (ok_user and ok_pass):
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate": 'Basic realm="Drift Studio assistant admin"'})
    return credentials.username


def same_origin(request: Request) -> None:
    """Basic-auth credentials are sent automatically, so reject cross-site form posts."""
    origin = request.headers.get("origin") or request.headers.get("referer")
    if not origin or urlparse(origin).netloc != request.url.netloc:
        raise HTTPException(403, "Cross-site request blocked.")


def _render(request: Request, name: str, **ctx: Any) -> HTMLResponse:
    return templates.TemplateResponse(request, name, ctx)


@router.get("", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db), _: str = Depends(require_admin)) -> HTMLResponse:
    leads = db.scalars(select(Lead).order_by(Lead.created_at.desc()).limit(200)).all()
    convs = db.scalars(select(Conversation).order_by(Conversation.last_message_at.desc()).limit(100)).all()
    lead_counts = dict(db.execute(select(Conversation.id, func.count(Lead.id)).join(Lead).group_by(Conversation.id)).all())
    return _render(request, "dashboard.html", leads=leads, conversations=convs, lead_counts=lead_counts, statuses=LEAD_STATUSES)


@router.get("/conversations/{conv_id}", response_class=HTMLResponse)
def conversation(conv_id: str, request: Request, db: Session = Depends(get_db), _: str = Depends(require_admin)) -> HTMLResponse:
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
    return _render(request, "conversation.html", conv=conv, entries=entries)


@router.get("/data", response_class=HTMLResponse)
def data_health(request: Request, db: Session = Depends(get_db), _: str = Depends(require_admin)) -> HTMLResponse:
    gaps: list[tuple[str, str]] = []
    gaps += [("Studio fact", f.key) for f in db.scalars(select(StudioFact).where(StudioFact.verified.is_(False)).order_by(StudioFact.key))]
    for v in db.scalars(select(Venue)):
        gaps += [(f"Venue: {v.name}", k) for k in v.unknown]
        gaps += [(f"Space: {s.name}", "size_sqm") for s in v.spaces if s.size_sqm is None]
    for c in db.scalars(select(Camp)):
        gaps += [(f"Camp: {c.name}", k) for k in c.unknown]
        gaps += [(f"Camp: {c.name}", f"price for {s.title}") for s in c.sessions if not s.price_verified]
    gaps += [("FAQ", f.question) for f in db.scalars(select(Faq).where(Faq.verified.is_(False)))]
    unparsed = db.scalars(
        select(StudioClass).where(StudioClass.parse_ok.is_(False), StudioClass.removed_at.is_(None)).order_by(StudioClass.last_seen_at.desc())
    ).all()
    runs = db.scalars(select(SyncRun).order_by(SyncRun.id.desc()).limit(10)).all()
    return _render(request, "data.html", gaps=gaps, unparsed=unparsed, runs=runs)


@router.post("/sync")
def sync_now(request: Request, db: Session = Depends(get_db), _: str = Depends(require_admin)) -> RedirectResponse:
    same_origin(request)
    run_sync(db)
    return RedirectResponse("/admin/data", status_code=303)


@router.post("/leads/{lead_id}/status")
def set_lead_status(
    lead_id: int, request: Request, status: str = Form(...), db: Session = Depends(get_db), _: str = Depends(require_admin)
) -> RedirectResponse:
    same_origin(request)
    lead = db.get(Lead, lead_id)
    if lead is None or status not in LEAD_STATUSES:
        raise HTTPException(404)
    lead.status = status
    db.commit()
    return RedirectResponse("/admin", status_code=303)


@router.post("/leads/{lead_id}/delete")
def delete_lead(lead_id: int, request: Request, db: Session = Depends(get_db), _: str = Depends(require_admin)) -> RedirectResponse:
    same_origin(request)
    lead = db.get(Lead, lead_id)
    if lead is not None:
        db.delete(lead)
        db.commit()
    return RedirectResponse("/admin", status_code=303)


@router.post("/conversations/{conv_id}/delete")
def delete_conversation(conv_id: str, request: Request, db: Session = Depends(get_db), _: str = Depends(require_admin)) -> RedirectResponse:
    same_origin(request)
    conv = db.get(Conversation, conv_id)
    if conv is not None:
        db.delete(conv)
        db.commit()
    return RedirectResponse("/admin", status_code=303)
