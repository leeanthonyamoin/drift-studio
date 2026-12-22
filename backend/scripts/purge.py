"""Delete stored conversations, leads and class bookings (personal data).

    python -m scripts.purge --older-than-days 30
    python -m scripts.purge --all
"""

import argparse
from datetime import timedelta

from sqlalchemy import delete

from app.db import init_db, session_factory
from app.models import ClassBooking, Conversation, Lead, Message, StudioClass, utcnow


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--older-than-days", type=int)
    group.add_argument("--all", action="store_true")
    args = parser.parse_args()
    init_db()
    with session_factory()() as db:
        if args.all:
            booked = db.execute(delete(ClassBooking)).rowcount
            leads = db.execute(delete(Lead)).rowcount
            db.execute(delete(Message))
            convs = db.execute(delete(Conversation)).rowcount
        else:
            cutoff = utcnow() - timedelta(days=args.older_than_days)
            old = [c.id for c in db.query(Conversation).filter(Conversation.last_message_at < cutoff)]
            # By class date, not booking date: a booking for a class still to come is needed.
            past = [c.id for c in db.query(StudioClass).filter(StudioClass.starts_at < cutoff)]
            booked = db.execute(delete(ClassBooking).where(ClassBooking.class_id.in_(past))).rowcount
            leads = db.execute(delete(Lead).where(Lead.created_at < cutoff)).rowcount
            db.execute(delete(Message).where(Message.conversation_id.in_(old)))
            convs = db.execute(delete(Conversation).where(Conversation.id.in_(old))).rowcount
        db.commit()
    print(f"Deleted {convs} conversations, {leads} leads and {booked} class bookings.")


if __name__ == "__main__":
    main()
