import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import auth
from app import db as app_db
from app.chat.assistant_client import AppendedMessage, AssistantError, TurnResult
from app.config import get_settings
from app.facts.seed import load_studio_json, seed  # noqa: F401  (load_studio_json used by test_drift_data)
from app.sync.shopify import apply_products

FIXTURES = Path(__file__).parent / "fixtures"
# A fully filled-in sample studio, so every tool path has data to exercise.
# The real Drift Studio facts in data/studio.json are checked in test_drift_data.py.
STUDIO_FIXTURE = FIXTURES / "studio_fixture.json"
# Monday 21 Dec 2026, 10:00 in Manila: the first day of the sample Drift class schedule.
NOW = datetime(2026, 12, 21, 10, 0)
# products_snapshot.json is the Drift demo schedule (make_demo_catalog --start 2026-12-21).
# Loaded with a store URL here so register links are exercised too.
STORE = "https://shop.example"


@pytest.fixture
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    app_db.configure(eng)
    app_db.init_db()
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine) -> Iterator[Session]:
    session = app_db.session_factory()()
    seed(session, load_studio_json(STUDIO_FIXTURE))
    yield session
    session.close()


@pytest.fixture
def products() -> list[dict[str, Any]]:
    return json.loads((FIXTURES / "products_snapshot.json").read_text(encoding="utf-8"))["products"]


@pytest.fixture
def synced_db(db: Session, products) -> Session:
    apply_products(db, products, STORE)
    return db


# --- A fake assistant service (POST /v1/turns) ------------------------------


def reply_turn(text: str) -> TurnResult:
    return TurnResult(append=[AppendedMessage({"role": "assistant", "content": text}, "stop", 10, 5)], reply=text)


def tool_turn(*calls: tuple[str, Any]) -> TurnResult:
    tool_calls = [
        {"id": f"call_{i}", "type": "function", "function": {"name": name, "arguments": args if isinstance(args, str) else json.dumps(args)}}
        for i, (name, args) in enumerate(calls)
    ]
    return TurnResult(append=[AppendedMessage({"role": "assistant", "content": None, "tool_calls": tool_calls}, "tool_calls", 10, 5)], reply=None)


class FakeAssistant:
    """Plays back scripted turns and records the history it was sent each time."""

    def __init__(self, turns: list[TurnResult | Exception]):
        self.turns = list(turns)
        self.calls: list[list[dict[str, Any]]] = []

    def turn(self, messages: list[dict[str, Any]], now: datetime) -> TurnResult:
        self.calls.append(json.loads(json.dumps(messages)))
        item = self.turns.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


__all__ = ["AssistantError", "FakeAssistant", "reply_turn", "tool_turn"]


# --- The HTTP app -------------------------------------------------------------

PASSWORD = "s3cret"
SAME_SITE = {"origin": "http://testserver"}


@pytest.fixture
def client(db, monkeypatch) -> TestClient:
    """The API on the seeded test database, with the studio clock fixed at NOW."""
    from app.api import auth as auth_api
    from app.api import chat as chat_api
    from app.api import class_bookings as public_bookings
    from app.api import public
    from app.ratelimit import RateLimiter
    from app.api.owner import announcements, bookings, class_bookings, classes, coaches, data
    from app.db import get_db
    from app.main import create_app

    monkeypatch.setattr(auth, "SCRYPT_N", 2)  # fast hashes
    auth.set_account(db, "admin", PASSWORD)
    for module in (public, public_bookings, announcements, bookings, class_bookings, classes, coaches, data):
        monkeypatch.setattr(module, "studio_now", lambda: NOW)
    monkeypatch.setattr(get_settings(), "chat_enabled", True)
    # Roomy limits, so only the tests about limits reach them.
    monkeypatch.setattr(auth_api, "login_limiter", RateLimiter(100, 100))
    monkeypatch.setattr(chat_api, "limiter", RateLimiter(100, 100))
    monkeypatch.setattr(public_bookings, "limiter", RateLimiter(100, 100))
    app = create_app(run_lifespan=False)

    def _db():
        s = app_db.session_factory()()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _db
    return TestClient(app)


@pytest.fixture
def owner(client) -> TestClient:
    """The same client, logged in as the owner."""
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": PASSWORD}, headers=SAME_SITE)
    assert res.status_code == 200, res.text
    client.headers.update(SAME_SITE)
    return client
