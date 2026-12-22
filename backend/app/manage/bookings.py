"""Booking schedule: confirmed Rentals of a Space, and turning a Rental Inquiry into one.

The assistant only ever learns which times are *taken*. A time with no
booking is not "free": the owner may not have entered everything yet.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.manage import parsing
from app.manage.errors import InvalidInput
from app.models import Booking, Lead, Space


@dataclass
class BookingInput:
    space_id: str
    booking_date: str
    start_time: str
    end_time: str
    booked_for: str
    purpose: str | None = None
    note: str | None = None


def _hhmm(t: time) -> str:
    return t.strftime("%H:%M")


def _same_room(db: Session, space_id: str) -> list[str]:
    """One room is stored once per use (rehearsals, workshops...), each with its own rate.
    They are the same floor, so a booking for any use takes the whole room."""
    space = db.get(Space, space_id)
    if space is None:
        return [space_id]
    return list(db.scalars(select(Space.id).where(Space.venue_id == space.venue_id, Space.name == space.name)))


def overlapping(db: Session, space_id: str, on: date, start: time, end: time, ignore_id: int | None = None) -> list[Booking]:
    rows = db.scalars(select(Booking).where(Booking.space_id.in_(_same_room(db, space_id)), Booking.booking_date == on)).all()
    return [
        b for b in rows
        if b.id != ignore_id and b.start_time < _hhmm(end) and _hhmm(start) < b.end_time
    ]


def create(db: Session, data: BookingInput, lead_id: int | None = None) -> Booking:
    space = db.get(Space, (data.space_id or "").strip())
    if space is None:
        raise InvalidInput("Pick a space to book.")
    on = parsing.day(data.booking_date, "Date")
    start = parsing.clock(data.start_time, "Start time")
    end = parsing.clock(data.end_time, "End time")
    if end <= start:
        raise InvalidInput("End time must be after the start time (bookings can't run past midnight).")
    clash = overlapping(db, space.id, on, start, end)
    if clash:
        b = clash[0]
        raise InvalidInput(f"{space.name} is already booked {b.start_time}–{b.end_time} on {on:%a, %b} {on.day} for {b.booked_for}.")
    booking = Booking(
        space_id=space.id,
        booking_date=on,
        start_time=_hhmm(start),
        end_time=_hhmm(end),
        booked_for=parsing.text(data.booked_for, "Booked for", required=True, limit=150),
        purpose=parsing.text(data.purpose, "Purpose", limit=200),
        note=parsing.text(data.note, "Note", limit=1000),
        lead_id=lead_id,
    )
    db.add(booking)
    db.commit()
    return booking


def remove(db: Session, booking_id: int) -> None:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise InvalidInput("That booking no longer exists.")
    lead = db.get(Lead, booking.lead_id) if booking.lead_id else None
    if lead is not None and lead.status == "booked":
        lead.status = "contacted"
    db.delete(booking)
    db.commit()


def schedule(db: Session, start: date, days: int = 60) -> list[Booking]:
    q = (
        select(Booking)
        .where(Booking.booking_date >= start, Booking.booking_date < start + timedelta(days=days))
        .order_by(Booking.booking_date, Booking.start_time, Booking.space_id)
    )
    return list(db.scalars(q))


def booked_times(db: Session, on: date, space_id: str | None = None) -> list[dict[str, str]]:
    """What the assistant may say: which Space is taken when. Never who booked it."""
    q = select(Booking).where(Booking.booking_date == on).order_by(Booking.start_time)
    if space_id:
        q = q.where(Booking.space_id.in_(_same_room(db, space_id)))
    names = {s.id: s.name for s in db.scalars(select(Space))}
    return [{"space_id": b.space_id, "space": names.get(b.space_id, b.space_id), "from": b.start_time, "to": b.end_time} for b in db.scalars(q)]


def from_inquiry(db: Session, lead_id: int, space_id: str | None = None) -> Booking:
    """Confirm a Rental Inquiry: book its date and time and mark the Lead as booked."""
    lead = db.get(Lead, lead_id)
    if lead is None or not lead.rental_date or not lead.start_time or not lead.duration_hours:
        raise InvalidInput("That request has no date, start time and duration to book.")
    if lead.status == "booked":
        raise InvalidInput("That request is already booked.")
    start = datetime.combine(lead.rental_date, parsing.clock(lead.start_time, "Start time"))
    end = start + timedelta(hours=lead.duration_hours)
    if end.date() != start.date():
        raise InvalidInput("That request runs past midnight; add it by hand as two bookings.")
    booking = create(
        db,
        BookingInput(
            space_id=space_id or lead.space_id or "",
            booking_date=lead.rental_date.isoformat(),
            start_time=_hhmm(start.time()),
            end_time=_hhmm(end.time()),
            booked_for=lead.name or lead.contact or "Rental request",
            purpose=lead.purpose,
            note=f"From rental request #{lead.id} ({lead.pax} pax). Contact: {lead.contact or 'none'}",
        ),
        lead_id=lead.id,
    )
    lead.status = "booked"
    db.commit()
    return booking
