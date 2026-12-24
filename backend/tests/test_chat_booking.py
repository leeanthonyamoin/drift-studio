"""Booking a class in the chat: nothing is saved until the visitor has seen the details and replied."""

import json

import pytest

from app.chat.service import ChatService, new_conversation
from app.config import Settings
from app.manage import classes
from app.models import ClassBooking
from tests.conftest import NOW, FakeAssistant, reply_turn, tool_turn
from tests.test_manage_classes import form, ids


@pytest.fixture
def row(db):
    return classes.create(db, form(db, capacity="3"))  # Thu 24 Dec, 6:30 PM


def details(row, **kw):
    return {"class_id": row.id, "name": "Ana", "contact": "ana@example.com", "spots": 2, **kw}


def ask(*args):
    return tool_turn(*(("book_class", a) for a in args))


def chat(db, *messages):
    """Send one visitor message per list of turns. Returns every tool result, in order."""
    fake = FakeAssistant([t for turns in messages for t in turns])
    svc, conv = ChatService(fake, Settings()), new_conversation(db)
    for _ in messages:
        svc.handle_message(db, conv, "a message", now=NOW)
    return [json.loads(m.content["content"]) for m in conv.messages if m.role == "tool"]


def test_booked_after_the_visitor_agrees(db, row):
    first, second = chat(db, [ask(details(row)), reply_turn("Book it?")], [ask(details(row)), reply_turn("Booked.")])
    assert first["needs_confirmation"] and not first["booked"]
    assert first["class"] == {"style": "OPEN STYLE (BEGINNER)", "coaches": ["BEA", "KAI"], "date": "Thu, Dec 24", "time": "6:30 PM", "price_php": 350}
    booking = db.query(ClassBooking).one()
    assert (booking.name, booking.contact, booking.spots, booking.source) == ("Ana", "ana@example.com", 2, "chat")
    assert second["booked"] and second["reference"] == booking.id and second["spots_left"] == 1


def test_the_model_cannot_agree_for_the_visitor(db, row):
    """Asking again in the same turn, or twice at once, is not a yes."""
    results = chat(db, [ask(details(row)), ask(details(row)), ask(details(row), details(row)), reply_turn("Book it?")])
    assert all(r["needs_confirmation"] for r in results) and db.query(ClassBooking).count() == 0


@pytest.mark.parametrize("change", [{"name": "Ben"}, {"contact": "ben@example.com"}, {"spots": 1}, {"class_id": "other"}])
def test_changed_details_need_a_new_yes(db, row, change):
    if "class_id" in change:
        change = {"class_id": classes.create(db, form(db, coach_ids=ids(db, "TRISH"))).id}
    results = chat(db, [ask(details(row)), reply_turn("Book it?")], [ask(details(row, **change)), reply_turn("Book this instead?")])
    assert results[-1]["needs_confirmation"] and db.query(ClassBooking).count() == 0


def test_one_yes_books_one_class(db, row):
    other = classes.create(db, form(db, coach_ids=ids(db, "TRISH")))
    results = chat(
        db,
        [ask(details(row), details(other)), reply_turn("Book both?")],
        [ask(details(other), details(row)), reply_turn("Booked one.")],
    )
    assert [r["booked"] for r in results] == [False, False, True, False]
    assert db.query(ClassBooking).one().class_id == other.id


def test_another_conversation_cannot_use_the_yes(db, row):
    chat(db, [ask(details(row)), reply_turn("Book it?")])
    (result,) = chat(db, [ask(details(row)), reply_turn("Book it?")])
    assert result["needs_confirmation"] and db.query(ClassBooking).count() == 0


@pytest.mark.parametrize(
    "bad, error",
    [
        ({"spots": 4}, "Only 3 spots left"),
        ({"spots": 6}, "up to 5"),
        ({"spots": 0}, "at least 1"),
        ({"class_id": 999}, "no longer on the schedule"),
        ({"class_id": "Zumba"}, "must be a number"),
        ({"name": ""}, "missing fields"),
        ({"contact": None}, "missing fields"),
    ],
)
def test_bad_details_are_refused_before_asking(db, row, bad, error):
    (result,) = chat(db, [ask(details(row, **bad)), reply_turn("Sorry.")])
    assert error in result["error"] and db.query(ClassBooking).count() == 0


def test_a_class_that_filled_up_meanwhile_is_refused(db, row):
    fake = FakeAssistant([ask(details(row)), reply_turn("Book it?"), ask(details(row)), reply_turn("Sorry, it's full.")])
    svc, conv = ChatService(fake, Settings()), new_conversation(db)
    svc.handle_message(db, conv, "book me", now=NOW)
    db.add(ClassBooking(class_id=row.id, name="Ben", contact="ben@example.com", spots=3))
    db.commit()
    assert svc.handle_message(db, conv, "yes", now=NOW).text == "Sorry, it's full."
    assert "full" in json.loads(fake.calls[-1][-1]["content"])["error"]
    assert db.query(ClassBooking).count() == 1
