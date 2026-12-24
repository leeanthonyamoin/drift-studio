"""Leads: Rental Inquiries and Handoffs (see GLOSSARY.md).

Nothing here books, holds or confirms anything. A Rental Inquiry whose purpose
is an Event, or whose start is inside the Venue's minimum notice, becomes a
Handoff to the studio's staff instead.
"""

from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.manage import bookings
from app.models import Lead, Space, StudioFact, Venue

HANDOFF_REASONS = ("payment", "complaint", "refund", "special_request", "event", "short_notice", "unclear")
ONLINE_PURPOSES = ("dance_rehearsal", "photo_shoot", "video_shoot")

DEMO_NOTICE = (
    "Nothing has been booked or confirmed. To book, contact the studio directly "
    "using the channels below."
)


def _fact(db: Session, key: str) -> Any:
    row = db.get(StudioFact, key)
    return row.value if row and row.verified else None


def contact_channels(db: Session, reason: str | None = None) -> list[dict[str, str]]:
    channels: list[dict[str, str]] = []
    viber = _fact(db, "contact.viber")
    social = _fact(db, "contact.social") or {}
    form = _fact(db, "contact.contact_form_url")
    if viber and reason in ("event", "short_notice"):
        channels.append({"channel": "Viber", "value": viber["number"], "for": "events and short-notice rentals"})
    if social.get("instagram"):
        channels.append({"channel": "Instagram", "value": social["instagram"]})
    if social.get("facebook"):
        channels.append({"channel": "Facebook", "value": social["facebook"]})
    phone = _fact(db, "contact.phone")
    if phone:
        channels.append({"channel": "Phone / text", "value": phone})
    email = _fact(db, "contact.email")
    if email:
        channels.append({"channel": "Email", "value": email})
    if form:
        channels.append({"channel": "Contact form", "value": form})
    if viber and reason not in ("event", "short_notice"):
        channels.append({"channel": "Viber", "value": viber["number"], "for": "events and short-notice rentals"})
    return channels


def _clean(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text[:limit] or None


def handoff_to_staff(db: Session, conversation_id: str | None, args: dict[str, Any]) -> dict[str, Any]:
    reason = args.get("reason")
    if reason not in HANDOFF_REASONS:
        reason = "unclear"
    question = _clean(args.get("question"), 2000)
    if not question:
        return {"error": "question is required: summarise what the visitor needs"}
    name, contact = _clean(args.get("name"), 150), _clean(args.get("contact"), 200)
    # Ask first: staff can't follow up without a contact, so the visitor must have been asked.
    if not contact and args.get("contact_declined") is not True:
        return {
            "error": "ask_for_contact_first",
            "instruction": (
                "Not handed off yet. Tell the visitor you'll pass this to the staff and ask once for their "
                "name and a contact (mobile, email or Instagram). Call handoff_to_staff again with them, or "
                "with contact_declined=true if the visitor says they'd rather not share."
            ),
        }

    # One Handoff per reason per conversation: a repeat call updates it instead of logging a duplicate.
    lead = None
    if conversation_id:
        lead = db.query(Lead).filter_by(conversation_id=conversation_id, kind="handoff", handoff_reason=reason).first()
    if lead is not None:
        lead.question = question
        lead.name = name or lead.name
        lead.contact = contact or lead.contact
    else:
        lead = Lead(conversation_id=conversation_id, kind="handoff", handoff_reason=reason, name=name, contact=contact, question=question)
        db.add(lead)
    db.commit()
    return {
        "saved": True,
        "lead_id": lead.id,
        "kind": "handoff",
        "reason": reason,
        "demo_notice": DEMO_NOTICE,
        "contact_channels": contact_channels(db, reason),
    }


def _parse_time(value: str) -> time | None:
    for fmt in ("%H:%M", "%I:%M %p", "%I %p", "%I:%M%p", "%I%p"):
        try:
            return datetime.strptime(value.strip().upper(), fmt).time()
        except ValueError:
            continue
    return None


def save_rental_inquiry(db: Session, conversation_id: str | None, now: datetime, args: dict[str, Any]) -> dict[str, Any]:
    """Validate and save a Rental Inquiry. `now` is studio-local."""
    missing = [k for k in ("date", "start_time", "duration_hours", "pax", "purpose", "name", "contact") if not args.get(k)]
    if missing:
        return {"error": "missing fields", "missing": missing}

    try:
        wanted_date = date.fromisoformat(str(args["date"]))
    except ValueError:
        return {"error": "date must be YYYY-MM-DD"}
    start = _parse_time(str(args["start_time"]))
    if start is None:
        return {"error": "start_time must look like 18:00 or 6:00 PM"}
    try:
        hours = float(args["duration_hours"])
        pax = int(args["pax"])
    except (TypeError, ValueError, OverflowError):
        return {"error": "duration_hours must be a number and pax a whole number"}
    if not 0 < hours <= 24 or not 0 < pax <= 1000:  # also refuses NaN and infinity
        return {"error": "duration_hours must be 24 or less and pax 1000 or less, both above 0"}

    starts_at = datetime.combine(wanted_date, start)
    if starts_at <= now:
        return {"error": "that date and time has already passed"}

    space = db.get(Space, args["space_id"]) if args.get("space_id") else None
    if args.get("space_id") and space is None:
        return {"error": "unknown space_id", "valid_space_ids": [s.id for s in db.query(Space)]}

    purpose = str(args["purpose"]).strip().lower()
    purpose_detail = _clean(args.get("purpose_detail"), 300)
    common = {
        "conversation_id": conversation_id,
        "name": _clean(args["name"], 150),
        "contact": _clean(args["contact"], 200),
        "rental_date": wanted_date,
        "start_time": start.strftime("%H:%M"),
        "duration_hours": hours,
        "pax": pax,
        "purpose": purpose if not purpose_detail else f"{purpose}: {purpose_detail}",
        "space_id": space.id if space else None,
    }

    # Events and short-notice bookings always go to staff, never online.
    if purpose not in ONLINE_PURPOSES:
        reason = "event"
    else:
        venues = [space.venue] if space else list(db.scalars(select(Venue)))
        notice_hours = venues[0].min_notice_hours if len(venues) == 1 else None
        if notice_hours is None:  # 0 is a real answer: no advance notice needed
            notice_hours = 8
        reason = "short_notice" if starts_at - now < timedelta(hours=notice_hours) else None

    warnings = []
    if space and space.capacity_pax and pax > space.capacity_pax:
        warnings.append(
            f"{space.name} is listed for {'up to' if space.capacity_is_max else 'about'} {space.capacity_pax} pax; "
            f"{pax} were requested."
        )
    if space:
        end = starts_at + timedelta(hours=hours)
        if end.date() == starts_at.date() and bookings.overlapping(db, space.id, wanted_date, starts_at.time(), end.time()):
            warnings.append(f"{space.name} is already booked for part of that time; staff will suggest another time.")
    if space and space.venue.min_booking_hours and hours < space.venue.min_booking_hours:
        warnings.append(f"The minimum booking at {space.venue.name} is {space.venue.min_booking_hours} hours.")

    if reason:
        lead = Lead(kind="handoff", handoff_reason=reason, question=f"Rental request ({reason.replace('_', ' ')})", **common)
    else:
        lead = Lead(kind="rental_inquiry", **common)
    db.add(lead)
    db.commit()

    result: dict[str, Any] = {
        "saved": True,
        "lead_id": lead.id,
        "kind": lead.kind,
        "confirmed_booking": False,
        "demo_notice": DEMO_NOTICE,
        "warnings": warnings,
    }
    if reason:
        result["handoff_reason"] = reason
        result["why"] = (
            "Events can't be booked online; the studio's staff handle them directly."
            if reason == "event"
            else "Bookings need advance notice; sooner than that goes to the studio's staff."
        )
        result["contact_channels"] = contact_channels(db, reason)
    else:
        result["booking_url"] = space.venue.booking_url if space else None
        result["next_step"] = (
            "To actually book, use the venue's booking page and 'Reserve & pay'. Full payment confirms it."
            if result["booking_url"]
            else "The studio's staff check the date and contact the visitor to confirm. There is no online booking page."
        )
    return result
