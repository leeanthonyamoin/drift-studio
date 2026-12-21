"""Delete stored conversations and leads (personal data).

    python -m scripts.purge --older-than-days 30
    python -m scripts.purge --all
"""

import argparse
from datetime import timedelta

from sqlalchemy import delete

from app.db import init_db, session_factory
from app.models import Conversation, Lead, Message, utcnow


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--older-than-days", type=int)
    group.add_argument("--all", action="store_true")
    args = parser.parse_args()
    init_db()
    with session_factory()() as db:
        if args.all:
            leads = db.execute(delete(Lead)).rowcount
            db.execute(delete(Message))
            convs = db.execute(delete(Conversation)).rowcount
        else:
            cutoff = utcnow() - timedelta(days=args.older_than_days)
            old = [c.id for c in db.query(Conversation).filter(Conversation.last_message_at < cutoff)]
            leads = db.execute(delete(Lead).where(Lead.created_at < cutoff)).rowcount
            db.execute(delete(Message).where(Message.conversation_id.in_(old)))
            convs = db.execute(delete(Conversation).where(Conversation.id.in_(old))).rowcount
        db.commit()
    print(f"Deleted {convs} conversations and {leads} leads.")


if __name__ == "__main__":
    main()
