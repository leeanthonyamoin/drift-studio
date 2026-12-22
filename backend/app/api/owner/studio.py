"""Studio details: facts, the Venue's hours and booking rules, and each Space."""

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


class SpaceOut(BaseModel):
    id: str
    name: str
    label: str | None
    size_sqm: int | None
    rate_php_per_hour: int | None
    capacity_pax: int | None
    capacity_is_max: bool

    model_config = {"from_attributes": True}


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
    spaces: list[SpaceOut]

    model_config = {"from_attributes": True}


class StudioOut(BaseModel):
    sections: list[FactSection]
    venues: list[VenueOut]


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


class SpaceIn(OwnerIn):
    name: str
    size_sqm: str | None = None
    rate_php_per_hour: str | None = None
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
        venues=[VenueOut.model_validate(v) for v in studio.venues(db)],
    )


@router.patch("/facts", response_model=FactsSaved)
def save_facts(body: FactsIn, db: Session = Depends(get_db)) -> FactsSaved:
    return FactsSaved(changed=studio.update_facts(db, body.values))


@router.put("/venues/{venue_id}", response_model=VenueOut)
def save_venue(venue_id: str, body: VenueIn, db: Session = Depends(get_db)) -> Venue:
    return studio.update_venue(db, venue_id, studio.VenueInput(**body.model_dump()))


@router.put("/spaces/{space_id}", response_model=SpaceOut)
def save_space(space_id: str, body: SpaceIn, db: Session = Depends(get_db)) -> Space:
    return studio.update_space(db, space_id, studio.SpaceInput(**body.model_dump()))
