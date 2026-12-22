"""Studio details: facts, the Venue's hours and booking rules, and each room with its rates."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.owner._base import OWNER, OwnerIn
from app.manage import studio
from app.models import Space, Venue

router = APIRouter(prefix="/studio", dependencies=OWNER, tags=["owner: studio"])


class FactFieldOut(BaseModel):
    key: str
    label: str
    text: str  # empty = not confirmed yet
    is_json: bool  # lists and objects are edited as JSON text


class FactSection(BaseModel):
    key: str
    title: str
    fields: list[FactFieldOut]


class RoomRateOut(BaseModel):
    space_id: str
    use: str  # e.g. Rehearsals
    rate_php_per_hour: int | None


class RoomOut(BaseModel):
    id: str
    name: str
    size_sqm: int | None
    capacity_pax: int | None
    capacity_is_max: bool
    rates: list[RoomRateOut]

    @classmethod
    def of(cls, room: list[Space]) -> "RoomOut":
        first = room[0]
        return cls(
            id=first.id, name=first.name, size_sqm=first.size_sqm, capacity_pax=first.capacity_pax, capacity_is_max=first.capacity_is_max,
            rates=[RoomRateOut(space_id=s.id, use=s.label or "Hourly rate", rate_php_per_hour=s.rate_php_per_hour) for s in room],
        )


class VenueOut(BaseModel):
    id: str
    name: str
    address: str | None
    open_time: str | None
    close_time: str | None
    days: str | None
    min_booking_hours: float | None
    min_notice_hours: float | None
    booking_url: str | None
    unknown: list[str]

    model_config = {"from_attributes": True}


class VenueDetailsOut(VenueOut):
    rooms: list[RoomOut]


class StudioOut(BaseModel):
    sections: list[FactSection]
    venues: list[VenueDetailsOut]


class FactsIn(OwnerIn):
    values: dict[str, str]  # fact key -> new text; empty text = not confirmed yet


class FactsSaved(BaseModel):
    changed: int


class VenueIn(OwnerIn):
    address: str | None = None
    open_time: str | None = None
    close_time: str | None = None
    days: str | None = None
    minimum_booking_hours: str | None = None
    minimum_notice_hours: str | None = None
    booking_url: str | None = None


class RoomIn(OwnerIn):
    name: str
    size_sqm: str | None = None
    rates: dict[str, str | None] = {}  # Space id -> hourly rate; empty = not confirmed yet
    capacity_pax: str | None = None
    capacity_is_max: bool = False


@router.get("", response_model=StudioOut)
def details(db: Session = Depends(get_db)) -> StudioOut:
    fields = studio.fields(db)
    return StudioOut(
        sections=[
            FactSection(key=key, title=title, fields=[FactFieldOut(**vars(f)) for f in fields.get(key, [])])
            for key, title in studio.SECTIONS.items()
        ],
        venues=[
            VenueDetailsOut(**VenueOut.model_validate(v).model_dump(), rooms=[RoomOut.of(r) for r in studio.rooms(db, v.id)])
            for v in studio.venues(db)
        ],
    )


@router.patch("/facts", response_model=FactsSaved)
def save_facts(body: FactsIn, db: Session = Depends(get_db)) -> FactsSaved:
    return FactsSaved(changed=studio.update_facts(db, body.values))


@router.put("/venues/{venue_id}", response_model=VenueOut)
def save_venue(venue_id: str, body: VenueIn, db: Session = Depends(get_db)) -> Venue:
    return studio.update_venue(db, venue_id, studio.VenueInput(**body.model_dump()))


@router.put("/rooms/{room_id}", response_model=RoomOut)
def save_room(room_id: str, body: RoomIn, db: Session = Depends(get_db)) -> RoomOut:
    return RoomOut.of(studio.update_room(db, room_id, studio.RoomInput(**body.model_dump())))
