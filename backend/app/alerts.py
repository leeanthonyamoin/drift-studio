"""Tell the owner when something is wrong: always in the log, and on ALERT_WEBHOOK_URL when it is set.

Alerts never carry visitor details, only what happened and where.
"""

import logging
import threading
from datetime import datetime, timedelta

import httpx

from app.config import get_settings
from app.models import utcnow

log = logging.getLogger(__name__)
QUIET = timedelta(minutes=15)  # at most one alert of each kind in this time
_last: dict[str, datetime] = {}


def send(kind: str, text: str) -> None:
    now = utcnow()
    if kind in _last and now - _last[kind] < QUIET:
        return
    _last[kind] = now
    log.warning("ALERT %s", text)
    url = get_settings().alert_webhook_url
    if url:
        threading.Thread(target=_post, args=(url, f"Drift Studio: {text}"), daemon=True).start()


def _post(url: str, text: str) -> None:
    try:
        httpx.post(url, json={"text" if "slack.com" in url else "content": text}, timeout=10).raise_for_status()
    except httpx.HTTPError as exc:
        log.error("could not send the alert (%s)", type(exc).__name__)  # not the address: it is a secret
