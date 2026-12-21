"""Load data/studio.json into the fact tables (idempotent: replaces all facts).

Values equal to "TODO_VERIFY", and objects shaped {"value": ..., "verified": false},
become Unverified Facts: stored with verified=False / NULL so the query layer
never hands them to the model.
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import Camp, CampClass, Faq, Policy, Space, StudioFact, Venue

TODO = "TODO_VERIFY"
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "studio.json"


def is_known(value: Any) -> bool:
    if value is None or value == TODO:
        return False
    if isinstance(value, dict) and value.get("verified") is False:
        return False
    return True


def _known_or_none(value: Any) -> Any:
    return value if is_known(value) else None


def _date(value: Any) -> date | None:
    return date.fromisoformat(value) if is_known(value) else None


def load_studio_json(path: Path = DEFAULT_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def seed(db: Session, data: dict[str, Any]) -> dict[str, int]:
    for model in (CampClass, Camp, Policy, Space, Venue, Faq, StudioFact):
        db.execute(delete(model))

    facts = 0
    for section in ("studio", "location", "contact", "classes"):
        block = data.get(section, {})
        source = block.get("source") or block.get("how_to_book_source")
        for key, value in block.items():
            if key in ("source", "how_to_book_source", "data_source"):
                continue
            db.add(
                StudioFact(
                    key=f"{section}.{key}",
                    value=_known_or_none(value),
                    verified=is_known(value),
                    source_url=source,
                )
            )
            facts += 1

    for v in data.get("venues", []):
        unknown = [k for k, val in v.items() if val == TODO]
        venue = Venue(
            id=v["id"],
            name=v["name"],
            address=_known_or_none(v.get("address")),
            open_time=v.get("hours", {}).get("open"),
            close_time=v.get("hours", {}).get("close"),
            days=v.get("hours", {}).get("days"),
            min_booking_hours=v.get("minimum_booking_hours"),
            min_notice_hours=v.get("minimum_notice_hours"),
            booking_url=_known_or_none(v.get("booking_url")),
            source_url=v.get("source"),
            unknown=unknown,
        )
        db.add(venue)
        for i, s in enumerate(v.get("spaces", [])):
            capacity = s.get("max_capacity_pax", s.get("approx_capacity_pax"))
            db.add(
                Space(
                    id=s["id"],
                    venue_id=v["id"],
                    position=i,
                    name=s["name"],
                    label=s.get("label"),
                    size_sqm=_known_or_none(s.get("size_sqm")),
                    rate_php_per_hour=_known_or_none(s.get("rate_php_per_hour")),
                    capacity_pax=_known_or_none(capacity),
                    capacity_is_max="max_capacity_pax" in s,
                )
            )

    db.flush()

    rp = data.get("rental_policies", {})
    src = rp.get("source")
    policies = 0

    def add_policy(topic: str, body: str, pos: int = 0) -> None:
        nonlocal policies
        db.add(Policy(venue_id=None, topic=topic, position=pos, body=body, source_url=src))
        policies += 1

    if rp.get("permitted_online_uses"):
        add_policy("permitted_use", "Online bookings are for: " + ", ".join(rp["permitted_online_uses"]) + ".")
    for topic in ("events", "short_notice", "payment", "revocation"):
        if is_known(rp.get(topic)):
            add_policy(topic, rp[topic])
    for i, row in enumerate(rp.get("cancellation", [])):
        add_policy("cancellation", f"{row['notice']}: {row['result']}", i)
    for i, line in enumerate(rp.get("rescheduling", [])):
        add_policy("rescheduling", line, i)
    for i, line in enumerate(rp.get("studio_use", [])):
        add_policy("studio_use", line, i)
    for i, line in enumerate(rp.get("inclusions", [])):
        add_policy("inclusions", line, i)
    for topic in ("payment_methods", "security_deposit", "cleaning_fee"):
        db.add(StudioFact(key=f"rental.{topic}", value=_known_or_none(rp.get(topic)), verified=is_known(rp.get(topic))))
        facts += 1

    for c in data.get("camps", []):
        unknown = [k for k, val in c.items() if val == TODO]
        db.add(
            Camp(
                id=c["id"],
                name=c["name"],
                description=c.get("description"),
                status=c.get("status", "upcoming"),
                start_date=_date(c.get("overall_start")),
                end_date=_date(c.get("overall_end")),
                year_inferred=bool(c.get("year_inferred")),
                format=c.get("format"),
                page_url=c.get("page_url"),
                unknown=unknown,
            )
        )
        db.flush()
        for s in c.get("sessions", []):
            price = s.get("listed_installment_php")
            price_value = price.get("value") if isinstance(price, dict) else _known_or_none(price)
            notes = " ".join(x for x in (s.get("title_note"), s.get("coach_note")) if x) or None
            db.add(
                CampClass(
                    camp_id=c["id"],
                    title=s["title"],
                    coaches=s.get("coaches", []),
                    is_collab=s.get("kind") == "collab",
                    style=s.get("style"),
                    level=s.get("level"),
                    weekday=s.get("weekday"),
                    start_time=s.get("start"),
                    end_time=s.get("end"),
                    first_date=_date(s.get("first_date")),
                    last_date=_date(s.get("last_date")),
                    listed_price_php=price_value,
                    price_verified=is_known(price),
                    notes=notes,
                )
            )

    for f in data.get("faqs", []):
        db.add(
            Faq(
                id=f["id"],
                question=f["question"],
                answer=_known_or_none(f.get("answer")),
                verified=is_known(f.get("answer")),
                source_url=f.get("source"),
                handoff_reason=f.get("handoff"),
                note=f.get("note"),
            )
        )

    db.commit()
    return {"facts": facts, "venues": len(data.get("venues", [])), "policies": policies}
