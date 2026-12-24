"""The audit log: owner changes and logins, kept for a year. Read it in the audit_events table."""

from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import AuditEvent, utcnow

KEEP = timedelta(days=365)


def add(db: Session, username: str | None, action: str) -> None:
    """Does not commit."""
    db.execute(delete(AuditEvent).where(AuditEvent.at < utcnow() - KEEP))
    db.add(AuditEvent(username=username, action=action[:200]))


def failed_logins_last_hour(db: Session) -> int:
    q = select(func.count(AuditEvent.id)).where(AuditEvent.action == "login failed", AuditEvent.at > utcnow() - timedelta(hours=1))
    return db.scalar(q) or 0
