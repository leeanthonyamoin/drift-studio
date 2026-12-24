"""Public, read-only data for the site's pages. No login; nothing here writes."""

from datetime import date, datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import public_views
from app.api.deps import get_db, studio_now

router = APIRouter(prefix="/public", tags=["public"])


class PublicAnnouncement(BaseModel):
    id: int
    message: str
    starts_on: date
    ends_on: date | None


class HomeOut(BaseModel):
    name: str
    tagline: str | None
    description: str | None
    offerings: list[str]  # e.g. Dance classes, Zumba; empty until the owner confirms them
    announcements: list[PublicAnnouncement]


class ScheduleClass(BaseModel):
    id: int
    starts_at: datetime
    time: str
    coaches: list[str]
    style: str
    level: str | None
    piece: str | None
    price_php: float | None
    capacity: int | None
    spots_left: int | None  # None = capacity not set, so the class can't be booked online
    register_url: str | None
    ask: str  # a ready-made question for the chat widget


class ScheduleDay(BaseModel):
    date: date
    today: bool
    classes: list[ScheduleClass]


class ScheduleWeek(BaseModel):
    id: str
    name: str
    range: str
    days: list[ScheduleDay]
    count: int


class ClassScheduleOut(BaseModel):
    weeks: list[ScheduleWeek]
    styles: list[str]
    coaches: list[str]
    count: int


class ContactOut(BaseModel):
    address: str | None
    floor: str | None
    map_search: str | None
    map_url: str | None  # Google Maps
    waze_url: str | None
    landmarks: str | None
    commute: str | None
    parking: str | None
    hours: str | None
    phone: str | None
    email: str | None
    social: dict[str, str]
    handle: str | None
    website: str | None
    unknown: list[str]


class RoomRate(BaseModel):
    use: str
    rate_php_per_hour: int | None


class Room(BaseModel):
    name: str
    size_sqm: int | None
    capacity_pax: int | None
    capacity_is: str | None
    rates: list[RoomRate]


class RentalVenue(BaseModel):
    venue_id: str
    venue: str
    minimum_booking_hours: float | None
    minimum_notice_hours: float | None
    booking_url: str | None
    rooms: list[Room]
    hours_text: str | None
    unknown: list[str]


class PolicyGroup(BaseModel):
    topic: str
    title: str
    items: list[str]


class RentalOut(BaseModel):
    venues: list[RentalVenue]
    inclusions: list[str]
    events: list[str]
    policies: list[PolicyGroup]
    policy_unknown: list[str]


class AnsweredFaq(BaseModel):
    id: str
    question: str
    answer: str


class WaitingFaq(BaseModel):
    id: str
    question: str


class FaqsOut(BaseModel):
    answered: list[AnsweredFaq]
    waiting: list[WaitingFaq]


@router.get("/home", response_model=HomeOut)
def home(db: Session = Depends(get_db)) -> dict:
    return public_views.home(db, studio_now().date())


@router.get("/classes", response_model=ClassScheduleOut)
def classes(db: Session = Depends(get_db)) -> dict:
    return public_views.schedule(db, studio_now())


@router.get("/contact", response_model=ContactOut)
def contact(db: Session = Depends(get_db)) -> dict:
    return public_views.contact(db)


@router.get("/rental", response_model=RentalOut)
def rental(db: Session = Depends(get_db)) -> dict:
    return public_views.rental(db)


@router.get("/faqs", response_model=FaqsOut)
def faqs(db: Session = Depends(get_db)) -> dict:
    return public_views.faqs(db)
