"""Visitors book spots in a class: POST /api/v1/public/classes/{id}/bookings. Rate limited."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, studio_now
from app.config import get_settings
from app.manage import class_bookings
from app.models import StudioClass
from app.ratelimit import RateLimiter, client_ip

router = APIRouter(prefix="/public", tags=["public"])
limiter = RateLimiter(get_settings().booking_attempts_per_minute, get_settings().rate_limit_per_day, "booking")


class ClassBookingIn(BaseModel):
    name: str
    contact: str
    spots: int = 1
    # A field people never see. Bots that fill in every field give themselves away.
    leave_empty: str = Field(default="", description="Must stay empty")


class ClassBookingOut(BaseModel):
    reference: int
    starts_at: datetime
    spots: int
    spots_left: int


@router.post("/classes/{class_id}/bookings", response_model=ClassBookingOut, status_code=201)
def book_class(class_id: int, body: ClassBookingIn, request: Request, db: Session = Depends(get_db)) -> ClassBookingOut:
    if not limiter.allow(client_ip(request, get_settings())):
        raise HTTPException(429, "Too many booking attempts. Please wait a minute and try again.")
    if body.leave_empty:
        raise HTTPException(422, "That booking could not be saved.")
    booking = class_bookings.create(
        db, class_id, body.name, body.contact, body.spots, studio_now(), source="web", max_spots=class_bookings.MAX_SPOTS_ONLINE
    )
    row = db.get(StudioClass, class_id)
    left = class_bookings.spots_left(row, class_bookings.booked_spots(db, [class_id]).get(class_id, 0))
    return ClassBookingOut(reference=booking.id, starts_at=row.starts_at, spots=booking.spots, spots_left=left or 0)
