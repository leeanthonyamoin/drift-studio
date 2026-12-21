"""Owner sign-in: check the password from .env and keep server-side sessions.

No HTTP here; app/api/auth.py sets and clears the cookie.
"""

import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import OwnerSession, utcnow


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def check_password(settings: Settings, username: str, password: str) -> bool:
    if not settings.admin_password:
        return False
    ok_user = secrets.compare_digest(username.encode(), settings.admin_username.encode())
    ok_pass = secrets.compare_digest(password.encode(), settings.admin_password.encode())
    return ok_user and ok_pass


def start_session(db: Session, settings: Settings, username: str) -> str:
    """Returns the token for the cookie. Expired sessions are cleared on the way."""
    now = utcnow()
    db.execute(delete(OwnerSession).where(OwnerSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    db.add(OwnerSession(token_hash=_hash(token), username=username, expires_at=now + timedelta(hours=settings.owner_session_hours)))
    db.commit()
    return token


def session_for(db: Session, token: str | None) -> OwnerSession | None:
    if not token:
        return None
    row = db.get(OwnerSession, _hash(token))
    if row is None or row.expires_at <= utcnow():
        return None
    return row


def end_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(OwnerSession).where(OwnerSession.token_hash == _hash(token)))
        db.commit()
