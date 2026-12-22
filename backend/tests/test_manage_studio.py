import json
from datetime import date

import pytest

from app.chat.tools import ToolContext, run_tool
from app.manage import bookings, studio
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
    studio.update_room(db, "dance-hall", studio.RoomInput("Dance Hall", "120", "40", True, {"dance-hall": "1,000"}))
    assert tool(db, "estimate_rental_cost", {"space_id": "dance-hall", "hours": 2})["estimated_total_php"] == 2000
    # One room, four uses: capacity is shared, the other rates stay as they were.
    assert db.get(Space, "dance-hall-workshop").capacity_pax == 40
    assert db.get(Space, "dance-hall-workshop").rate_php_per_hour == 999


def test_the_dance_hall_is_one_room_with_four_rates(drift_like):
    rooms = studio.rooms(drift_like)
    assert [[s.label for s in r] for r in rooms] == [["Rehearsals", "Workshops", "Photo and video shoots", "Dance events"]]
    with pytest.raises(InvalidInput, match="belong"):
        studio.update_room(drift_like, "dance-hall", studio.RoomInput("Dance Hall", "", "", False, {"other": "1"}))


def test_one_use_of_a_room_blocks_the_others(drift_like):
    def book(space_id):
        return bookings.create(drift_like, bookings.BookingInput(space_id, "2026-12-26", "14:00", "16:00", "Ana"))

    book("dance-hall")
    with pytest.raises(InvalidInput, match="already booked"):
        book("dance-hall-workshop")
    assert bookings.booked_times(drift_like, date(2026, 12, 26), "dance-hall-event")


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
