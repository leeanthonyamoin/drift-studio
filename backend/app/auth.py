"""Owner sign-in: the account and its sessions, both kept in the database.

No HTTP here; app/api/auth.py sets and clears the cookie.
"""

import hashlib
import secrets
import threading
from datetime import timedelta

import pyotp
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import audit
from app.config import Settings
from app.models import OwnerAccount, OwnerSession, utcnow

# scrypt settings, about 16 MB per check. They are stored in each hash, so old hashes survive a change here.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 5
_checks = threading.BoundedSemaphore(4)  # at most 4 password checks (64 MB) at a time


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${key.hex()}"


def _matches(password: str, stored: str) -> bool:
    _, n, r, p, salt, key = stored.split("$")
    with _checks:
        found = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p))
    return secrets.compare_digest(found, bytes.fromhex(key))


def account(db: Session) -> OwnerAccount | None:
    return db.scalars(select(OwnerAccount).limit(1)).first()


def set_account(db: Session, username: str, password: str) -> None:
    """Replace the owner's login. Everyone who was logged in has to log in again."""
    db.execute(delete(OwnerAccount))
    db.execute(delete(OwnerSession))
    db.add(OwnerAccount(username=username, password_hash=hash_password(password)))
    audit.add(db, username, "password changed")
    db.commit()


def create_first_account(db: Session, settings: Settings) -> bool:
    """Make the account from ADMIN_USERNAME / ADMIN_PASSWORD, unless the database already has one."""
    if not settings.admin_password or account(db) is not None:
        return False
    set_account(db, settings.admin_username, settings.admin_password)
    return True


def check_password(db: Session, username: str, password: str) -> bool:
    row = account(db)
    if row is None:
        return False
    db.commit()  # hand the connection back: password checks may have to queue
    # Always check the password too, so a wrong username takes as long as a wrong password.
    ok_pass = _matches(password, row.password_hash)
    return secrets.compare_digest(username.encode(), row.username.encode()) and ok_pass


_last_code = ""
_code_lock = threading.Lock()


def check_code(secret: str, code: str) -> bool:
    """A 6-digit authenticator code, from now or 30 seconds either side. Each works once."""
    global _last_code
    code = code.replace(" ", "")
    with _code_lock:
        if code == _last_code or not pyotp.TOTP(secret).verify(code, valid_window=1):
            return False
        _last_code = code
    return True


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
