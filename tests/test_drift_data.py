"""The real Drift Studio facts in data/studio.json seed cleanly and never leak unconfirmed values."""

import json

import pytest
from sqlalchemy import select

from app import db as app_db
from app.assistant.tools import ToolContext, run_tool
from app.facts import queries
from app.facts.seed import load_studio_json, seed
from app.models import StudioClass
from tests.conftest import NOW


@pytest.fixture
def drift_db(engine):
    session = app_db.session_factory()()
    seed(session, load_studio_json())
    yield session
    session.close()


def call(db, name, args):
    out, is_error = run_tool(ToolContext(db=db, conversation_id=None, now=NOW), name, args)
    return out, is_error


READ_ONLY_CALLS = [("get_studio_info", {"topic": t}) for t in queries.STUDIO_TOPICS] + [
    ("search_classes", {}),
    ("get_camps", {}),
    ("get_rental_info", {}),
    ("get_rental_policies", {}),
    ("get_faq", {"query": "open offer book rent parking refund payment dress beginners food"}),
]


@pytest.mark.parametrize("name, args", READ_ONLY_CALLS)
def test_drift_tools_never_leak_todo(drift_db, name, args):
    out, is_error = call(drift_db, name, args)
    assert not is_error, out
    assert "TODO_VERIFY" not in out


def test_drift_about_lists_offerings(drift_db):
    out = json.loads(call(drift_db, "get_studio_info", {"topic": "about"})[0])
    assert out["facts"]["name"] == "Drift Studio"
    assert "Zumba" in out["facts"]["offerings"]


@pytest.mark.parametrize("name, args", READ_ONLY_CALLS)
def test_drift_tools_never_say_closed_or_demo(drift_db, name, args):
    out = call(drift_db, name, args)[0].lower()
    assert "closed" not in out and "no longer" not in out and "demo" not in out


def test_prompt_and_handoff_never_say_closed_or_demo():
    from app.assistant.handoff import DEMO_NOTICE
    from app.assistant.prompts import SYSTEM_PROMPT

    for text in (SYSTEM_PROMPT.lower(), DEMO_NOTICE.lower()):
        assert "closed" not in text and "demo" not in text


def test_drift_unknowns_hand_off(drift_db):
    out = json.loads(call(drift_db, "get_studio_info", {"topic": "location"})[0])
    assert out["facts"]["address"].startswith("Blk 7 Lot 12 Manila East Homes")
    assert "parking" in out["unknown"]


def test_drift_contact_channels(drift_db):
    from app.assistant.handoff import contact_channels

    values = {c["channel"]: c["value"] for c in contact_channels(drift_db, "complaint")}
    assert values["Phone / text"] == "0900 123 4567"
    assert values["Email"] == "driftstudioph@gmail.com"
    assert values["Instagram"].endswith("/driftstudioph")


def test_drift_catalog_loads_without_register_links(drift_db):
    from pathlib import Path

    from app.sync.shopify import load_catalog_file

    run = load_catalog_file(drift_db, Path(__file__).resolve().parents[1] / "data" / "products.json")
    assert run.ok and run.unparsed == 0 and run.parsed > 0
    first = drift_db.scalars(select(StudioClass)).first()
    assert first.product_url == ""


def test_drift_rental_rate_is_unknown_not_guessed(drift_db):
    venue = json.loads(call(drift_db, "get_rental_info", {})[0])["venues"][0]
    assert venue["spaces"][0]["size_sqm"] == 120
    assert {"Dance Hall rate_php_per_hour", "Dance Hall capacity_pax"} <= set(venue["unknown"])
    out = json.loads(call(drift_db, "estimate_rental_cost", {"space_id": "dance-hall", "hours": 2})[0])
    assert out["unknown"] == ["rate"]
