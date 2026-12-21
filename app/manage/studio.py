"""Studio details: facts (about, location, contact, class booking), the Venue's
hours and booking rules, and each Space's size, rate and capacity.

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
class SpaceInput:
    name: str
    size_sqm: str | None
    rate_php_per_hour: str | None
    capacity_pax: str | None
    capacity_is_max: bool = False


def update_space(db: Session, space_id: str, data: SpaceInput) -> Space:
    space = db.get(Space, space_id)
    if space is None:
        raise InvalidInput("That space no longer exists.")
    space.name = parsing.text(data.name, "Space name", required=True, limit=100)
    space.size_sqm = parsing.number(data.size_sqm, "Size", minimum=1, integer=True)
    space.rate_php_per_hour = parsing.number(data.rate_php_per_hour, "Hourly rate", minimum=1, integer=True)
    space.capacity_pax = parsing.number(data.capacity_pax, "Capacity", minimum=1, integer=True)
    space.capacity_is_max = bool(data.capacity_is_max)
    db.commit()
    return space


def spaces(db: Session) -> list[Space]:
    return list(db.scalars(select(Space).order_by(Space.venue_id, Space.position)))
