"""The assistant's book_class tool: a Class Booking made in the chat.

The visitor must agree to the exact details first, and that is checked here, not left to
the model. The first call only checks the class and returns the details to read back. The
booking is saved when the same details come again after the visitor's next message. Only
the latest details can be agreed to, so one message books at most one class.
"""

import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.manage import class_bookings
from app.manage.errors import InvalidInput
from app.models import Conversation, StudioClass

DEMO_NOTICE = "Demo site: this is saved for this demo only and is not a real booking."


def _agreed_details(db: Session, conversation_id: str | None) -> dict[str, Any] | None:
    """The details last read back to the visitor, if they have written since and nothing was booked with them."""
    conv = db.get(Conversation, conversation_id) if conversation_id else None
    visitor_replied = False
    for message in reversed(conv.messages if conv else []):
        if message.role == "user":
            visitor_replied = True
        if message.role != "tool":
            continue
        try:
            result = json.loads(message.content.get("content") or "")
        except ValueError:
            continue
        if not isinstance(result, dict):
            continue
        if result.get("booked"):
            return None
        if result.get("needs_confirmation"):
            return result["details"] if visitor_replied else None
    return None


def _same(a: dict[str, Any], b: dict[str, Any]) -> bool:
    def key(d: dict[str, Any]) -> tuple[Any, ...]:
        return d["class_id"], d["name"].casefold(), d["contact"].casefold(), d["spots"]

    return key(a) == key(b)


def _describe(row: StudioClass) -> dict[str, Any]:
    assert row.starts_at is not None
    return {
        "style": row.style,
        "coaches": row.coaches,
        "date": row.starts_at.strftime("%a, %b ") + str(row.starts_at.day),
        "time": row.starts_at.strftime("%I:%M %p").lstrip("0"),
        "price_php": row.price_php,
    }


def book_class(db: Session, conversation_id: str | None, now: datetime, args: dict[str, Any]) -> dict[str, Any]:
    missing = [k for k in ("class_id", "name", "contact") if not args.get(k)]
    if missing:
        return {"error": "missing fields", "missing": missing}
    try:
        class_id = int(args["class_id"])
    except (TypeError, ValueError, OverflowError):
        return {"error": "class_id must be a number from search_classes"}
    spots = args.get("spots", 1)
    try:
        row, name, contact, count = class_bookings.check(
            db, class_id, str(args["name"]), str(args["contact"]), spots, now, max_spots=class_bookings.MAX_SPOTS_ONLINE
        )
        details = {"class_id": class_id, "name": name, "contact": contact, "spots": count}
        agreed = _agreed_details(db, conversation_id)
        if agreed is None or not _same(agreed, details):
            return {
                "needs_confirmation": True,
                "booked": False,
                "details": details,
                "class": _describe(row),
                "instruction": (
                    "Nothing is booked yet. Read these details back to the visitor and ask if you should book it. "
                    "If they say yes, call book_class again with exactly the same details."
                ),
            }
        booking = class_bookings.create(
            db, class_id, name, contact, count, now, source="chat", max_spots=class_bookings.MAX_SPOTS_ONLINE
        )
    except InvalidInput as exc:
        return {"error": str(exc), "booked": False}
    left = class_bookings.spots_left(row, class_bookings.booked_spots(db, [class_id]).get(class_id, 0))
    return {
        "booked": True,
        "reference": booking.id,
        "details": details,
        "class": _describe(row),
        "spots_left": left,
        "notice": DEMO_NOTICE,
    }
