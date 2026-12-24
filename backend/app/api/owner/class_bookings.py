"""Who has booked which class. The owner can add a booking (a phone call) or cancel one."""

from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, studio_now
from app.api.owner._base import OWNER, OwnerIn
from app.manage import class_bookings, classes
from app.models import ClassBooking, StudioClass

router = APIRouter(prefix="/class-bookings", dependencies=OWNER, tags=["owner: class bookings"])


class OwnerClassBookingIn(OwnerIn):
    class_id: int
    name: str
    contact: str
    spots: str = "1"


class OwnerClassBookingOut(BaseModel):
    id: int
    class_id: int
    starts_at: datetime
    style: str | None
    coach_raw: str
    name: str
    contact: str
    spots: int
    source: str  # web | chat | owner
    created_at: datetime

    @classmethod
    def of(cls, b: ClassBooking, c: StudioClass) -> "OwnerClassBookingOut":
        return cls(
            id=b.id, class_id=b.class_id, starts_at=c.starts_at, style=c.style, coach_raw=c.coach_raw,
            name=b.name, contact=b.contact, spots=b.spots, source=b.source, created_at=b.created_at,
        )


@router.get("", response_model=list[OwnerClassBookingOut])
def list_class_bookings(db: Session = Depends(get_db)) -> list[OwnerClassBookingOut]:
    return [OwnerClassBookingOut.of(b, c) for b, c in class_bookings.upcoming(db, studio_now().date())]


@router.post("", response_model=OwnerClassBookingOut, status_code=201)
def add_class_booking(body: OwnerClassBookingIn, db: Session = Depends(get_db)) -> OwnerClassBookingOut:
    booking = class_bookings.create(db, body.class_id, body.name, body.contact, body.spots, studio_now(), source="owner")
    return OwnerClassBookingOut.of(booking, classes.get(db, body.class_id))


@router.delete("/{booking_id}", status_code=204)
def cancel_class_booking(booking_id: int, db: Session = Depends(get_db)) -> Response:
    class_bookings.remove(db, booking_id)
    return Response(status_code=204)
