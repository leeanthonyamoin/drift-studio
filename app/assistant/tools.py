"""Tool definitions for the LLM and the dispatcher that runs them.

Tool order is fixed so the request prefix stays byte-identical (prompt caching).
"""

import json
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.assistant import handoff
from app.facts import queries
from app.manage import announcements, bookings

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_studio_info",
        "description": (
            "Get facts about Drift Studio: location (address, map, parking), contact "
            "(Viber, contact form, email), social (Instagram, TikTok, Facebook), hours, class_booking "
            "(how to book a class, payment, cancellation, dress code, age rules) or about (what the studio offers)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"topic": {"type": "string", "enum": list(queries.STUDIO_TOPICS)}},
            "required": ["topic"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_classes",
        "description": (
            "Find upcoming regular dance Classes between two dates (inclusive), with coach, style, time, "
            "price and register link. Use for 'who is teaching this week', 'how much is a class', "
            "'any femme class on Saturday'. Defaults to the next 7 days. Max range 31 days."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "date_from": {"type": "string", "description": "YYYY-MM-DD, studio local date"},
                "date_to": {"type": "string", "description": "YYYY-MM-DD, studio local date"},
                "coach": {"type": "string", "description": "Coach name or part of it"},
                "style": {"type": "string", "description": "Style, e.g. femme, open style, kpop, kids"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_camps",
        "description": "Get dance Camps (multi-week programs), their coaches, styles, schedules and status.",
        "input_schema": {
            "type": "object",
            "properties": {"status": {"type": "string", "enum": ["upcoming", "running", "ended"]}},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_rental_info",
        "description": (
            "Get studio rental Venues and their Spaces with hourly rates, size, "
            "capacity, opening hours, minimum booking and notice. Pass pax to see which Spaces fit a group."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "venue_id": {"type": "string", "description": "Optional; leave out to list every Venue"},
                "pax": {"type": "integer", "minimum": 1},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "estimate_rental_cost",
        "description": "Compute rate x hours for one Space. Always use this instead of doing the math yourself.",
        "input_schema": {
            "type": "object",
            "properties": {
                "space_id": {"type": "string", "description": "From get_rental_info"},
                "hours": {"type": "number", "description": "Duration in hours, multiple of 0.5"},
            },
            "required": ["space_id", "hours"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_rental_policies",
        "description": "Get rental rules: permitted use, events, short notice, payment, cancellation, rescheduling, studio use, revocation.",
        "input_schema": {
            "type": "object",
            "properties": {"topic": {"type": "string", "enum": list(queries.POLICY_TOPICS)}},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_faq",
        "description": "Look up the studio's FAQ entries by keywords (e.g. 'food drinks', 'parking', 'refund').",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "save_rental_inquiry",
        "description": (
            "Save a Rental Inquiry for staff once you have ALL of: date, start_time, duration_hours, pax, "
            "purpose, name and contact. It does NOT book or hold a slot. Events and short-notice requests are "
            "turned into a handoff automatically."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "start_time": {"type": "string", "description": "24h HH:MM"},
                "duration_hours": {"type": "number"},
                "pax": {"type": "integer", "minimum": 1},
                "purpose": {"type": "string", "enum": [*handoff.ONLINE_PURPOSES, "event", "other"]},
                "purpose_detail": {"type": "string", "description": "Short description in the visitor's words"},
                "space_id": {"type": "string", "description": "Optional, from get_rental_info"},
                "name": {"type": "string"},
                "contact": {"type": "string", "description": "Mobile number, email or IG handle"},
            },
            "required": ["date", "start_time", "duration_hours", "pax", "purpose", "name", "contact"],
            "additionalProperties": False,
        },
    },
    {
        "name": "handoff_to_staff",
        "description": (
            "Pass the conversation to studio staff and log it as a Lead. Use for payment problems, complaints, "
            "refunds, special requests, or anything you cannot answer from tool results. Needs a contact: ask "
            "the visitor for their name and contact first; only set contact_declined=true if they refuse. "
            "For renting the studio (including events) use save_rental_inquiry instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "enum": list(handoff.HANDOFF_REASONS)},
                "question": {"type": "string", "description": "One-paragraph summary of what the visitor needs"},
                "name": {"type": "string"},
                "contact": {"type": "string", "description": "Mobile number, email or IG handle the visitor gave"},
                "contact_declined": {"type": "boolean", "description": "True only if the visitor said they'd rather not share a contact"},
            },
            "required": ["reason", "question"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_booked_times",
        "description": (
            "Get the times a Space is already booked on one date. Use before saving a rental inquiry or when a "
            "visitor asks if a time is open. A time NOT listed is not confirmed free: only staff can confirm."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "YYYY-MM-DD, studio local date"},
                "space_id": {"type": "string", "description": "Optional, from get_rental_info"},
            },
            "required": ["date"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_announcements",
        "description": "Get the studio's current notices (holiday hours, schedule changes, new workshops).",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]

TOOL_NAMES = {t["name"] for t in TOOLS}

# The same tools in OpenAI's Chat Completions function-tool format.
OPENAI_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]},
    }
    for t in TOOLS
]


@dataclass
class ToolContext:
    db: Session
    conversation_id: str | None
    now: datetime  # studio-local, naive


def _handlers() -> dict[str, Callable[[ToolContext, dict[str, Any]], dict[str, Any]]]:
    return {
        "get_studio_info": lambda c, a: queries.get_studio_info(c.db, a.get("topic", "")),
        "search_classes": lambda c, a: queries.search_classes(
            c.db, c.now, a.get("date_from"), a.get("date_to"), a.get("coach"), a.get("style")
        ),
        "get_camps": lambda c, a: queries.get_camps(c.db, c.now.date(), a.get("status")),
        "get_rental_info": lambda c, a: queries.get_rental_info(c.db, a.get("venue_id"), a.get("pax")),
        "estimate_rental_cost": lambda c, a: queries.estimate_rental_cost(c.db, a.get("space_id", ""), float(a.get("hours", 0))),
        "get_rental_policies": lambda c, a: queries.get_rental_policies(c.db, a.get("topic")),
        "get_faq": lambda c, a: queries.get_faq(c.db, a.get("query", "")),
        "save_rental_inquiry": lambda c, a: handoff.save_rental_inquiry(c.db, c.conversation_id, c.now, a),
        "handoff_to_staff": lambda c, a: handoff.handoff_to_staff(c.db, c.conversation_id, a),
        "get_booked_times": _booked_times,
        "get_announcements": lambda c, a: {
            "announcements": [
                {"message": n.message, "until": n.ends_on.isoformat() if n.ends_on else None}
                for n in announcements.active(c.db, c.now.date())
            ]
        },
    }


def _booked_times(ctx: "ToolContext", args: dict[str, Any]) -> dict[str, Any]:
    try:
        on = date.fromisoformat(str(args.get("date", "")))
    except ValueError:
        return {"error": "date must be YYYY-MM-DD"}
    return {
        "date": on.isoformat(),
        "booked": bookings.booked_times(ctx.db, on, args.get("space_id") or None),
        "note": "Only booked times are listed. Never say a time is free or available; staff confirm availability.",
    }


def run_tool(ctx: ToolContext, name: str, args: Any) -> tuple[str, bool]:
    """Run one tool. Returns (JSON text for the tool_result, is_error)."""
    if name not in TOOL_NAMES:
        return json.dumps({"error": f"unknown tool {name}"}), True
    if not isinstance(args, dict):
        return json.dumps({"error": "tool input must be an object"}), True
    try:
        result = _handlers()[name](ctx, args)
    except (TypeError, ValueError) as exc:
        ctx.db.rollback()
        return json.dumps({"error": f"invalid input: {exc}"}), True
    return json.dumps(result, ensure_ascii=False, default=str), "error" in result
