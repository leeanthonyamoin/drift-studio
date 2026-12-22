"""Owner login and logout: an HttpOnly session cookie, never a token the page can read."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import auth
from app.api.deps import SESSION_COOKIE, check_origin, get_db, owner_login_enabled, require_owner
from app.config import get_settings
from app.models import OwnerSession
from app.ratelimit import RateLimiter, client_ip

router = APIRouter(prefix="/auth", tags=["auth"])
login_limiter = RateLimiter(get_settings().login_attempts_per_minute, 10_000)


class LoginIn(BaseModel):
    username: str
    password: str


class OwnerOut(BaseModel):
    username: str


@router.post("/login", response_model=OwnerOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> OwnerOut:
    owner_login_enabled()
    check_origin(request)
    settings = get_settings()
    if not login_limiter.allow(client_ip(request, settings)):
        raise HTTPException(429, "Too many login attempts. Please wait a minute.")
    if not auth.check_password(settings, body.username, body.password):
        raise HTTPException(401, "Wrong username or password.")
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
