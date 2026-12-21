"""FAQ editor: the questions and answers the assistant can quote.

A question with no answer is kept as an Unverified Fact: the assistant knows
people ask it, and hands off instead of guessing.
"""

import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.manage import parsing
from app.manage.errors import InvalidInput
from app.models import Faq


@dataclass
class FaqInput:
    question: str
    answer: str | None = None


def all_(db: Session) -> list[Faq]:
    return list(db.scalars(select(Faq).order_by(Faq.verified.desc(), Faq.question)))


def _slug(db: Session, question: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", question.lower()).strip("-")[:70] or "faq"
    slug, n = base, 2
    while db.get(Faq, slug) is not None:
        slug, n = f"{base}-{n}", n + 1
    return slug


def _apply(row: Faq, data: FaqInput) -> None:
    row.question = parsing.text(data.question, "Question", required=True, limit=300)
    row.answer = parsing.text(data.answer, "Answer", limit=2000)
    row.verified = row.answer is not None


def create(db: Session, data: FaqInput) -> Faq:
    row = Faq(id="tmp", question="")
    _apply(row, data)
    row.id = _slug(db, row.question)
    db.add(row)
    db.commit()
    return row


def update(db: Session, faq_id: str, data: FaqInput) -> Faq:
    row = db.get(Faq, faq_id)
    if row is None:
        raise InvalidInput("That FAQ no longer exists.")
    _apply(row, data)
    db.commit()
    return row


def remove(db: Session, faq_id: str) -> None:
    row = db.get(Faq, faq_id)
    if row is None:
        raise InvalidInput("That FAQ no longer exists.")
    db.delete(row)
    db.commit()
