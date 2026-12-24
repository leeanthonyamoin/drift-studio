"""Class Bookings: visitors holding spots in a Class, and how many spots are left.

A Class with no capacity set can't be booked online, and its spots left are unknown.
"""

from collections.abc import Iterable
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.manage import parsing
from app.manage.errors import InvalidInput
from app.models import ClassBooking, StudioClass

MAX_SPOTS_ONLINE = 5


def booked_spots(db: Session, class_ids: Iterable[int]) -> dict[int, int]:
    """Class id -> spots taken. Classes with no bookings are left out."""
    ids = list(class_ids)
    if not ids:
        return {}
    q = select(ClassBooking.class_id, func.sum(ClassBooking.spots)).where(ClassBooking.class_id.in_(ids)).group_by(ClassBooking.class_id)
    return {class_id: int(total) for class_id, total in db.execute(q)}


def spots_left(row: StudioClass, booked: int) -> int | None:
    return None if row.capacity is None else max(0, row.capacity - booked)


def _spots(n: int) -> str:
    return f"{n} {'spot' if n == 1 else 'spots'}"


def check(
    db: Session, class_id: int, name: str, contact: str, spots: int | str, now: datetime, max_spots: int | None = None, lock: bool = False
) -> tuple[StudioClass, str, str, int]:
    """The class and the cleaned name, contact and spots, or InvalidInput if this can't be booked."""
    who = parsing.text(name, "Name", required=True, limit=150)
    reach = parsing.text(contact, "Contact", required=True, limit=200)
    count = parsing.number(str(spots), "Spots", required=True, minimum=1, integer=True)
    if max_spots and count > max_spots:
        raise InvalidInput(f"You can book up to {max_spots} spots at a time. For a bigger group, contact the studio.")
    # Lock the class row so two people can't both take the last spot (Postgres; SQLite writes one at a time).
    q = select(StudioClass).where(StudioClass.id == class_id)
    row = db.scalar(q.with_for_update() if lock else q)
    if row is None or row.removed_at is not None or not row.parse_ok or row.starts_at is None:
        raise InvalidInput("That class is no longer on the schedule.")
    if row.starts_at <= now:
        raise InvalidInput("That class has already started.")
    if row.capacity is None:
        raise InvalidInput("This class can't be booked online yet. Contact the studio for a spot.")
    left = spots_left(row, booked_spots(db, [class_id]).get(class_id, 0))
    if not left:
        raise InvalidInput("This class is full.")
    if count > left:
        raise InvalidInput(f"Only {_spots(left)} left in this class.")
    already = db.scalar(select(ClassBooking.id).where(ClassBooking.class_id == class_id, func.lower(ClassBooking.contact) == reach.lower()))
    if already:
        raise InvalidInput("There is already a booking for this class with that contact.")
    return row, who, reach, count


def create(
    db: Session, class_id: int, name: str, contact: str, spots: int | str, now: datetime, source: str, max_spots: int | None = None
) -> ClassBooking:
    _, who, reach, count = check(db, class_id, name, contact, spots, now, max_spots, lock=True)
    booking = ClassBooking(class_id=class_id, name=who, contact=reach, spots=count, source=source)
    db.add(booking)
    db.commit()
    return booking


def upcoming(db: Session, today: date) -> list[tuple[ClassBooking, StudioClass]]:
    q = (
        select(ClassBooking, StudioClass)
        .join(StudioClass, StudioClass.id == ClassBooking.class_id)
        .where(StudioClass.starts_at >= datetime.combine(today, datetime.min.time()))
        .order_by(StudioClass.starts_at, StudioClass.id, ClassBooking.id)
    )
    return [(b, c) for b, c in db.execute(q)]


def remove(db: Session, booking_id: int) -> None:
    """Cancel a Class Booking and free its spots."""
    row = db.get(ClassBooking, booking_id)
    if row is None:
        raise InvalidInput("That booking no longer exists.")
    db.delete(row)
    db.commit()
