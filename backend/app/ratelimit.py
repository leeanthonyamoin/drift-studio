"""Tiny in-memory sliding-window rate limiter (single process is enough for a demo)."""

import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.config import Settings


class RateLimiter:
    def __init__(self, per_minute: int, per_day: int):
        self.limits = ((60.0, per_minute), (86400.0, per_day))
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > self.limits[-1][0]:
                hits.popleft()
            for window, limit in self.limits:
                if sum(1 for t in hits if now - t <= window) >= limit:
                    return False
            hits.append(now)
            return True


def client_ip(request: Request, settings: Settings) -> str:
    sent = request.headers.get("x-proxy-token", "")
    if settings.proxy_token and secrets.compare_digest(sent.encode(), settings.proxy_token.encode()):
        visitor = request.headers.get("x-visitor-ip")
        if visitor:
            return visitor.strip()
    if settings.trust_proxy_headers:
        for header in ("cf-connecting-ip", "x-forwarded-for"):
            value = request.headers.get(header)
            if value:
                return value.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def hash_ip(ip: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{ip}".encode()).hexdigest()
