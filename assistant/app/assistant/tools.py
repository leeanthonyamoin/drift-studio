"""The tools the model may call: names, descriptions and argument schemas.

The backend (backend/app/chat/tools.py) runs them against the
database; this service only describes them. Both sides must agree on the names.
Tool order is fixed so the request prefix stays byte-identical (prompt caching).
"""

from typing import Any

# Allowed values the backend also checks.
STUDIO_TOPICS = ("location", "contact", "social", "hours", "class_booking", "about")
POLICY_TOPICS = (
    "permitted_use", "events", "short_notice", "payment", "cancellation", "rescheduling", "studio_use", "inclusions", "revocation",
)
HANDOFF_REASONS = ("payment", "complaint", "refund", "special_request", "event", "short_notice", "unclear")
ONLINE_PURPOSES = ("dance_rehearsal", "photo_shoot", "video_shoot")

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
            "properties": {"topic": {"type": "string", "enum": list(STUDIO_TOPICS)}},
            "required": ["topic"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_classes",
        "description": (
            "Find upcoming regular dance Classes between two dates (inclusive), with coach, style, time, "
            "price, capacity and spots left right now. Use for 'who is teaching this week', 'how much is a class', "
            "'is there a slot left', 'is the class full', "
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
        "name": "book_class",
        "description": (
            "Book spots in one Class for the visitor. Needs class_id (from search_classes), and the name and contact the "
            "visitor gave. The first call books nothing: it returns the details to read back. After the visitor says yes, "
            "call it again with exactly the same details to book. Not for rentals."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "class_id": {"type": "integer", "description": "From search_classes"},
                "name": {"type": "string"},
                "contact": {"type": "string", "description": "Mobile number or email"},
                "spots": {"type": "integer", "minimum": 1, "maximum": 5, "description": "How many people, 1 if they didn't say"},
            },
            "required": ["class_id", "name", "contact", "spots"],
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
            "properties": {"topic": {"type": "string", "enum": list(POLICY_TOPICS)}},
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
                "purpose": {"type": "string", "enum": [*ONLINE_PURPOSES, "event", "other"]},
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
                "reason": {"type": "string", "enum": list(HANDOFF_REASONS)},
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
