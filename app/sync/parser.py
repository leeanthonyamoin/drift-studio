"""Turn a Shopify product + variant into a Class, without guessing.

The studio lists each class as a product (title = coach, e.g. "MAVI" or
"NIKKO x SOLEIL") with one variant per class, titled like:

    ZUMBA | DEC 21 MON (7:00PM)
    DANCE WORKSHOP (COLLAB CLASS) 'AFTERGLOW CITY' | DEC 26 SAT (5:00PM)

The year is not printed, so it is inferred: the year (near the variant's
created_at) in which that month/day falls on the printed weekday. If the
title does not match, or no year matches the weekday, the class is stored
with parse_ok=False and never shown to visitors.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime

MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUNE": 6,
    "JUL": 7, "JULY": 7, "AUG": 8, "SEP": 9, "SEPT": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}
WEEKDAYS = {
    "MON": 0, "TUE": 1, "TUES": 1, "WED": 2, "THU": 3, "THUR": 3, "THURS": 3,
    "FRI": 4, "SAT": 5, "SUN": 6,
}

VARIANT_RE = re.compile(
    r"""^(?P<left>.+?)\s*\|\s*
        (?P<mon>[A-Za-z]{3,5})\.?\s+(?P<day>\d{1,2})\s+
        (?P<wd>[A-Za-z]{3,5})\d*\s*
        \(\s*(?P<h>\d{1,2}):(?P<m>\d{2})\s*(?P<ampm>[AaPp][Mm])\s*\)\s*$""",
    re.VERBOSE,
)
PIECE_RE = re.compile(r"['‘’\"“”](?P<piece>[^'‘’\"“”]+)['‘’\"“”]")
RENTAL_VARIANT_RE = re.compile(r"^\d+(\.\d+)?\s*hrs?$", re.IGNORECASE)
COACH_SPLIT_RE = re.compile(r"\s+[xX]\s+")


@dataclass
class ParsedClass:
    ok: bool
    error: str | None = None
    coaches: list[str] = field(default_factory=list)
    is_collab: bool = False
    style: str | None = None
    piece: str | None = None
    starts_at: datetime | None = None


def is_rental_product(product_title: str, variant_title: str) -> bool:
    return "RENTAL" in product_title.upper() or bool(RENTAL_VARIANT_RE.match(variant_title.strip()))


def split_coaches(product_title: str) -> list[str]:
    return [c.strip() for c in COACH_SPLIT_RE.split(product_title.strip()) if c.strip()]


def _clean_style(left: str) -> str | None:
    text = PIECE_RE.sub(" ", left)
    text = re.sub(r"\(\s*COLLAB\s+CLASS\s*\)", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bCOLLAB\s+CLASS\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bCLASS\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    text = re.sub(r"\s+", " ", text).strip(" -|")
    return text or None


def infer_year(month: int, day: int, weekday: int, anchor: date) -> int | None:
    """Pick the year closest to `anchor` in which month/day falls on `weekday`."""
    candidates = []
    for year in (anchor.year - 1, anchor.year, anchor.year + 1):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if d.weekday() == weekday:
            candidates.append((abs((d - anchor).days), year))
    if not candidates:
        return None
    distance, year = min(candidates)
    return year if distance <= 200 else None


def parse_variant(product_title: str, variant_title: str, anchor: date) -> ParsedClass:
    coaches = split_coaches(product_title)
    m = VARIANT_RE.match(variant_title.strip())
    if not m:
        return ParsedClass(ok=False, error="title does not match 'STYLE | MON DD DAY (H:MM AM)'", coaches=coaches)

    month = MONTHS.get(m["mon"].upper())
    weekday = WEEKDAYS.get(m["wd"].upper())
    if month is None:
        return ParsedClass(ok=False, error=f"unknown month '{m['mon']}'", coaches=coaches)
    if weekday is None:
        return ParsedClass(ok=False, error=f"unknown weekday '{m['wd']}'", coaches=coaches)

    hour, minute = int(m["h"]), int(m["m"])
    if not (1 <= hour <= 12 and 0 <= minute < 60):
        return ParsedClass(ok=False, error="invalid time", coaches=coaches)
    if m["ampm"].upper() == "PM" and hour != 12:
        hour += 12
    if m["ampm"].upper() == "AM" and hour == 12:
        hour = 0

    year = infer_year(month, int(m["day"]), weekday, anchor)
    if year is None:
        return ParsedClass(ok=False, error="no nearby year where the date falls on the printed weekday", coaches=coaches)

    left = m["left"]
    piece_match = PIECE_RE.search(left)
    is_collab = len(coaches) > 1 or "COLLAB" in left.upper()
    return ParsedClass(
        ok=True,
        coaches=coaches,
        is_collab=is_collab,
        style=_clean_style(left),
        piece=piece_match["piece"].strip() if piece_match else None,
        starts_at=datetime(year, month, int(m["day"]), hour, minute),
    )
