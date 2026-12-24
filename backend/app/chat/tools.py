"""Runs the tools the assistant asks for. The tool definitions (names, descriptions,
argument schemas) live in assistant/app/assistant/tools.py; this module only executes them.

TOOL_NAMES must match the assistant's tool list. A name the assistant sends that is
not here comes back to it as an error, so a mismatch shows up in the chat, not as a crash.
"""

import json
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.chat import class_booking, handoff
from app.facts import queries
from app.manage import announcements, bookings


@dataclass
class ToolContext:
    db: Session
    conversation_id: str | None
    now: datetime  # studio-local, naive


Handler = Callable[[ToolContext, dict[str, Any]], dict[str, Any]]


def _booked_times(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    try:
        on = date.fromisoformat(str(args.get("date", "")))
    except ValueError:
        return {"error": "date must be YYYY-MM-DD"}
    return {
        "date": on.isoformat(),
        "booked": bookings.booked_times(ctx.db, on, args.get("space_id") or None),
        "note": "Only booked times are listed. Never say a time is free or available; staff confirm availability.",
    }


def _announcements(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "announcements": [
            {"message": n.message, "until": n.ends_on.isoformat() if n.ends_on else None}
            for n in announcements.active(ctx.db, ctx.now.date())
        ]
    }


HANDLERS: dict[str, Handler] = {
    "get_studio_info": lambda c, a: queries.get_studio_info(c.db, a.get("topic", "")),
    "search_classes": lambda c, a: queries.search_classes(
        c.db, c.now, a.get("date_from"), a.get("date_to"), a.get("coach"), a.get("style")
    ),
    "book_class": lambda c, a: class_booking.book_class(c.db, c.conversation_id, c.now, a),
    "get_camps": lambda c, a: queries.get_camps(c.db, c.now.date(), a.get("status")),
    "get_rental_info": lambda c, a: queries.get_rental_info(c.db, a.get("venue_id"), a.get("pax")),
    "estimate_rental_cost": lambda c, a: queries.estimate_rental_cost(c.db, a.get("space_id", ""), float(a.get("hours", 0))),
    "get_rental_policies": lambda c, a: queries.get_rental_policies(c.db, a.get("topic")),
    "get_faq": lambda c, a: queries.get_faq(c.db, a.get("query", "")),
    "save_rental_inquiry": lambda c, a: handoff.save_rental_inquiry(c.db, c.conversation_id, c.now, a),
    "handoff_to_staff": lambda c, a: handoff.handoff_to_staff(c.db, c.conversation_id, a),
    "get_booked_times": _booked_times,
    "get_announcements": _announcements,
}
TOOL_NAMES = tuple(HANDLERS)


def run_tool(ctx: ToolContext, name: str, args: Any) -> tuple[str, bool]:
    """Run one tool. Returns (JSON text for the tool message, is_error)."""
    handler = HANDLERS.get(name)
    if handler is None:
        return json.dumps({"error": f"unknown tool {name}"}), True
    if not isinstance(args, dict):
        return json.dumps({"error": "tool input must be an object"}), True
    try:
        result = handler(ctx, args)
    except (TypeError, ValueError, OverflowError) as exc:
        ctx.db.rollback()
        return json.dumps({"error": f"invalid input: {exc}"}), True
    return json.dumps(result, ensure_ascii=False, default=str), "error" in result


def run_tool_call(ctx: ToolContext, call: dict[str, Any]) -> str:
    """Run one OpenAI-format tool call ({"id", "function": {"name", "arguments"}})."""
    fn = call.get("function") or {}
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except json.JSONDecodeError:
        return json.dumps({"error": "arguments were not valid JSON"})
    output, _ = run_tool(ctx, str(fn.get("name", "")), args)
    return output
