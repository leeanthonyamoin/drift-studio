"""Find, export or delete everything stored about one person, for a privacy request.

    python -m scripts.person_data "ana@example.com"            # prints it as JSON
    python -m scripts.person_data "ana@example.com" --delete   # prints it, asks, then deletes it

Matches the whole contact on class bookings and rental requests, and the text anywhere in chats
and rental bookings. A matching chat is deleted whole. Check the list first: it may hold others' details.
"""

import argparse
import json
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db import init_db, session_factory
from app.models import Booking, ClassBooking, Conversation, Lead


def find(db: Session, contact: str) -> list[Any]:
    wanted = contact.strip().lower()
    if len(wanted) < 5:
        raise SystemExit("Give the full contact, at least 5 characters.")

    # Compared in Python: a chat message is stored as JSON, which escapes text differently in each database.
    def mentions(value: Any) -> bool:
        return wanted in json.dumps(value, ensure_ascii=False).lower()

    leads = list(db.scalars(select(Lead).where(func.lower(Lead.contact) == wanted)))
    chats = [c for c in db.scalars(select(Conversation)) if any(mentions(m.content) for m in c.messages)]
    ids = {c.id for c in chats}
    chats += [c for c in {lead.conversation for lead in leads if lead.conversation} if c.id not in ids]
    leads += [lead for c in chats for lead in c.leads if lead not in leads]
    rentals = db.scalars(select(Booking).where(or_(Booking.note.is_not(None), Booking.booked_for.is_not(None))))
    lead_ids = {lead.id for lead in leads}
    return [
        *db.scalars(select(ClassBooking).where(func.lower(ClassBooking.contact) == wanted)),
        *(b for b in rentals if b.lead_id in lead_ids or mentions([b.booked_for, b.note])),
        *leads,
        *chats,
    ]


def export(rows: list[Any]) -> str:
    out = []
    for row in rows:
        data = {c.name: getattr(row, c.name) for c in row.__table__.columns}
        if isinstance(row, Conversation):
            data["messages"] = [m.content for m in row.messages]
        out.append({"table": row.__tablename__, **data})
    return json.dumps(out, indent=2, default=str)  # ASCII only: a Windows console can't print everything


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("contact")
    parser.add_argument("--delete", action="store_true")
    args = parser.parse_args()
    init_db()
    with session_factory()() as db:
        rows = find(db, args.contact)
        print(export(rows))
        if not args.delete or not rows:
            return
        if input(f"Delete these {len(rows)} records for good? Type yes: ").strip().lower() != "yes":
            raise SystemExit("Nothing was deleted.")
        for row in rows:
            db.delete(row)
        db.commit()
        print(f"Deleted {len(rows)} records.")


if __name__ == "__main__":
    main()
