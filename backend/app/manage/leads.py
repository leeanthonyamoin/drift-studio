"""Leads inbox: rental requests and handoffs the assistant saved, and their follow-up status."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.manage.errors import InvalidInput
from app.models import Lead

STATUSES = ("new", "contacted", "booked", "closed")


def inbox(db: Session, kind: str | None = None, limit: int = 200) -> list[Lead]:
    q = select(Lead).order_by(Lead.created_at.desc()).limit(limit)
    if kind:
        q = q.where(Lead.kind == kind)
    return list(db.scalars(q))


def set_status(db: Session, lead_id: int, status: str) -> Lead:
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise InvalidInput("That lead no longer exists.")
    if status not in STATUSES:
        raise InvalidInput(f"Status must be one of {', '.join(STATUSES)}.")
    lead.status = status
    db.commit()
    return lead


def remove(db: Session, lead_id: int) -> None:
    lead = db.get(Lead, lead_id)
    if lead is not None:
        db.delete(lead)
        db.commit()
