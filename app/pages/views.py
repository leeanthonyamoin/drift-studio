"""What the public view pages show. Read-only: nothing here writes to the database.

Each page reads the same Facts the assistant quotes, so a tester sees exactly what the bot knows.
Unverified Facts are listed by name as "not confirmed yet", never shown as values.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts import queries
from app.models import Faq, StudioClass

SCHEDULE_DAYS = 14
_LEVEL = re.compile(r"^(?P<style>.*?)\s*\((?P<level>[^)]+)\)\s*$")


@dataclass(frozen=True)
class PageLink:
    key: str
    title: str
    description: str
    href: str
    icon: str  # a name from the icon macro in templates/base.html
    edit_href: str  # the owner screen that changes this page's data


PAGES = (
    PageLink("classes", "Classes", "This week's schedule, coaches and prices.", "/classes", "calendar", "/admin/classes"),
    PageLink("rental", "Studio rental", "The dance hall, rates and rental rules.", "/rental", "store", "/admin/studio"),
    PageLink("contact", "Contact and location", "Address, phone, email and socials.", "/contact", "pin", "/admin/studio"),
    PageLink("faqs", "FAQs", "Answers the assistant can give.", "/faqs", "help", "/admin/faqs"),
)
PAGE = {p.key: p for p in PAGES}


@dataclass(frozen=True)
class Photo:
    file: str  # under /static/photos/gallery/
    width: int
    height: int
    caption: str
    alt: str


# People-free photos from the owner's studio gallery. Shown on the rental page, largest first.
GALLERY = (
    Photo("hall-bright.jpg", 800, 600, "Dance hall", "The dance hall with its long mirror wall, polished concrete floor and the Drift sign."),
    Photo("hall-tall.jpg", 600, 800, "Full length of the hall", "Looking down the length of the dance hall towards the sign wall and the front desk."),
    Photo("hall-daylight.jpg", 800, 600, "Daylight windows", "Floor-to-ceiling windows letting daylight into the hall, with the mirror wall on the right."),
    Photo("sign-and-speakers.jpg", 800, 600, "JBL PartyBox 320", "The lit Drift Studio sign with the speakers beside the mirror wall."),
    Photo("hall-evening.jpg", 800, 600, "Evening lighting", "The hall in the evening with dimmed lights and spotlights on the sign."),
    Photo("sign-wall-daylight.jpg", 800, 600, "Mirror wall", "The 4 ft by 8 ft mirror panels along one wall, in daylight."),
    Photo("hall-wide.jpg", 800, 450, "Open floor", "A wide view of the open floor, pillars and the front area."),
)


_NAMES = {
    "booking_url": "booking page",
    "map_url": "map link",
    "contact_form_url": "contact form",
    "studio_hours": "studio hours",
    "viber": "Viber",
}


def label(key: str) -> str:
    """'commute_directions' -> 'Commute directions'; a few fields get a friendlier name."""
    name = _NAMES.get(key, key.replace("_", " ").replace(".", " ").strip())
    return name[:1].upper() + name[1:]


def split_style(style: str | None) -> tuple[str, str | None]:
    """'HIP HOP (BEGINNER)' -> ('Hip hop', 'Beginner')."""
    if not style:
        return "Class", None
    m = _LEVEL.match(style)
    name, level = (m["style"], m["level"]) if m else (style, None)
    return name.strip().capitalize(), level.strip().capitalize() if level else None


def schedule(db: Session, now: datetime, days: int = SCHEDULE_DAYS) -> dict[str, Any]:
    """Upcoming classes grouped by day, plus the style and coach filter options."""
    end = datetime.combine(now.date() + timedelta(days=days - 1), datetime.max.time())
    rows = db.scalars(
        select(StudioClass)
        .where(StudioClass.parse_ok.is_(True), StudioClass.removed_at.is_(None))
        .where(StudioClass.starts_at >= now, StudioClass.starts_at <= end)
        .order_by(StudioClass.starts_at, StudioClass.coach_raw)
    ).all()
    by_day: dict[date, list[dict[str, Any]]] = {}
    styles: set[str] = set()
    coaches: set[str] = set()
    for c in rows:
        assert c.starts_at is not None
        style, level = split_style(c.style)
        names = [n.title() for n in c.coaches] or ["Drift coach"]
        styles.add(style)
        coaches.update(names)
        price = c.price_php
        by_day.setdefault(c.starts_at.date(), []).append(
            {
                "time": c.starts_at.strftime("%I:%M %p").lstrip("0"),
                "coaches": " x ".join(names),
                "coach_keys": "|".join(n.lower() for n in names),
                "style": style,
                "level": level,
                "piece": c.piece,
                "price": f"₱{price:,.0f}" if price is not None else None,
                "register_url": c.product_url or None,
                "ask": f"Is there a slot left in {style}{f' ({level})' if level else ''} with "
                f"{' and '.join(names)} on {c.starts_at:%a %d %b} at {c.starts_at:%I:%M %p}?".replace(" 0", " "),
            }
        )
    # Two weeks from today, every day listed (empty days too), so the agenda reads like a calendar.
    weeks = []
    for w in range(0, days, 7):
        span = [now.date() + timedelta(days=w + i) for i in range(min(7, days - w))]
        weeks.append(
            {
                "id": f"w{w // 7}",
                "name": "This week" if w == 0 else "Next week" if w == 7 else f"Week {w // 7 + 1}",
                "range": f"{span[0]:%b} {span[0].day} to {span[-1]:%b} {span[-1].day}",
                "days": [
                    {"date": d, "id": d.isoformat(), "today": d == now.date(), "classes": by_day.get(d, [])}
                    for d in span
                ],
                "count": sum(len(by_day.get(d, [])) for d in span),
            }
        )
    return {
        "weeks": weeks,
        "styles": sorted(styles),
        "coaches": sorted(coaches),
        "count": len(rows),
    }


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
        "phone": con["facts"].get("phone"),
        "email": con["facts"].get("email"),
        "social": {k: v for k, v in social.items() if k != "handle" and isinstance(v, str)},
        "handle": social.get("handle"),
        "website": queries.get_studio_info(db, "about")["facts"].get("website"),
        "unknown": [label(k) for k in loc["unknown"] + con["unknown"]]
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
        room["rates"].append({"use": sp["label"] or "Hourly rate", "rate": sp["rate_php_per_hour"]})
    return list(rooms.values())


def rental(db: Session) -> dict[str, Any]:
    info = queries.get_rental_info(db)
    policies = queries.get_rental_policies(db)
    venues = []
    for v in info["venues"]:
        h = v["hours"]
        venues.append(
            {
                **v,
                "rooms": _rooms(v["spaces"]),
                "hours_text": f"{h['days'] or 'Daily'}, {h['open']} to {h['close']}" if h["open"] and h["close"] else None,
                # Space rates and capacities already say "Not confirmed yet" on their own card.
                "unknown": [
                    label(u)
                    for u in v["unknown"]
                    if u != "availability" and not any(u.startswith(f"{sp['name']} ") for sp in v["spaces"])
                ],
            }
        )
    grouped = policies["policies"]
    return {
        "venues": venues,
        "gallery": GALLERY,
        "inclusions": grouped.get("inclusions", []),
        "events": grouped.get("events", []),
        "policies": [(label(t), items) for t, items in grouped.items() if t not in ("inclusions", "events")],
        "policy_unknown": [label(u) for u in policies["unknown"]],
    }


def faqs(db: Session) -> dict[str, Any]:
    rows = db.scalars(select(Faq)).all()  # in the order the owner added them
    return {
        "answered": [f for f in rows if f.verified and f.answer],
        "waiting": [f for f in rows if not (f.verified and f.answer)],
    }
