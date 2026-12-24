"""Turn owner form text into typed values, raising InvalidInput with a readable message."""

import math
from datetime import date, datetime, time

from app.manage.errors import InvalidInput


def text(value: str | None, field: str, *, required: bool = False, limit: int = 500) -> str | None:
    cleaned = (value or "").strip()
    if required and not cleaned:
        raise InvalidInput(f"{field} is required.")
    if len(cleaned) > limit:
        raise InvalidInput(f"{field} must be at most {limit} characters.")
    return cleaned or None


def day(value: str | None, field: str, *, required: bool = True) -> date | None:
    cleaned = (value or "").strip()
    if not cleaned:
        if required:
            raise InvalidInput(f"{field} is required.")
        return None
    try:
        return date.fromisoformat(cleaned)
    except ValueError:
        raise InvalidInput(f"{field} must be a date like 2027-01-16.") from None


def clock(value: str | None, field: str, *, required: bool = True) -> time | None:
    cleaned = (value or "").strip().upper()
    if not cleaned:
        if required:
            raise InvalidInput(f"{field} is required.")
        return None
    for fmt in ("%H:%M", "%I:%M %p", "%I:%M%p", "%I %p", "%I%p"):
        try:
            return datetime.strptime(cleaned, fmt).time()
        except ValueError:
            continue
    raise InvalidInput(f"{field} must be a time like 19:00 or 7:00 PM.")


def number(value: str | None, field: str, *, required: bool = False, minimum: float = 0, integer: bool = False) -> float | int | None:
    cleaned = (value or "").strip().replace(",", "").replace("₱", "")
    if not cleaned:
        if required:
            raise InvalidInput(f"{field} is required.")
        return None
    try:
        parsed = float(cleaned)
    except ValueError:
        raise InvalidInput(f"{field} must be a number.") from None
    if not math.isfinite(parsed):  # Python reads "nan" and "inf" as numbers
        raise InvalidInput(f"{field} must be a number.")
    if parsed < minimum:
        raise InvalidInput(f"{field} must be at least {minimum:g}.")
    if integer:
        if not parsed.is_integer():
            raise InvalidInput(f"{field} must be a whole number.")
        return int(parsed)
    return parsed
