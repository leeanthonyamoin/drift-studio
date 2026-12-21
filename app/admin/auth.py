"""Owner login (HTTP Basic, password from .env) and cross-site form protection."""

import secrets
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from app.config import get_settings

REALM = "Drift Studio owner"
security = HTTPBasic(realm=REALM)


def require_admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    """No ADMIN_PASSWORD in .env switches every owner screen off (404)."""
    settings = get_settings()
    if not settings.admin_password:
        raise HTTPException(404)
    ok_user = secrets.compare_digest(credentials.username.encode(), settings.admin_username.encode())
    ok_pass = secrets.compare_digest(credentials.password.encode(), settings.admin_password.encode())
    if not (ok_user and ok_pass):
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate": f'Basic realm="{REALM}"'})
    return credentials.username


def same_origin(request: Request) -> None:
    """Basic-auth credentials are sent automatically, so reject cross-site form posts."""
    origin = request.headers.get("origin") or request.headers.get("referer")
    if not origin or urlparse(origin).netloc != request.url.netloc:
        raise HTTPException(403, "Cross-site request blocked.")
