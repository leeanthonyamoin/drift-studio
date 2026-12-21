import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import db as app_db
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


# --- A fake OpenAI Chat Completions client --------------------------------


def _usage() -> SimpleNamespace:
    return SimpleNamespace(prompt_tokens=10, completion_tokens=5)


def text_response(text: str | None, finish_reason: str = "stop", refusal: str | None = None) -> SimpleNamespace:
    message = SimpleNamespace(role="assistant", content=text, refusal=refusal, tool_calls=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish_reason)], usage=_usage())


def tool_response(*calls: tuple[str, Any]) -> SimpleNamespace:
    tool_calls = [
        SimpleNamespace(
            id=f"call_{i}",
            type="function",
            function=SimpleNamespace(name=name, arguments=args if isinstance(args, str) else json.dumps(args)),
        )
        for i, (name, args) in enumerate(calls)
    ]
    message = SimpleNamespace(role="assistant", content=None, refusal=None, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="tool_calls")], usage=_usage())


class FakeCompletions:
    def __init__(self, responses: list[Any]):
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        # Deep-copy what was sent, the way the API would see it.
        self.calls.append(json.loads(json.dumps(kwargs, default=str)))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
