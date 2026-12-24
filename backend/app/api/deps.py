"""Shared request dependencies: database session, studio clock, owner login, origin check."""

from collections.abc import Iterator
from datetime import datetime
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app import audit, auth
from app.config import get_settings
from app.db import get_db
from app.models import OwnerSession

SESSION_COOKIE = "drift_owner"
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")

__all__ = ["get_db", "studio_now", "require_owner", "check_origin", "SESSION_COOKIE"]


def studio_now() -> datetime:
    """Studio-local wall time, naive, matching how class and booking times are stored."""
    return datetime.now(get_settings().tz).replace(tzinfo=None)


def check_origin(request: Request) -> None:
    """The session cookie is sent automatically, so refuse changes started by another site."""
    origin = request.headers.get("origin") or request.headers.get("referer")
    if not origin:
        raise HTTPException(403, "Cross-site request blocked.")
    parsed = urlparse(origin)
    if parsed.netloc == request.headers.get("host"):
        return
    if f"{parsed.scheme}://{parsed.netloc}" in get_settings().owner_origins:
        return
    raise HTTPException(403, "Cross-site request blocked.")


def owner_login_enabled(db: Session) -> None:
    """With no owner account in the database, every owner route is switched off."""
    if auth.account(db) is None:
        raise HTTPException(404, "Owner login is switched off.")


def require_owner(request: Request, db: Session = Depends(get_db)) -> Iterator[OwnerSession]:
    """Refuses anyone without a session, and writes each change that worked to the audit log."""
    owner_login_enabled(db)
    session = auth.session_for(db, request.cookies.get(SESSION_COOKIE))
    if session is None:
        raise HTTPException(401, "Please log in.")
    username = session.username
    if request.method in SAFE_METHODS:
        yield session
        return
    check_origin(request)
    yield session  # a refused or failed change raises here, so it is not recorded
    audit.add(db, username, f"{request.method} {request.url.path}")
    db.commit()
