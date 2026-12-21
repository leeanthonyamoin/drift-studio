import json
from datetime import date

import pytest

from app.assistant.tools import ToolContext, run_tool
from app.manage import announcements, faqs
from app.manage.errors import InvalidInput
from tests.conftest import NOW


def tool(db, name, args):
    return json.loads(run_tool(ToolContext(db=db, conversation_id=None, now=NOW), name, args)[0])


def test_faq_lifecycle(db):
    row = faqs.create(db, faqs.FaqInput("Do you have lockers?", ""))
    assert row.id == "do-you-have-lockers" and not row.verified
    assert tool(db, "get_faq", {"query": "lockers"})["unknown"][0]["question"] == "Do you have lockers?"
    faqs.update(db, row.id, faqs.FaqInput("Do you have lockers?", "Yes, free lockers by the entrance."))
    assert tool(db, "get_faq", {"query": "lockers"})["answers"][0]["answer"].startswith("Yes, free lockers")
    assert faqs.create(db, faqs.FaqInput("Do you have lockers?", "x")).id == "do-you-have-lockers-2"
    faqs.remove(db, row.id)
    with pytest.raises(InvalidInput):
        faqs.update(db, row.id, faqs.FaqInput("q", "a"))
    with pytest.raises(InvalidInput):
        faqs.create(db, faqs.FaqInput("  ", "a"))


def test_announcements_follow_their_dates(db):
    announcements.create(db, announcements.AnnouncementInput("Closed Jan 1 for New Year.", "2026-12-20", "2027-01-01"))
    announcements.create(db, announcements.AnnouncementInput("New heels workshop in February.", "2027-01-15"))
    assert [a.message for a in announcements.active(db, date(2026, 12, 21))] == ["Closed Jan 1 for New Year."]
    assert [a.message for a in announcements.active(db, date(2027, 1, 20))] == ["New heels workshop in February."]
    assert tool(db, "get_announcements", {})["announcements"] == [{"message": "Closed Jan 1 for New Year.", "until": "2027-01-01"}]
    with pytest.raises(InvalidInput):
        announcements.create(db, announcements.AnnouncementInput("x", "2027-01-05", "2027-01-01"))


def test_booked_times_tool(db):
    from app.manage import bookings

    bookings.create(db, bookings.BookingInput("hall-a", "2026-12-26", "14:00", "17:00", "Secret Client"))
    out = tool(db, "get_booked_times", {"date": "2026-12-26"})
    assert out["booked"][0]["from"] == "14:00" and "Secret Client" not in json.dumps(out)
    assert "Never say a time is free" in out["note"]
    assert "error" in tool(db, "get_booked_times", {"date": "next week"})
