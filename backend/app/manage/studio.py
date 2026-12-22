"""Studio details: facts (about, location, contact, class booking), the Venue's
hours and booking rules, and each room's size, capacity and rates.

Clearing a field makes it an Unverified Fact again, so the assistant goes back
to "I'm not sure" and hands off.
"""

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.manage import parsing
from app.manage.errors import InvalidInput
from app.models import Space, StudioFact, Venue

SECTIONS = {
    "studio": "About the studio",
    "location": "Location",
    "contact": "Contact",
    "classes": "Class booking",
}
# Venue fields the assistant reports as unknown while they are empty.
VENUE_TRACKED = ("address", "booking_url")


@dataclass
class FactField:
    key: str
    label: str
    text: str
    is_json: bool  # lists and objects are edited as JSON


def _label(key: str) -> str:
    return key.split(".", 1)[1].replace("_", " ").capitalize()


def _is_json(value: Any) -> bool:
    return isinstance(value, (list, dict))


def fields(db: Session) -> dict[str, list[FactField]]:
    out: dict[str, list[FactField]] = {s: [] for s in SECTIONS}
    for f in db.scalars(select(StudioFact).order_by(StudioFact.key)):
        section = f.key.split(".", 1)[0]
        if section not in out:
            continue  # rental.* facts are shown with the venue
        value = f.value if f.verified else None
        is_json = _is_json(value)
        text = json.dumps(value, ensure_ascii=False, indent=2) if is_json else (value or "")
        out[section].append(FactField(f.key, _label(f.key), str(text), is_json))
    return out


def update_facts(db: Session, values: dict[str, str]) -> int:
    """Save edited facts. Returns how many changed. Unknown keys are refused."""
    changed = 0
    for key, raw in values.items():
        fact = db.get(StudioFact, key)
        if fact is None or key.split(".", 1)[0] not in SECTIONS:
            raise InvalidInput(f"Unknown field {key}.")
        cleaned = (raw or "").strip()
        was_json = _is_json(fact.value)
        if not cleaned:
            new_value = None
        elif was_json or cleaned[:1] in "[{":
            try:
                new_value = json.loads(cleaned)
            except json.JSONDecodeError as exc:
                raise InvalidInput(f"{_label(key)} must be valid JSON ({exc.msg}, line {exc.lineno}).") from None
        else:
            new_value = parsing.text(cleaned, _label(key), limit=2000)
        verified = new_value is not None
        if new_value != (fact.value if fact.verified else None):
            fact.value, fact.verified = new_value, verified
            changed += 1
    db.commit()
    return changed


@dataclass
class VenueInput:
    address: str | None
    open_time: str | None
    close_time: str | None
    days: str | None
    minimum_booking_hours: str | None
    minimum_notice_hours: str | None
    booking_url: str | None


def venues(db: Session) -> list[Venue]:
    return list(db.scalars(select(Venue).order_by(Venue.id)))


def update_venue(db: Session, venue_id: str, data: VenueInput) -> Venue:
    venue = db.get(Venue, venue_id)
    if venue is None:
        raise InvalidInput("That venue no longer exists.")
    opens = parsing.clock(data.open_time, "Opening time", required=False)
    closes = parsing.clock(data.close_time, "Closing time", required=False)
    venue.address = parsing.text(data.address, "Address", limit=300)
    venue.open_time = opens.strftime("%H:%M") if opens else None
    venue.close_time = closes.strftime("%H:%M") if closes else None
    venue.days = parsing.text(data.days, "Days", limit=50)
    venue.min_booking_hours = parsing.number(data.minimum_booking_hours, "Minimum booking hours", minimum=0.5)
    venue.min_notice_hours = parsing.number(data.minimum_notice_hours, "Minimum notice hours")
    venue.booking_url = parsing.text(data.booking_url, "Booking link", limit=500)
    unknown = [k for k in venue.unknown if k not in VENUE_TRACKED]
    unknown += [k for k in VENUE_TRACKED if getattr(venue, k) is None]
    venue.unknown = sorted(unknown)
    db.commit()
    return venue


@dataclass
class RoomInput:
    name: str
    size_sqm: str | None
    capacity_pax: str | None
    capacity_is_max: bool
    rates: dict[str, str | None]  # Space id -> hourly rate; one Space per use of the room


def rooms(db: Session, venue_id: str | None = None) -> list[list[Space]]:
    """Spaces grouped by room: the same room is stored once per use, each with its own rate."""
    q = select(Space).order_by(Space.venue_id, Space.position)
    if venue_id:
        q = q.where(Space.venue_id == venue_id)
    grouped: dict[tuple[str, str], list[Space]] = {}
    for s in db.scalars(q):
        grouped.setdefault((s.venue_id, s.name), []).append(s)
    return list(grouped.values())


def update_room(db: Session, space_id: str, data: RoomInput) -> list[Space]:
    """Save a room: its size and capacity apply to every use, each use keeps its own rate."""
    room = next((r for r in rooms(db) if any(s.id == space_id for s in r)), None)
    if room is None:
        raise InvalidInput("That room no longer exists.")
    unknown = set(data.rates) - {s.id for s in room}
    if unknown:
        raise InvalidInput("That rate doesn't belong to this room.")
    name = parsing.text(data.name, "Room name", required=True, limit=100)
    if any(other[0].name == name and other[0].venue_id == room[0].venue_id for other in rooms(db) if other[0].id != room[0].id):
        raise InvalidInput(f"There is already a room named {name}.")
    size = parsing.number(data.size_sqm, "Size", minimum=1, integer=True)
    capacity = parsing.number(data.capacity_pax, "Capacity", minimum=1, integer=True)
    rates = {k: parsing.number(v, "Hourly rate", minimum=1, integer=True) for k, v in data.rates.items()}
    for s in room:
        s.name, s.size_sqm, s.capacity_pax, s.capacity_is_max = name, size, capacity, bool(data.capacity_is_max)
        if s.id in rates:
            s.rate_php_per_hour = rates[s.id]
    db.commit()
    return room
