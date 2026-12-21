import json

import pytest

from app.assistant.tools import ToolContext, run_tool
from app.manage import studio
from app.manage.errors import InvalidInput
from app.models import Space, StudioFact, Venue
from tests.conftest import NOW


def tool(db, name, args):
    return json.loads(run_tool(ToolContext(db=db, conversation_id=None, now=NOW), name, args)[0])


def test_fields_group_facts_and_hide_unverified_values(db):
    sections = studio.fields(db)
    location = {f.key: f for f in sections["location"]}
    assert location["location.address"].text.startswith("Unit 5")
    assert location["location.parking"].text == ""
    assert {f.key: f for f in sections["contact"]}["contact.social"].is_json


def test_filling_a_fact_lets_the_assistant_say_it(db):
    assert "parking" in tool(db, "get_studio_info", {"topic": "location"})["unknown"]
    studio.update_facts(db, {"location.parking": "Free parking in front of the building."})
    out = tool(db, "get_studio_info", {"topic": "location"})
    assert out["facts"]["parking"].startswith("Free parking") and "parking" not in out["unknown"]


def test_clearing_a_fact_makes_it_unknown_again(db):
    studio.update_facts(db, {"location.address": "  "})
    assert db.get(StudioFact, "location.address").verified is False
    assert "address" in tool(db, "get_studio_info", {"topic": "location"})["unknown"]


def test_json_facts_must_be_valid(db):
    with pytest.raises(InvalidInput, match="valid JSON"):
        studio.update_facts(db, {"contact.social": "{instagram: nope"})
    studio.update_facts(db, {"contact.social": '{"instagram": "https://www.instagram.com/new"}'})
    assert db.get(StudioFact, "contact.social").value == {"instagram": "https://www.instagram.com/new"}


def test_unknown_or_rental_keys_are_refused(db):
    with pytest.raises(InvalidInput):
        studio.update_facts(db, {"rental.payment_methods": "Cash"})


def test_changing_a_space_rate_changes_estimates(drift_like):
    db = drift_like
    assert tool(db, "estimate_rental_cost", {"space_id": "dance-hall", "hours": 2})["estimated_total_php"] == 1298
    studio.update_space(db, "dance-hall", studio.SpaceInput("Dance Hall", "120", "1,000", "40"))
    assert tool(db, "estimate_rental_cost", {"space_id": "dance-hall", "hours": 2})["estimated_total_php"] == 2000
    assert db.get(Space, "dance-hall").capacity_pax == 40


def test_venue_rules_and_tracked_unknowns(drift_like):
    db = drift_like
    studio.update_venue(db, "drift-studio", studio.VenueInput("Blk 7 Lot 12", "9:00 AM", "22:00", "every day", "1.5", "8", ""))
    v = db.get(Venue, "drift-studio")
    assert (v.open_time, v.close_time, v.min_booking_hours, v.min_notice_hours) == ("09:00", "22:00", 1.5, 8)
    assert "address" not in v.unknown and "booking_url" in v.unknown
    with pytest.raises(InvalidInput):
        studio.update_venue(db, "drift-studio", studio.VenueInput("", "late", "", "", "", "", ""))


@pytest.fixture
def drift_like(engine):
    from app import db as app_db
    from app.facts.seed import load_studio_json, seed

    session = app_db.session_factory()()
    seed(session, load_studio_json())
    yield session
    session.close()
