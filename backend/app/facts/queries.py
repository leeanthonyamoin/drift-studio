"""Read-only queries behind the assistant's tools.

Every function returns plain JSON-able dicts holding only Facts, plus an
`unknown` list naming what is not publicly known, so the model can say it
isn't sure and hand off instead of guessing.
"""

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.manage import class_bookings
from app.models import Camp, Faq, Policy, Space, StudioClass, StudioFact, Venue, utcnow
from app.config import get_settings
from app.sync.shopify import last_successful_sync

MAX_CLASS_RANGE_DAYS = 31
MAX_CLASSES_RETURNED = 40
STALE_SYNC_AFTER = timedelta(hours=24)


def _facts(db: Session, prefix: str) -> tuple[dict[str, Any], list[str], dict[str, str]]:
    rows = db.scalars(select(StudioFact).where(StudioFact.key.startswith(prefix)).order_by(StudioFact.key)).all()
    known = {r.key.removeprefix(prefix): r.value for r in rows if r.verified}
    unknown = [r.key.removeprefix(prefix) for r in rows if not r.verified]
    sources = {r.key.removeprefix(prefix): r.source_url for r in rows if r.verified and r.source_url}
    return known, unknown, sources


STUDIO_TOPICS = ("location", "contact", "social", "hours", "class_booking", "about")


def get_studio_info(db: Session, topic: str) -> dict[str, Any]:
    if topic not in STUDIO_TOPICS:
        return {"error": f"topic must be one of {', '.join(STUDIO_TOPICS)}"}
    if topic == "location":
        known, unknown, src = _facts(db, "location.")
        return {"facts": known, "unknown": unknown, "sources": sorted(set(src.values()))}
    if topic in ("contact", "social"):
        known, unknown, src = _facts(db, "contact.")
        if topic == "social":
            return {"facts": {"social": known.get("social", {})}, "unknown": []}
        known.pop("social", None)
        return {"facts": known, "unknown": unknown, "sources": sorted(set(src.values()))}
    if topic == "hours":
        known, unknown, _ = _facts(db, "studio.")
        venues = db.scalars(select(Venue).order_by(Venue.id)).all()
        opening = known.get("studio_hours")
        return {
            "facts": {
                **({"studio_hours": opening} if opening else {}),
                "rental_hours": [
                    {"venue": v.name, "open": v.open_time, "close": v.close_time, "days": v.days} for v in venues
                ]
            },
            "unknown": [] if opening else ["studio_hours", "front_desk_and_class_hours"],
            "note": "Class times are listed per class (use search_classes).",
        }
    if topic == "class_booking":
        known, unknown, src = _facts(db, "classes.")
        return {"facts": known, "unknown": unknown, "sources": sorted(set(src.values()))}
    known, unknown, src = _facts(db, "studio.")
    return {"facts": known, "unknown": unknown}


def _fmt_class(c: StudioClass, booked: int) -> dict[str, Any]:
    assert c.starts_at is not None
    return {
        "class_id": c.id,
        "date": c.starts_at.date().isoformat(),
        "day": c.starts_at.strftime("%A"),
        "time": c.starts_at.strftime("%I:%M %p").lstrip("0"),
        "coaches": c.coaches,
        "collab": c.is_collab,
        "style": c.style,
        "piece": c.piece,
        "price_php": int(c.price_php) if c.price_php is not None and c.price_php.is_integer() else c.price_php,
        "capacity": c.capacity,
        "spots_left": class_bookings.spots_left(c, booked),
        "register_url": c.product_url or None,
    }


def search_classes(
    db: Session,
    now: datetime,
    date_from: str | None = None,
    date_to: str | None = None,
    coach: str | None = None,
    style: str | None = None,
) -> dict[str, Any]:
    """Upcoming Classes between two dates (studio-local), optionally filtered."""
    try:
        start = date.fromisoformat(date_from) if date_from else now.date()
        end = date.fromisoformat(date_to) if date_to else start + timedelta(days=6)
    except ValueError:
        return {"error": "dates must be YYYY-MM-DD"}
    if end < start:
        return {"error": "date_to is before date_from"}
    if (end - start).days > MAX_CLASS_RANGE_DAYS:
        end = start + timedelta(days=MAX_CLASS_RANGE_DAYS)

    sync = last_successful_sync(db)
    has_any = db.scalars(select(StudioClass.id).where(StudioClass.parse_ok.is_(True)).limit(1)).first() is not None
    if sync is None and not has_any:
        return {"classes": [], "unknown": ["class_schedule"], "note": "The class schedule has not been loaded yet."}

    lower = max(datetime.combine(start, datetime.min.time()), now)
    upper = datetime.combine(end, datetime.max.time())
    q = (
        select(StudioClass)
        .where(StudioClass.parse_ok.is_(True), StudioClass.removed_at.is_(None))
        .where(StudioClass.starts_at >= lower, StudioClass.starts_at <= upper)
        .order_by(StudioClass.starts_at, StudioClass.coach_raw)
    )
    rows = list(db.scalars(q))
    if coach:
        needle = coach.strip().lower()
        rows = [r for r in rows if any(needle in c.lower() or c.lower() in needle for c in r.coaches)]
    if style:
        needle = style.strip().lower()
        rows = [r for r in rows if r.style and (needle in r.style.lower() or r.style.lower() in needle)]

    shown = rows[:MAX_CLASSES_RETURNED]
    booked = class_bookings.booked_spots(db, [r.id for r in shown])
    prices = [r.price_php for r in rows if r.price_php is not None]
    result: dict[str, Any] = {
        "range": {"from": start.isoformat(), "to": end.isoformat()},
        "as_of": sync.finished_at.isoformat(timespec="minutes") + "Z" if sync and sync.finished_at else None,
        "count": len(rows),
        "classes": [_fmt_class(r, booked.get(r.id, 0)) for r in shown],
        "truncated": len(rows) > MAX_CLASSES_RETURNED,
        "price_range_php": {"min": min(prices), "max": max(prices)} if prices else None,
        "schedule_page_url": None,
        "unknown": (["spots_left"] if any(r.capacity is None for r in shown) else []) + ["discounts"],
        "note": (
            "spots_left is live: how many spots of the capacity are still open right now (0 = full, null = not known). "
            "Use book_class with the class_id to book for the visitor, or they can tap Book on this website's Classes page. "
            "Where spots_left is null it can't be booked online: send the register_url if there is one, or offer the studio's contact channels "
            "(get_studio_info topic contact)."
        ),
    }
    page = db.get(StudioFact, "classes.schedule_page_url")
    if page and page.verified:
        result["schedule_page_url"] = page.value
    # Only a live store sync can go stale; a local catalog file is as fresh as its last load.
    if get_settings().shopify_store_url and sync and sync.finished_at and utcnow() - sync.finished_at > STALE_SYNC_AFTER:
        result["warning"] = "Schedule data is more than a day old; tell the visitor to double-check the Classes page."
    return result


def get_camps(db: Session, today: date, status: str | None = None) -> dict[str, Any]:
    camps = db.scalars(select(Camp).order_by(Camp.start_date)).all()
    out = []
    for camp in camps:
        current = camp.status
        if camp.end_date and camp.end_date < today:
            current = "ended"
        if status and current != status:
            continue
        out.append(
            {
                "name": camp.name,
                "status": current,
                "description": camp.description,
                "format": camp.format,
                "dates": {
                    "start": camp.start_date.isoformat() if camp.start_date else None,
                    "end": camp.end_date.isoformat() if camp.end_date else None,
                    "year_inferred": camp.year_inferred,
                },
                "page_url": camp.page_url,
                "classes": [
                    {
                        "title": s.title,
                        "coaches": s.coaches,
                        "collab": s.is_collab,
                        "style": s.style,
                        "level": s.level,
                        "weekday": s.weekday,
                        "time": f"{s.start_time}-{s.end_time}",
                        "first_date": s.first_date.isoformat() if s.first_date else None,
                        "last_date": s.last_date.isoformat() if s.last_date else None,
                    }
                    for s in camp.sessions
                ],
                "unknown": sorted(set(camp.unknown) | {"camp_prices"}),
            }
        )
    return {"camps": out, "unknown": ["next_camp"] if not any(c["status"] != "ended" for c in out) else []}


def _fmt_space(s: Space) -> dict[str, Any]:
    return {
        "space_id": s.id,
        "name": s.name,
        "label": s.label,
        "size_sqm": s.size_sqm,
        "rate_php_per_hour": s.rate_php_per_hour,
        "capacity_pax": s.capacity_pax,
        "capacity_is": "maximum" if s.capacity_is_max else "approximate",
    }


def get_rental_info(db: Session, venue_id: str | None = None, pax: int | None = None) -> dict[str, Any]:
    q = select(Venue).order_by(Venue.id)
    if venue_id:
        q = q.where(Venue.id == venue_id)
    venues = db.scalars(q).all()
    if not venues:
        return {"error": "unknown venue_id", "valid_venue_ids": [v.id for v in db.scalars(select(Venue))]}
    out = []
    for v in venues:
        spaces = [_fmt_space(s) for s in v.spaces]
        item: dict[str, Any] = {
            "venue_id": v.id,
            "venue": v.name,
            "hours": {"open": v.open_time, "close": v.close_time, "days": v.days},
            "minimum_booking_hours": v.min_booking_hours,
            "minimum_notice_hours": v.min_notice_hours,
            "booking_url": v.booking_url,
            "spaces": spaces,
            "unknown": sorted(
                set(v.unknown)
                | {"availability"}
                | {f"{s['name']} {field}" for s in spaces for field in ("rate_php_per_hour", "capacity_pax") if s[field] is None}
            ),
        }
        if pax:
            item["spaces_that_fit"] = [s["space_id"] for s in spaces if s["capacity_pax"] and s["capacity_pax"] >= pax]
        out.append(item)
    return {
        "venues": out,
        "note": "Never say a slot is free. Only the booking page or the studio's staff can confirm availability.",
    }


def estimate_rental_cost(db: Session, space_id: str, hours: float) -> dict[str, Any]:
    space = db.get(Space, space_id)
    if space is None:
        return {"error": "unknown space_id", "valid_space_ids": [s.id for s in db.scalars(select(Space))]}
    venue = space.venue
    if space.rate_php_per_hour is None:
        return {"space": space.name, "unknown": ["rate"]}
    if hours <= 0 or (hours * 2) != int(hours * 2):
        return {"error": "hours must be a positive multiple of 0.5"}
    if venue.min_booking_hours and hours < venue.min_booking_hours:
        return {"error": f"minimum booking is {venue.min_booking_hours} hours", "minimum_booking_hours": venue.min_booking_hours}
    return {
        "space": space.name,
        "venue": venue.name,
        "hours": hours,
        "rate_php_per_hour": space.rate_php_per_hour,
        "estimated_total_php": round(space.rate_php_per_hour * hours, 2),
        "note": "Estimate from the listed hourly rate only. Not a quote or a booking.",
        "booking_url": venue.booking_url,
    }


POLICY_TOPICS = ("permitted_use", "events", "short_notice", "payment", "cancellation", "rescheduling", "studio_use", "inclusions", "revocation")


def get_rental_policies(db: Session, topic: str | None = None) -> dict[str, Any]:
    q = select(Policy).order_by(Policy.topic, Policy.position)
    if topic:
        if topic not in POLICY_TOPICS:
            return {"error": f"topic must be one of {', '.join(POLICY_TOPICS)}"}
        q = q.where(Policy.topic == topic)
    grouped: dict[str, list[str]] = {}
    source = None
    for p in db.scalars(q):
        grouped.setdefault(p.topic, []).append(p.body)
        source = source or p.source_url
    known, unknown, _ = _facts(db, "rental.")
    return {"policies": grouped, "facts": known, "applies_to": "all Drift Studio Spaces", "source": source, "unknown": unknown}


def get_faq(db: Session, query: str) -> dict[str, Any]:
    words = {w for w in query.lower().replace("?", " ").split() if len(w) > 2}
    scored = []
    for f in db.scalars(select(Faq)):
        text = f"{f.id.replace('-', ' ')} {f.question} {f.answer or ''}".lower()
        score = sum(1 for w in words if w in text)
        if score:
            scored.append((score, f))
    scored.sort(key=lambda t: -t[0])
    answers = [
        {"question": f.question, "answer": f.answer, "source": f.source_url}
        for _, f in scored[:3]
        if f.verified
    ]
    unknown = [
        {"question": f.question, "handoff_reason": f.handoff_reason}
        for _, f in scored[:3]
        if not f.verified
    ]
    return {"answers": answers, "unknown": unknown}
