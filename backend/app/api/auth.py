"""Owner login and logout: an HttpOnly session cookie, never a token the page can read."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import alerts, audit, auth
from app.api.deps import SESSION_COOKIE, check_origin, get_db, owner_login_enabled, require_owner
from app.config import get_settings
from app.models import OwnerSession
from app.ratelimit import RateLimiter, client_ip

router = APIRouter(prefix="/auth", tags=["auth"])
login_limiter = RateLimiter(get_settings().login_attempts_per_minute, 200, "login")


class LoginIn(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=256)
    code: str = Field(default="", max_length=10)  # from an authenticator app, when OWNER_TOTP_SECRET is set


class OwnerOut(BaseModel):
    username: str


def _failed(db: Session) -> None:
    audit.add(db, None, "login failed")  # not the typed username: people type passwords there by mistake
    db.commit()
    if audit.failed_logins_last_hour(db) >= 10:
        alerts.send("login", "Someone may be guessing the owner's password: 10 or more failed logins in the last hour.")


@router.post("/login", response_model=OwnerOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> OwnerOut:
    check_origin(request)
    settings = get_settings()
    if not login_limiter.allow(client_ip(request, settings)):
        raise HTTPException(429, "Too many login attempts. Please wait a minute.")
    owner_login_enabled(db)  # after the limiter, which uses a database connection of its own
    if not auth.check_password(db, body.username, body.password):
        _failed(db)
        raise HTTPException(401, "Wrong username or password.")
    if settings.owner_totp_secret:
        if not body.code:
            raise HTTPException(428, "Enter the 6-digit code from your authenticator app.")
        if not auth.check_code(settings.owner_totp_secret, body.code):
            _failed(db)
            raise HTTPException(401, "That code didn't work. Wait for a new one and try again.")
    audit.add(db, body.username, "login")
    token = auth.start_session(db, settings, body.username)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(settings.owner_session_hours * 3600),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api",
    )
    return OwnerOut(username=body.username)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    check_origin(request)
    auth.end_session(db, request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/api")


@router.get("/me", response_model=OwnerOut)
def me(session: OwnerSession = Depends(require_owner)) -> OwnerOut:
    return OwnerOut(username=session.username)
