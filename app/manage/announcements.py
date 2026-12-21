"""Announcements: short owner notices (holiday hours, a new workshop) with a date range."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.manage import parsing
from app.manage.errors import InvalidInput
from app.models import Announcement


@dataclass
class AnnouncementInput:
    message: str
    starts_on: str
    ends_on: str | None = None


def create(db: Session, data: AnnouncementInput) -> Announcement:
    starts = parsing.day(data.starts_on, "Start date")
    ends = parsing.day(data.ends_on, "End date", required=False)
    if ends and ends < starts:
        raise InvalidInput("End date can't be before the start date.")
    row = Announcement(message=parsing.text(data.message, "Message", required=True, limit=500), starts_on=starts, ends_on=ends)
    db.add(row)
    db.commit()
    return row


def remove(db: Session, announcement_id: int) -> None:
    row = db.get(Announcement, announcement_id)
    if row is None:
        raise InvalidInput("That announcement no longer exists.")
    db.delete(row)
    db.commit()


def all_(db: Session) -> list[Announcement]:
    return list(db.scalars(select(Announcement).order_by(Announcement.starts_on.desc(), Announcement.id.desc())))


def active(db: Session, today: date) -> list[Announcement]:
    q = (
        select(Announcement)
        .where(Announcement.starts_on <= today)
        .where(or_(Announcement.ends_on.is_(None), Announcement.ends_on >= today))
        .order_by(Announcement.starts_on, Announcement.id)
    )
    return list(db.scalars(q))
