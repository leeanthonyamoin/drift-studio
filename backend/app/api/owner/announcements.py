"""Announcements: notices shown on the home page and given to the assistant while active."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db, studio_now
from app.api.owner._base import OWNER, OwnerIn
from app.manage import announcements
from app.models import Announcement

router = APIRouter(prefix="/announcements", dependencies=OWNER, tags=["owner: announcements"])


class AnnouncementIn(OwnerIn):
    message: str
    starts_on: str  # YYYY-MM-DD
    ends_on: str | None = None  # inclusive; empty = until removed


class AnnouncementOut(BaseModel):
    id: int
    message: str
    starts_on: date
    ends_on: date | None
    created_at: datetime
    active: bool


def _out(row: Announcement, active_ids: set[int]) -> AnnouncementOut:
    return AnnouncementOut(
        id=row.id, message=row.message, starts_on=row.starts_on, ends_on=row.ends_on, created_at=row.created_at, active=row.id in active_ids
    )


@router.get("", response_model=list[AnnouncementOut])
def list_announcements(db: Session = Depends(get_db)) -> list[AnnouncementOut]:
    active_ids = {a.id for a in announcements.active(db, studio_now().date())}
    return [_out(a, active_ids) for a in announcements.all_(db)]


@router.post("", response_model=AnnouncementOut, status_code=201)
def add(body: AnnouncementIn, db: Session = Depends(get_db)) -> AnnouncementOut:
    row = announcements.create(db, announcements.AnnouncementInput(body.message, body.starts_on, body.ends_on))
    active_ids = {a.id for a in announcements.active(db, studio_now().date())}
    return _out(row, active_ids)


@router.delete("/{announcement_id}", status_code=204)
def delete(announcement_id: int, db: Session = Depends(get_db)) -> Response:
    announcements.remove(db, announcement_id)
    return Response(status_code=204)
