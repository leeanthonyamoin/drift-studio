"""Coach profiles: who teaches, and the list the owner picks from when adding a Class.

A Class stores its coaches by name (that is what a catalog gives us), so a coach's
name is unique, and renaming a profile renames the coach on their classes too.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.manage import parsing
from app.manage.errors import InvalidInput
from app.models import Coach, StudioClass


@dataclass
class CoachInput:
    name: str
    styles: str | None = None
    contact: str | None = None  # owner only
    bio: str | None = None


def all_(db: Session) -> list[Coach]:
    return list(db.scalars(select(Coach).order_by(func.lower(Coach.name))))


def get(db: Session, coach_id: int) -> Coach:
    row = db.get(Coach, coach_id)
    if row is None:
        raise InvalidInput("That coach no longer exists.")
    return row


def names_for(db: Session, coach_ids: list[int]) -> list[str]:
    """The picked coaches' names, in the order they were picked."""
    if not coach_ids:
        raise InvalidInput("Pick at least one coach.")
    return [get(db, i).name for i in dict.fromkeys(coach_ids)]


def _teaching(db: Session, name: str, since: datetime | None = None) -> list[StudioClass]:
    q = select(StudioClass)
    if since:
        q = q.where(StudioClass.removed_at.is_(None), StudioClass.starts_at >= since)
    return [c for c in db.scalars(q) if any(n.lower() == name.lower() for n in c.coaches)]


def upcoming_counts(db: Session, now: datetime) -> dict[str, int]:
    """Lower-case coach name -> how many upcoming classes they teach."""
    counts: dict[str, int] = {}
    q = select(StudioClass.coaches).where(StudioClass.parse_ok.is_(True), StudioClass.removed_at.is_(None), StudioClass.starts_at >= now)
    for names in db.scalars(q):
        for n in names:
            counts[n.lower()] = counts.get(n.lower(), 0) + 1
    return counts


def _apply(db: Session, row: Coach, data: CoachInput) -> None:
    name = " ".join(parsing.text(data.name, "Name", required=True, limit=80).split())
    if " x " in name.lower():
        raise InvalidInput("Add one coach at a time. A class can have two coaches picked.")
    taken = db.scalar(select(Coach).where(func.lower(Coach.name) == name.lower(), Coach.id != (row.id or 0)))
    if taken is not None:
        raise InvalidInput(f"There is already a coach named {taken.name}.")
    row.name = name
    row.styles = parsing.text(data.styles, "Styles", limit=200)
    row.contact = parsing.text(data.contact, "Contact", limit=200)
    row.bio = parsing.text(data.bio, "Bio", limit=1000)


def create(db: Session, data: CoachInput) -> Coach:
    row = Coach()
    _apply(db, row, data)
    db.add(row)
    db.commit()
    return row


def update(db: Session, coach_id: int, data: CoachInput) -> Coach:
    row = get(db, coach_id)
    old = row.name
    _apply(db, row, data)
    if row.name != old:
        for c in _teaching(db, old):
            c.coaches = [row.name if n.lower() == old.lower() else n for n in c.coaches]
            c.coach_raw = " x ".join(c.coaches)
    db.commit()
    return row


def remove(db: Session, coach_id: int, now: datetime) -> None:
    row = get(db, coach_id)
    teaching = len(_teaching(db, row.name, since=now))
    if teaching:
        raise InvalidInput(f"{row.name} still has {teaching} upcoming {'class' if teaching == 1 else 'classes'}. Give those to another coach first.")
    db.delete(row)
    db.commit()


def ensure_profiles(db: Session, names: list[str]) -> None:
    """Give every coach on a loaded schedule a profile to pick. Does not commit."""
    known = {n.lower() for n in db.scalars(select(Coach.name))}
    for name in names:
        if name.lower() not in known:
            known.add(name.lower())
            db.add(Coach(name=name))
