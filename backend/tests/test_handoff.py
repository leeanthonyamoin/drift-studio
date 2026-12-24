"""Handoff and rental-inquiry logic: what becomes which kind of Lead."""

from datetime import date, datetime

import pytest
from sqlalchemy import select

from app.chat.handoff import DEMO_NOTICE, handoff_to_staff, save_rental_inquiry
from app.models import Lead
from tests.conftest import NOW


def rental(**overrides):
    args = {
        "date": "2026-12-26",
        "start_time": "14:00",
        "duration_hours": 2,
        "pax": 12,
        "purpose": "dance_rehearsal",
        "space_id": "annex-room",
        "name": "Ana",
        "contact": "0900 000 0000",
    }
    args.update(overrides)
    return args


def leads(db):
    return db.scalars(select(Lead)).all()


# --- Handoff -----------------------------------------------------------------


@pytest.mark.parametrize("reason", ["payment", "complaint", "refund", "special_request", "event", "unclear"])
def test_handoff_saves_a_lead(db, reason):
    out = handoff_to_staff(db, None, {"reason": reason, "question": "Paid twice for a class", "name": "Ben", "contact": "@ben"})
    assert out["saved"] and out["demo_notice"] == DEMO_NOTICE
    [lead] = leads(db)
    assert lead.kind == "handoff" and lead.handoff_reason == reason
    assert (lead.name, lead.contact, lead.question) == ("Ben", "@ben", "Paid twice for a class")


def test_handoff_without_contact_is_still_logged(db):
    handoff_to_staff(db, None, {"reason": "refund", "question": "Refund for a missed class?", "contact_declined": True})
    [lead] = leads(db)
    assert lead.name is None and lead.contact is None


def test_handoff_without_asking_for_contact_is_refused(db):
    out = handoff_to_staff(db, None, {"reason": "event", "question": "Birthday party"})
    assert out["error"] == "ask_for_contact_first" and "name" in out["instruction"]
    assert leads(db) == []


def test_contact_declined_must_be_explicitly_true(db):
    out = handoff_to_staff(db, None, {"reason": "refund", "question": "Refund?", "contact_declined": "yes"})
    assert out["error"] == "ask_for_contact_first" and leads(db) == []


def test_contact_alone_is_enough(db):
    out = handoff_to_staff(db, None, {"reason": "complaint", "question": "Late class", "contact": "0900 000 0000"})
    assert out["saved"] and leads(db)[0].name is None


def test_unknown_reason_becomes_unclear(db):
    handoff_to_staff(db, None, {"reason": "vip", "question": "?", "contact_declined": True})
    assert leads(db)[0].handoff_reason == "unclear"


def test_repeat_handoff_in_a_conversation_updates_the_lead(db):
    from app.chat.service import new_conversation

    conv = new_conversation(db)
    handoff_to_staff(db, conv.id, {"reason": "payment", "question": "Paid, no confirmation", "contact_declined": True})
    handoff_to_staff(db, conv.id, {"reason": "payment", "question": "Paid, no confirmation (no contact)", "contact": "@me"})
    handoff_to_staff(db, conv.id, {"reason": "complaint", "question": "Also a complaint", "contact_declined": True})
    payment = [l for l in leads(db) if l.handoff_reason == "payment"]
    assert len(payment) == 1 and payment[0].contact == "@me" and "no contact" in payment[0].question
    assert len(leads(db)) == 2


def test_handoff_needs_a_question(db):
    out = handoff_to_staff(db, None, {"reason": "payment", "question": "  "})
    assert "error" in out and leads(db) == []


def test_handoff_gives_contact_channels(db):
    out = handoff_to_staff(db, None, {"reason": "event", "question": "Birthday party", "contact": "@ana"})
    assert out["contact_channels"][0]["channel"] == "Viber"
    out = handoff_to_staff(db, None, {"reason": "complaint", "question": "Late class", "contact": "@ana"})
    assert out["contact_channels"][0]["channel"] == "Instagram"


# --- Rental inquiries --------------------------------------------------------


def test_rental_inquiry_is_saved_not_booked(db):
    out = save_rental_inquiry(db, None, NOW, rental())
    assert out["kind"] == "rental_inquiry" and out["confirmed_booking"] is False
    assert out["booking_url"].endswith("/pages/annex-rent")
    [lead] = leads(db)
    assert lead.kind == "rental_inquiry" and lead.handoff_reason is None
    assert (lead.rental_date, lead.start_time, lead.duration_hours, lead.pax) == (date(2026, 12, 26), "14:00", 2, 12)


def test_event_becomes_handoff(db):
    out = save_rental_inquiry(db, None, NOW, rental(purpose="event", purpose_detail="debut party"))
    assert out["kind"] == "handoff" and out["handoff_reason"] == "event"
    assert out["contact_channels"][0] == {"channel": "Viber", "value": "0900 000 0101", "for": "events and short-notice rentals"}
    assert leads(db)[0].purpose == "event: debut party"


def test_other_purpose_is_treated_as_event(db):
    out = save_rental_inquiry(db, None, NOW, rental(purpose="other"))
    assert out["handoff_reason"] == "event"


def test_short_notice_becomes_handoff(db):
    # 7 hours from now, inside the 8-hour notice rule.
    out = save_rental_inquiry(db, None, NOW, rental(date="2026-12-21", start_time="17:00"))
    assert out["kind"] == "handoff" and out["handoff_reason"] == "short_notice"


def test_just_outside_notice_is_fine(db):
    out = save_rental_inquiry(db, None, NOW, rental(date="2026-12-21", start_time="18:00"))
    assert out["kind"] == "rental_inquiry"


def test_twelve_hour_time_is_accepted(db):
    out = save_rental_inquiry(db, None, NOW, rental(start_time="6:30 PM"))
    assert out["saved"] and leads(db)[0].start_time == "18:30"


@pytest.mark.parametrize(
    "overrides, error",
    [
        ({"name": ""}, "missing"),
        ({"contact": None}, "missing"),
        ({"date": "Saturday"}, "date"),
        ({"start_time": "afternoon"}, "start_time"),
        ({"date": "2026-12-20"}, "passed"),
        ({"pax": "a lot"}, "pax"),
        ({"pax": float("inf")}, "pax"),
        ({"pax": 10**12}, "pax"),
        ({"duration_hours": float("inf")}, "duration_hours"),
        ({"duration_hours": float("nan")}, "duration_hours"),
        ({"duration_hours": 1e12}, "duration_hours"),
        ({"space_id": "ballroom"}, "space_id"),
    ],
)
def test_invalid_inquiries_are_not_saved(db, overrides, error):
    out = save_rental_inquiry(db, None, NOW, rental(**overrides))
    assert error in str(out) and leads(db) == []


def test_capacity_and_minimum_warnings(db):
    out = save_rental_inquiry(db, None, NOW, rental(pax=30, duration_hours=1))
    assert any("up to 18 pax" in w for w in out["warnings"])
    assert any("minimum booking" in w for w in out["warnings"])
