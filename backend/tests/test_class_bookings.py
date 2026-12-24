"""Booking spots in a class: capacity, who may book, and what the site and the assistant see."""

import json
from datetime import datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app import db as app_db
from app.api import class_bookings as public_bookings
from app.chat.tools import ToolContext, run_tool
from app.manage import class_bookings, classes, coaches
from app.manage.errors import InvalidInput
from app.models import ClassBooking
from app.ratelimit import RateLimiter
from tests.conftest import NOW
from tests.test_manage_classes import form, ids


@pytest.fixture
def row(db):
    return classes.create(db, form(db, capacity="3"))  # Thu 24 Dec, 6:30 PM


def book(db, row, contact="ana@example.com", spots=1, now=NOW):
    return class_bookings.create(db, row.id, "Ana", contact, spots, now, "web", max_spots=5)


def test_spots_run_out_and_come_back_when_cancelled(db, row):
    first = book(db, row, spots=2)
    with pytest.raises(InvalidInput, match="Only 1 spot left"):
        book(db, row, "ben@example.com", spots=2)
    book(db, row, "ben@example.com")
    with pytest.raises(InvalidInput, match="full"):
        book(db, row, "cat@example.com")
    class_bookings.remove(db, first.id)
    assert book(db, row, "cat@example.com", spots=2)


def test_who_cannot_book(db, row):
    with pytest.raises(InvalidInput, match="already started"):
        book(db, row, now=datetime(2026, 12, 24, 18, 30))
    with pytest.raises(InvalidInput, match="up to 5"):
        book(db, row, spots=6)
    for bad in (0, -1):
        with pytest.raises(InvalidInput):
            book(db, row, spots=bad)
    book(db, row)
    with pytest.raises(InvalidInput, match="already a booking"):
        book(db, row, "ANA@example.com")


def test_a_class_without_capacity_is_not_bookable(synced_db):
    row = classes.upcoming(synced_db, NOW.date())[0]
    with pytest.raises(InvalidInput, match="can't be booked online"):
        book(synced_db, row)


def test_booked_spots_protect_the_class(db, row):
    b = book(db, row, spots=2)
    with pytest.raises(InvalidInput, match="2 spots are already booked"):
        classes.update(db, row.id, form(db, capacity="1"))
    with pytest.raises(InvalidInput, match="cancel their bookings first"):
        classes.remove(db, row.id)
    class_bookings.remove(db, b.id)
    classes.remove(db, row.id)


def test_the_assistant_sees_live_spots_but_not_who_booked(db, row):
    book(db, row, spots=2)
    args = {"date_from": "2026-12-24", "date_to": "2026-12-24"}
    out, _ = run_tool(ToolContext(db=db, conversation_id=None, now=NOW), "search_classes", args)
    found = json.loads(out)["classes"][0]
    assert (found["capacity"], found["spots_left"]) == (3, 1)
    assert "ana@example.com" not in out


# --- HTTP ----------------------------------------------------------------------


def test_visitor_books_and_the_owner_sees_it(owner, db, row):
    res = owner.post(f"/api/v1/public/classes/{row.id}/bookings", json={"name": "Ana", "contact": "@ana", "spots": 2})
    assert res.status_code == 201, res.text
    assert res.json()["spots_left"] == 1

    shown = next(c for w in owner.get("/api/v1/public/classes").json()["weeks"] for d in w["days"] for c in d["classes"] if c["id"] == row.id)
    assert (shown["capacity"], shown["spots_left"]) == (3, 1)

    listed = owner.get("/api/v1/owner/class-bookings").json()
    assert [(b["name"], b["contact"], b["spots"], b["source"]) for b in listed] == [("Ana", "@ana", 2, "web")]
    assert next(c for c in owner.get("/api/v1/owner/classes").json() if c["id"] == row.id)["booked"] == 2
    assert owner.get("/api/v1/owner/summary").json()["class_bookings"] == 2
    assert owner.delete(f"/api/v1/owner/class-bookings/{listed[0]['id']}").status_code == 204
    assert owner.get("/api/v1/owner/class-bookings").json() == []


def test_owner_can_add_a_booking(owner, row):
    res = owner.post("/api/v1/owner/class-bookings", json={"class_id": row.id, "name": "Walk-in", "contact": "0900 000 0000", "spots": "1"})
    assert res.status_code == 201 and res.json()["source"] == "owner"


def test_booking_lists_and_coaches_need_the_owner(client):
    assert client.get("/api/v1/owner/class-bookings").status_code == 401
    assert client.get("/api/v1/owner/coaches").status_code == 401


def test_booking_is_rate_limited(client, row, monkeypatch):
    monkeypatch.setattr(public_bookings, "limiter", RateLimiter(1, 100))
    url = f"/api/v1/public/classes/{row.id}/bookings"
    assert client.post(url, json={"name": "A", "contact": "a"}).status_code == 201
    assert client.post(url, json={"name": "B", "contact": "b"}).status_code == 429


def test_a_nearly_full_class_does_not_reveal_who_booked(client, row):
    url = f"/api/v1/public/classes/{row.id}/bookings"
    assert client.post(url, json={"name": "Ana", "contact": "@ana", "spots": 2}).status_code == 201
    known, unknown = (client.post(url, json={"name": "X", "contact": c, "spots": 5}).json() for c in ("@ana", "@someone"))
    assert known == unknown


# --- Coach profiles --------------------------------------------------------------


def test_a_loaded_schedule_gives_every_coach_a_profile(synced_db):
    assert {"MAVI", "NIKKO", "SOLEIL"} <= {c.name for c in coaches.all_(synced_db)}


def test_renaming_a_coach_renames_their_classes(db, row):
    bea = ids(db, "BEA")[0]
    coaches.update(db, bea, coaches.CoachInput("Bea Cruz"))
    db.refresh(row)
    assert row.coaches == ["Bea Cruz", "KAI"] and row.coach_raw == "Bea Cruz x KAI"


def test_coach_names_are_unique_and_teaching_coaches_stay(db, row):
    with pytest.raises(InvalidInput, match="already a coach"):
        coaches.create(db, coaches.CoachInput("bea"))
    with pytest.raises(InvalidInput, match="1 upcoming class"):
        coaches.remove(db, ids(db, "KAI")[0], NOW)
    coaches.remove(db, ids(db, "KAI")[0], datetime(2026, 12, 25))


# --- Older databases ---------------------------------------------------------------


def test_an_older_database_gets_the_capacity_column_once():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    app_db.configure(eng)
    app_db.init_db()
    with eng.begin() as c:
        c.execute(text("ALTER TABLE classes DROP COLUMN capacity"))
        c.execute(text(
            "INSERT INTO classes (shopify_variant_id, shopify_product_id, product_handle, product_url, coach_raw, title_raw, coaches, is_collab,"
            " parse_ok, first_seen_at, last_seen_at) VALUES (1, 1, 'a', '', 'A', 'A', '[]', 0, 1, '2026-01-01', '2026-01-01')"
        ))
    app_db.init_db()
    with eng.begin() as c:
        assert c.execute(text("SELECT capacity FROM classes")).scalar() == app_db.STARTER_CLASS_CAPACITY
        c.execute(text("UPDATE classes SET capacity = NULL"))
    app_db.init_db()  # a later start leaves the owner's data alone
    with eng.begin() as c:
        assert c.execute(text("SELECT capacity FROM classes")).scalar() is None
    eng.dispose()
