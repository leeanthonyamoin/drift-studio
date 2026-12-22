"""Booking schedule: confirmed bookings, and turning a rental request into one."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, studio_now
from app.api.owner._base import OWNER, OwnerIn
from app.manage import bookings, studio
from app.models import Booking

router = APIRouter(prefix="/bookings", dependencies=OWNER, tags=["owner: bookings"])


class BookingIn(OwnerIn):
    space_id: str
    booking_date: str  # YYYY-MM-DD
    start_time: str
    end_time: str
    booked_for: str
    purpose: str | None = None
    note: str | None = None


class FromRequestIn(OwnerIn):
    space_id: str | None = None  # only needed when the request didn't name a Space


class BookingOut(BaseModel):
    id: int
    space_id: str
    booking_date: date
    start_time: str
    end_time: str
    booked_for: str
    purpose: str | None
    note: str | None
    lead_id: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SpaceOption(BaseModel):
    """One room. `space_ids` are all its uses; `id` is the one new bookings are saved under."""

    id: str
    name: str
    space_ids: list[str]


class BookingScheduleOut(BaseModel):
    bookings: list[BookingOut]
    spaces: list[SpaceOption]


@router.get("", response_model=BookingScheduleOut)
def schedule(db: Session = Depends(get_db)) -> BookingScheduleOut:
    """The next 60 days of bookings, and the Spaces a booking can be for."""
    return BookingScheduleOut(
        bookings=[BookingOut.model_validate(b) for b in bookings.schedule(db, studio_now().date())],
        spaces=[SpaceOption(id=r[0].id, name=r[0].name, space_ids=[s.id for s in r]) for r in studio.rooms(db)],
    )


@router.post("", response_model=BookingOut, status_code=201)
def add(body: BookingIn, db: Session = Depends(get_db)) -> Booking:
    return bookings.create(
        db,
        bookings.BookingInput(body.space_id, body.booking_date, body.start_time, body.end_time, body.booked_for, body.purpose, body.note),
    )


@router.delete("/{booking_id}", status_code=204)
def delete(booking_id: int, db: Session = Depends(get_db)) -> Response:
    bookings.remove(db, booking_id)
    return Response(status_code=204)


@router.post("/from-request/{lead_id}", response_model=BookingOut, status_code=201)
def book_request(lead_id: int, body: FromRequestIn, db: Session = Depends(get_db)) -> Booking:
    """Book a Rental Inquiry's date and time and mark the Lead as booked."""
    return bookings.from_inquiry(db, lead_id, body.space_id or None)
