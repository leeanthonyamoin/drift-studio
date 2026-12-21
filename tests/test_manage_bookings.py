from datetime import date

import pytest

from app.assistant.handoff import save_rental_inquiry
from app.manage import bookings
from app.manage.errors import InvalidInput
from app.models import Lead
from tests.conftest import NOW


def booking(**kw):
    base = {"space_id": "hall-a", "booking_date": "2026-12-26", "start_time": "14:00", "end_time": "17:00", "booked_for": "Ana's debut"}
    base.update(kw)
    return bookings.BookingInput(**base)


def test_overlaps_are_refused_but_back_to_back_is_fine(db):
    bookings.create(db, booking())
    with pytest.raises(InvalidInput, match="already booked 14:00–17:00"):
        bookings.create(db, booking(start_time="16:00", end_time="18:00"))
    bookings.create(db, booking(start_time="17:00", end_time="19:00"))
    bookings.create(db, booking(space_id="hall-b", start_time="15:00", end_time="16:00"))


@pytest.mark.parametrize("bad", [{"space_id": "ballroom"}, {"end_time": "13:00"}, {"booked_for": ""}, {"booking_date": "Saturday"}])
def test_invalid_bookings(db, bad):
    with pytest.raises(InvalidInput):
        bookings.create(db, booking(**bad))


def test_booked_times_never_reveal_who(db):
    bookings.create(db, booking(note="VIP, call 0900 000 0000"))
    slots = bookings.booked_times(db, date(2026, 12, 26))
    assert slots == [{"space_id": "hall-a", "space": "Hall A", "from": "14:00", "to": "17:00"}]


def _inquiry(db):
    save_rental_inquiry(db, None, NOW, {"date": "2026-12-26", "start_time": "18:00", "duration_hours": 2, "pax": 12,
                                        "purpose": "dance_rehearsal", "space_id": "hall-b", "name": "Ben", "contact": "@ben"})
    return db.query(Lead).one()


def test_book_a_rental_request(db):
    lead = _inquiry(db)
    b = bookings.from_inquiry(db, lead.id)
    assert (b.space_id, b.start_time, b.end_time, b.booked_for, b.lead_id) == ("hall-b", "18:00", "20:00", "Ben", lead.id)
    assert db.get(Lead, lead.id).status == "booked"
    with pytest.raises(InvalidInput, match="already booked"):
        bookings.from_inquiry(db, lead.id)
    bookings.remove(db, b.id)
    assert db.get(Lead, lead.id).status == "contacted"


def test_inquiry_over_a_booking_gets_a_warning(db):
    bookings.create(db, booking(space_id="hall-b", start_time="19:00", end_time="21:00"))
    out = save_rental_inquiry(db, None, NOW, {"date": "2026-12-26", "start_time": "18:00", "duration_hours": 2, "pax": 12,
                                              "purpose": "dance_rehearsal", "space_id": "hall-b", "name": "Ben", "contact": "@ben"})
    assert any("already booked" in w for w in out["warnings"])
