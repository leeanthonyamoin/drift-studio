"""Sliding-window rate limits, counted in the database."""

import hashlib
import secrets
import threading
from datetime import timedelta

from fastapi import Request
from sqlalchemy import delete, select

from app.config import Settings, get_settings
from app.db import session_factory
from app.models import RateHit, utcnow


class RateLimiter:
    """Sliding-window limits kept in the database, so a restart doesn't reset them."""

    def __init__(self, per_minute: int, per_day: int, name: str = ""):
        self.limits = ((timedelta(minutes=1), per_minute), (timedelta(days=1), per_day))
        self.name = name
        # Count and add as one step, or requests at the same moment all pass. Enough for one server process.
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        hashed = hash_ip(f"{self.name}:{key}", get_settings().ip_hash_salt)
        with self._lock, session_factory()() as db:
            now = utcnow()
            db.execute(delete(RateHit).where(RateHit.at < now - timedelta(days=1)))
            times = db.scalars(select(RateHit.at).where(RateHit.key == hashed)).all()
            ok = all(sum(now - t <= window for t in times) < limit for window, limit in self.limits)
            if ok:
                db.add(RateHit(key=hashed, at=now))
            db.commit()
        return ok


def from_worker(request: Request, settings: Settings) -> bool:
    """Whether the request came through the Cloudflare Worker."""
    sent = request.headers.get("x-proxy-token", "")
    return bool(settings.proxy_token) and secrets.compare_digest(sent.encode(), settings.proxy_token.encode())


def client_ip(request: Request, settings: Settings) -> str:
    if from_worker(request, settings):
        visitor = request.headers.get("x-visitor-ip")
        if visitor:
            return visitor.strip()
    if settings.proxy_token:
        return "direct"  # didn't come through the Worker, so its IP headers can't be believed: one shared limit
    if settings.trust_proxy_headers:
        for header in ("cf-connecting-ip", "x-forwarded-for"):
            value = request.headers.get(header)
            if value:
                return value.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def hash_ip(ip: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{ip}".encode()).hexdigest()
