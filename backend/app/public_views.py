"""What the public pages show. Read-only: nothing here writes to the database.

Each page reads the same Facts the assistant quotes, so a visitor sees exactly what the bot knows.
Unverified Facts are listed by name as "not confirmed yet", never shown as values.
"""

import re
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts import queries
from app.manage import announcements, class_bookings
from app.models import Faq, StudioClass, StudioFact

SCHEDULE_DAYS = 14
_LEVEL = re.compile(r"^(?P<style>.*?)\s*\((?P<level>[^)]+)\)\s*$")

_NAMES = {
    "booking_url": "booking page",
    "map_url": "Google Maps link",
    "waze_url": "Waze link",
    "contact_form_url": "contact form",
    "studio_hours": "studio hours",
    "viber": "Viber",
}

# Still Unverified Facts for the assistant, but not worth a "not confirmed yet" note on the site:
# the site has its own booking and contact details.
_NOT_LISTED = {"viber", "contact_form_url", "booking_url"}


def label(key: str) -> str:
    """'commute_directions' -> 'Commute directions'; a few fields get a friendlier name."""
    name = _NAMES.get(key, key.replace("_", " ").replace(".", " ").strip())
    return name[:1].upper() + name[1:]


def _clock(hhmm: str) -> str:
    """'22:00' -> '10:00 PM'."""
    return datetime.strptime(hhmm, "%H:%M").strftime("%I:%M %p").lstrip("0")


def split_style(style: str | None) -> tuple[str, str | None]:
    """'HIP HOP (BEGINNER)' -> ('Hip hop', 'Beginner')."""
    if not style:
        return "Class", None
    m = _LEVEL.match(style)
    name, level = (m["style"], m["level"]) if m else (style, None)
    return name.strip().capitalize(), level.strip().capitalize() if level else None


def _fact(db: Session, key: str) -> str | None:
    row = db.get(StudioFact, key)
    return row.value if row and row.verified and isinstance(row.value, str) else None


def _offerings(db: Session) -> list[str]:
    row = db.get(StudioFact, "studio.offerings")
    if not (row and row.verified and isinstance(row.value, list)):
        return []
    return [o for o in row.value if isinstance(o, str)]


def home(db: Session, today: date) -> dict[str, Any]:
    return {
        "name": _fact(db, "studio.name") or "Drift Studio",
        "tagline": _fact(db, "studio.tagline"),
        "description": _fact(db, "studio.description"),
        "offerings": _offerings(db),
        "announcements": [
            {"id": a.id, "message": a.message, "starts_on": a.starts_on, "ends_on": a.ends_on}
            for a in announcements.active(db, today)
        ],
    }


def schedule(db: Session, now: datetime, days: int = SCHEDULE_DAYS) -> dict[str, Any]:
    """Upcoming classes grouped by week and day, plus the style and coach filter options."""
    end = datetime.combine(now.date() + timedelta(days=days - 1), datetime.max.time())
    rows = db.scalars(
        select(StudioClass)
        .where(StudioClass.parse_ok.is_(True), StudioClass.removed_at.is_(None))
        .where(StudioClass.starts_at >= now, StudioClass.starts_at <= end)
        .order_by(StudioClass.starts_at, StudioClass.coach_raw)
    ).all()
    booked = class_bookings.booked_spots(db, [c.id for c in rows])
    by_day: dict[date, list[dict[str, Any]]] = {}
    styles: set[str] = set()
    coaches: set[str] = set()
    for c in rows:
        assert c.starts_at is not None
        style, level = split_style(c.style)
        names = [n.title() for n in c.coaches] or ["Drift coach"]
        styles.add(style)
        coaches.update(names)
        by_day.setdefault(c.starts_at.date(), []).append(
            {
                "id": c.id,
                "starts_at": c.starts_at,
                "time": c.starts_at.strftime("%I:%M %p").lstrip("0"),
                "coaches": names,
                "style": style,
                "level": level,
                "piece": c.piece,
                "price_php": c.price_php,
                "capacity": c.capacity,
                "spots_left": class_bookings.spots_left(c, booked.get(c.id, 0)),
                "register_url": c.product_url or None,
                "ask": f"Is there a slot left in {style}{f' ({level})' if level else ''} with "
                f"{' and '.join(names)} on {c.starts_at:%a %d %b} at {c.starts_at:%I:%M %p}?".replace(" 0", " "),
            }
        )
    # Every day listed (empty days too), so the agenda reads like a calendar.
    weeks = []
    for w in range(0, days, 7):
        span = [now.date() + timedelta(days=w + i) for i in range(min(7, days - w))]
        weeks.append(
            {
                "id": f"w{w // 7}",
                "name": "This week" if w == 0 else "Next week" if w == 7 else f"Week {w // 7 + 1}",
                "range": f"{span[0]:%b} {span[0].day} to {span[-1]:%b} {span[-1].day}",
                "days": [{"date": d, "today": d == now.date(), "classes": by_day.get(d, [])} for d in span],
                "count": sum(len(by_day.get(d, [])) for d in span),
            }
        )
    return {"weeks": weeks, "styles": sorted(styles), "coaches": sorted(coaches), "count": len(rows)}


def contact(db: Session) -> dict[str, Any]:
    loc = queries.get_studio_info(db, "location")
    con = queries.get_studio_info(db, "contact")
    social = queries.get_studio_info(db, "social")["facts"].get("social") or {}
    hours = queries.get_studio_info(db, "hours")
    return {
        "address": loc["facts"].get("address"),
        "floor": loc["facts"].get("floor"),
        "map_search": loc["facts"].get("map_search"),
        "map_url": loc["facts"].get("map_url"),
        "waze_url": loc["facts"].get("waze_url"),
        "landmarks": loc["facts"].get("landmarks"),
        "commute": loc["facts"].get("commute_directions"),
        "parking": loc["facts"].get("parking"),
        "hours": hours["facts"].get("studio_hours"),
        "phone": con["facts"].get("phone"),
        "email": con["facts"].get("email"),
        "social": {k: v for k, v in social.items() if k != "handle" and isinstance(v, str)},
        "handle": social.get("handle"),
        "website": queries.get_studio_info(db, "about")["facts"].get("website"),
        "unknown": [label(k) for k in loc["unknown"] + con["unknown"] if k not in _NOT_LISTED]
        + [label(k) for k in hours["unknown"] if k == "studio_hours"],
    }


def _rooms(spaces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One room can be listed once per use (Rehearsals, Workshops...). Group those rows under the room."""
    rooms: dict[str, dict[str, Any]] = {}
    for sp in spaces:
        room = rooms.setdefault(
            sp["name"], {"name": sp["name"], "size_sqm": sp["size_sqm"], "capacity_pax": None, "capacity_is": None, "rates": []}
        )
        if sp["capacity_pax"] and not room["capacity_pax"]:
            room["capacity_pax"], room["capacity_is"] = sp["capacity_pax"], sp["capacity_is"]
        room["rates"].append({"use": sp["label"] or "Hourly rate", "rate_php_per_hour": sp["rate_php_per_hour"]})
    return list(rooms.values())


def rental(db: Session) -> dict[str, Any]:
    info = queries.get_rental_info(db)
    policies = queries.get_rental_policies(db)
    venues = []
    for v in info.get("venues", []):
        h = v["hours"]
        venues.append(
            {
                "venue_id": v["venue_id"],
                "venue": v["venue"],
                "minimum_booking_hours": v["minimum_booking_hours"],
                "minimum_notice_hours": v["minimum_notice_hours"],
                "booking_url": v["booking_url"],
                "rooms": _rooms(v["spaces"]),
                "hours_text": f"{h['days'] or 'Daily'}, {_clock(h['open'])} to {_clock(h['close'])}" if h["open"] and h["close"] else None,
                # Space rates and capacities already say "Not confirmed yet" on their own card.
                "unknown": [
                    label(u)
                    for u in v["unknown"]
                    if u != "availability" and u not in _NOT_LISTED and not any(u.startswith(f"{sp['name']} ") for sp in v["spaces"])
                ],
            }
        )
    grouped = policies["policies"]
    return {
        "venues": venues,
        "inclusions": grouped.get("inclusions", []),
        "events": grouped.get("events", []),
        "policies": [
            {"topic": t, "title": label(t), "items": items} for t, items in grouped.items() if t not in ("inclusions", "events")
        ]
        + [{"topic": k, "title": label(k), "items": [v]} for k, v in policies["facts"].items() if isinstance(v, str)],
        "policy_unknown": [label(u) for u in policies["unknown"]],
    }


def faqs(db: Session) -> dict[str, Any]:
    rows = db.scalars(select(Faq)).all()  # in the order the owner added them
    return {
        "answered": [{"id": f.id, "question": f.question, "answer": f.answer} for f in rows if f.verified and f.answer],
        "waiting": [{"id": f.id, "question": f.question} for f in rows if not (f.verified and f.answer)],
    }
