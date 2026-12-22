"""Class details: list, add, edit and remove Classes the assistant shows.

Classes loaded from a products.json catalog and classes the owner adds here
live in the same table. Owner-added classes get negative catalog ids so they
can never clash with a store's real ids.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.manage import class_bookings, coaches, parsing
from app.manage.errors import InvalidInput
from app.models import StudioClass, utcnow


@dataclass
class ClassInput:
    coach_ids: list[int]  # picked from the coach profiles
    style: str  # e.g. "HIP HOP (BEGINNER)"
    piece: str | None
    class_date: str
    start_time: str
    price_php: str
    capacity: str

    def validated(self, db: Session) -> dict:
        names = coaches.names_for(db, self.coach_ids)
        when = datetime.combine(
            parsing.day(self.class_date, "Date"), parsing.clock(self.start_time, "Start time")
        )
        price = parsing.number(self.price_php, "Price", required=True, minimum=1)
        return {
            "coaches": names,
            "coach_raw": " x ".join(names),
            "style": parsing.text(self.style, "Style", required=True, limit=120),
            "piece": parsing.text(self.piece, "Piece", limit=200),
            "starts_at": when,
            "price_php": float(price),
            "capacity": parsing.number(self.capacity, "Capacity", required=True, minimum=1, integer=True),
        }


def upcoming(db: Session, today: date, days: int = 42) -> list[StudioClass]:
    start = datetime.combine(today, datetime.min.time())
    q = (
        select(StudioClass)
        .where(StudioClass.parse_ok.is_(True), StudioClass.removed_at.is_(None))
        .where(StudioClass.starts_at >= start, StudioClass.starts_at < start + timedelta(days=days))
        .order_by(StudioClass.starts_at, StudioClass.coach_raw)
    )
    return list(db.scalars(q))


def get(db: Session, class_id: int) -> StudioClass:
    row = db.get(StudioClass, class_id)
    if row is None or row.removed_at is not None:
        raise InvalidInput("That class no longer exists.")
    return row


def _apply(row: StudioClass, fields: dict) -> None:
    row.coaches = fields["coaches"]
    row.coach_raw = fields["coach_raw"]
    row.is_collab = len(fields["coaches"]) > 1
    row.style = fields["style"]
    row.piece = fields["piece"]
    row.starts_at = fields["starts_at"]
    row.price_php = fields["price_php"]
    row.capacity = fields["capacity"]
    row.title_raw = f"{fields['style']} (added by owner)"
    row.parse_ok = True
    row.parse_error = None
    row.last_seen_at = utcnow()


def create(db: Session, data: ClassInput) -> StudioClass:
    fields = data.validated(db)
    lowest = db.scalar(select(func.min(StudioClass.shopify_variant_id))) or 0
    new_id = min(lowest, 0) - 1
    row = StudioClass(
        shopify_variant_id=new_id,
        shopify_product_id=new_id,
        product_handle=re.sub(r"[^a-z0-9]+", "-", fields["coach_raw"].lower()).strip("-"),
        product_url="",
        first_seen_at=utcnow(),
    )
    _apply(row, fields)
    db.add(row)
    db.commit()
    return row


def update(db: Session, class_id: int, data: ClassInput) -> StudioClass:
    row = get(db, class_id)
    fields = data.validated(db)
    booked = class_bookings.booked_spots(db, [row.id]).get(row.id, 0)
    if fields["capacity"] < booked:
        raise InvalidInput(f"{booked} spots are already booked, so the capacity can't be lower than that.")
    _apply(row, fields)
    db.commit()
    return row


def remove(db: Session, class_id: int) -> None:
    """Hide a class from visitors (kept for the record, like a class dropped from a store catalog)."""
    row = get(db, class_id)
    booked = class_bookings.booked_spots(db, [row.id]).get(row.id, 0)
    if booked:
        raise InvalidInput(f"This class has {booked} booked {'spot' if booked == 1 else 'spots'}. Contact those visitors and cancel their bookings first.")
    row.removed_at = utcnow()
    db.commit()
