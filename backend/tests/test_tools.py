"""Tool functions: they return only Facts, and say what isn't known."""

import json
from datetime import datetime

import pytest

from app.chat.tools import TOOL_NAMES, ToolContext, run_tool
from app.facts import queries
from tests.conftest import NOW


def call(db, name, args, now=NOW):
    out, is_error = run_tool(ToolContext(db=db, conversation_id=None, now=now), name, args)
    return json.loads(out), is_error


# --- Never leak unverified data -------------------------------------------


READ_ONLY_CALLS = [
    ("get_studio_info", {"topic": t}) for t in queries.STUDIO_TOPICS
] + [
    ("search_classes", {}),
    ("get_camps", {}),
    ("get_rental_info", {}),
    ("get_rental_policies", {}),
    ("get_faq", {"query": "parking refund payment dress beginners food"}),
    ("get_booked_times", {"date": "2026-12-26"}),
    ("get_announcements", {}),
]


@pytest.mark.parametrize("name, args", READ_ONLY_CALLS)
def test_no_tool_output_contains_unverified_values(synced_db, name, args):
    out, _ = run_tool(ToolContext(db=synced_db, conversation_id=None, now=NOW), name, args)
    assert "TODO_VERIFY" not in out
    # Camp installment amounts are unverified: they must never reach the model.
    assert "1990" not in out and "1490" not in out and "1690" not in out


# The assistant (assistant/) defines these tools; both sides must agree on the names.
ASSISTANT_TOOLS = (
    "get_studio_info", "search_classes", "get_camps", "get_rental_info", "estimate_rental_cost",
    "get_rental_policies", "get_faq", "save_rental_inquiry", "handoff_to_staff", "get_booked_times",
    "get_announcements", "book_class",
)


def test_backend_runs_every_assistant_tool():
    assert sorted(TOOL_NAMES) == sorted(ASSISTANT_TOOLS)


def test_unknown_tool_is_an_error(db):
    out, is_error = call(db, "book_now", {})
    assert is_error and "unknown tool" in out["error"]


# --- Studio info -------------------------------------------------------------


def test_location_known_and_unknown(db):
    out, _ = call(db, "get_studio_info", {"topic": "location"})
    assert out["facts"]["address"].startswith("Unit 5, Sample Arcade")
    assert {"map_url", "parking"} <= set(out["unknown"])


def test_contact_has_viber_but_email_unknown(db):
    out, _ = call(db, "get_studio_info", {"topic": "contact"})
    assert out["facts"]["viber"]["number"] == "0900 000 0101"
    assert "email" in out["unknown"]


# --- Classes -----------------------------------------------------------------


def test_classes_this_week(synced_db):
    out, _ = call(synced_db, "search_classes", {"date_from": "2026-12-21", "date_to": "2026-12-27"})
    first = out["classes"][0]
    assert first["date"] == "2026-12-21" and first["time"] == "7:00 PM"
    assert first["coaches"] == ["MAVI"] and first["style"] == "ZUMBA" and first["price_php"] == 200
    assert first["register_url"] == "https://shop.example/products/mavi"
    assert out["price_range_php"] == {"min": 200, "max": 600}
    assert "spots_left" in out["unknown"] and first["spots_left"] is None  # a store schedule has no capacity
    assert out["as_of"]


def test_classes_exclude_the_past(synced_db):
    late = datetime(2026, 12, 21, 19, 30)  # after MAVI's 7:00 PM Zumba
    out, _ = call(synced_db, "search_classes", {"date_from": "2026-12-21", "date_to": "2026-12-21"}, now=late)
    assert [c["time"] for c in out["classes"]] == ["8:15 PM"]


def test_classes_filter_by_coach_and_style(synced_db):
    out, _ = call(synced_db, "search_classes", {"date_from": "2026-12-21", "date_to": "2026-12-31", "coach": "zandro"})
    assert out["count"] == 3 and all("ZANDRO" in c["coaches"] for c in out["classes"])
    out, _ = call(synced_db, "search_classes", {"date_from": "2026-12-21", "date_to": "2026-12-31", "style": "kpop"})
    assert out["count"] >= 1 and all("KPOP" in c["style"] for c in out["classes"])


def test_classes_before_any_sync_are_unknown(db):
    out, _ = call(db, "search_classes", {})
    assert out["classes"] == [] and "class_schedule" in out["unknown"]


def test_classes_bad_dates(db):
    out, is_error = call(db, "search_classes", {"date_from": "next saturday"})
    assert is_error


def test_classes_range_is_capped(synced_db):
    out, _ = call(synced_db, "search_classes", {"date_from": "2026-12-01", "date_to": "2027-06-01"})
    assert out["range"]["to"] == "2027-01-01"


# --- Camps -------------------------------------------------------------------


def test_past_camp_is_ended_with_prices_unknown(db):
    out, _ = call(db, "get_camps", {})
    camp = out["camps"][0]
    assert camp["name"] == "OFFBEAT" and camp["status"] == "ended"
    assert camp["dates"]["year_inferred"] is True
    assert "camp_prices" in camp["unknown"]
    assert "next_camp" in out["unknown"]
    assert len(camp["classes"]) == 6
    assert camp["classes"][0]["coaches"] == ["Nikko", "Soleil"] and camp["classes"][0]["collab"]


# --- Rentals -----------------------------------------------------------------


def test_rental_info_and_pax_fit(db):
    out, _ = call(db, "get_rental_info", {"venue_id": "drift-main", "pax": 40})
    venue = out["venues"][0]
    assert venue["minimum_notice_hours"] == 8
    assert venue["spaces_that_fit"] == ["hall-a", "the-stage"]
    assert "availability" in venue["unknown"]
    a = next(s for s in venue["spaces"] if s["space_id"] == "hall-a")
    assert a["rate_php_per_hour"] == 1200 and a["capacity_is"] == "approximate"


def test_annex_address_unknown(db):
    out, _ = call(db, "get_rental_info", {"venue_id": "drift-annex"})
    assert "address" in out["venues"][0]["unknown"]
    assert out["venues"][0]["spaces"][0]["capacity_is"] == "maximum"


@pytest.mark.parametrize("space, hours, total", [("annex-room", 1.5, 675), ("hall-a", 2, 2400), ("the-stage", 3.5, 5600)])
def test_estimate_rental_cost(db, space, hours, total):
    out, _ = call(db, "estimate_rental_cost", {"space_id": space, "hours": hours})
    assert out["estimated_total_php"] == total


def test_estimate_respects_minimum_and_half_hours(db):
    assert call(db, "estimate_rental_cost", {"space_id": "hall-b", "hours": 1})[1]
    assert call(db, "estimate_rental_cost", {"space_id": "hall-b", "hours": 2.25})[1]
    assert call(db, "estimate_rental_cost", {"space_id": "nope", "hours": 2})[1]


def test_rental_policies(db):
    out, _ = call(db, "get_rental_policies", {"topic": "cancellation"})
    assert out["policies"]["cancellation"][0] == "7+ days before: No charge"
    out, _ = call(db, "get_rental_policies", {})
    assert "payment_methods" in out["unknown"]


# --- FAQ ---------------------------------------------------------------------


def test_faq_known_and_unknown(db):
    out, _ = call(db, "get_faq", {"query": "can we bring food"})
    assert out["answers"][0]["answer"].startswith("Water only")
    out, _ = call(db, "get_faq", {"query": "is there parking"})
    assert out["answers"] == [] and out["unknown"][0]["question"] == "Is there parking?"
