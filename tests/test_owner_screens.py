"""Home page, owner screens (login, rendering, form round trips) and widget files."""

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_db, session_factory
from app.main import create_app
from app.models import Booking, Faq, StudioClass, StudioFact
from app.pages import routes as page_routes
from app.pages.views import PAGES as VIEW_PAGES
from tests.conftest import NOW

AUTH = ("admin", "s3cret")
SAME = {"origin": "http://testserver"}
PAGES = ["/admin", "/admin/data", "/admin/classes", "/admin/bookings", "/admin/studio", "/admin/faqs", "/admin/announcements", "/admin/embed"]


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password", "s3cret")
    app = create_app(run_lifespan=False)

    def _db():
        s = session_factory()()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _db
    return TestClient(app)


def test_home_has_logo_four_buttons_login_and_widget(client):
    html = client.get("/").text
    assert "drift-wordmark-light.png" in html
    assert html.count('class="tile"') == 4
    for p in VIEW_PAGES:
        assert p.title in html and f'href="{p.href}"' in html
    assert 'class="login" href="/admin/classes"' in html
    assert '<script type="module" src="/static/widget/drift-chat.js"></script>' in html


def test_every_edit_link_points_to_a_real_owner_page():
    assert {p.edit_href for p in VIEW_PAGES} <= set(PAGES)


@pytest.mark.parametrize("page", VIEW_PAGES, ids=lambda p: p.key)
def test_view_pages_are_public_and_read_only(client, page):
    r = client.get(page.href)
    assert r.status_code == 200
    assert f'href="{page.edit_href}"' in r.text  # the edit button goes to the owner screen
    assert "<form" not in r.text or 'onsubmit="return false"' in r.text  # filters only, nothing posts


def test_classes_page_lists_upcoming_classes_by_day(synced_db, client, monkeypatch):
    monkeypatch.setattr(page_routes, "_now", lambda: NOW)
    html = client.get("/classes").text
    assert "This week" in html and "Next week" in html and "Dec 21 to Dec 27" in html
    assert 'data-day="2026-12-21"' in html and ">Today<" in html
    assert "All styles" in html and 'id="f-coach"' in html
    assert 'class="ticket"' in html and "₱" in html


def test_classes_page_without_classes_offers_the_assistant(client):
    html = client.get("/classes").text
    assert "No classes are on the schedule" in html and "data-ask=" in html


def test_view_pages_name_unconfirmed_facts_instead_of_guessing(client):
    with session_factory()() as s:
        s.merge(StudioFact(key="location.parking", value=None, verified=False))
        s.commit()
    html = client.get("/contact").text
    assert "Not confirmed yet" in html and "Parking" in html


def test_faq_page_shows_answers_and_waiting_questions(client):
    with session_factory()() as s:
        s.merge(Faq(id="t-yes", question="Is there a shower?", answer="Yes, one.", verified=True))
        s.merge(Faq(id="t-no", question="Can I bring a pet?", answer=None, verified=False))
        s.commit()
    html = client.get("/faqs").text
    assert "Is there a shower?" in html and "Yes, one." in html
    assert "Waiting for the studio" in html and "Can I bring a pet?" in html


@pytest.mark.parametrize("path", PAGES)
def test_owner_pages_need_login_and_render(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, auth=("admin", "nope")).status_code == 401
    assert client.get(path, auth=AUTH).status_code == 200


def test_widget_files_are_served(client):
    for f in ("drift-chat.js", "api.js", "history.js", "render.js", "panel.js", "widget.css"):
        assert client.get(f"/static/widget/{f}").status_code == 200


def post(client, path, data):
    return client.post(path, data=data, auth=AUTH, headers=SAME, follow_redirects=False)


def test_cross_site_owner_posts_are_blocked(client):
    assert client.post("/admin/faqs", data={"question": "x"}, auth=AUTH, headers={"origin": "https://evil.example"}).status_code == 403


def test_add_class_from_the_screen(client, db):
    r = post(client, "/admin/classes", {"coaches": "MAVI", "style": "ZUMBA", "class_date": "2026-12-30", "start_time": "09:00", "price_php": "200"})
    assert r.status_code == 303 and "ok=" in r.headers["location"]
    assert db.query(StudioClass).filter(StudioClass.coach_raw == "MAVI").count() == 1
    r = post(client, "/admin/classes", {"coaches": "MAVI", "style": "ZUMBA", "class_date": "bad", "start_time": "09:00", "price_php": "200"})
    assert "error=" in r.headers["location"]
    assert "Date must be a date" in client.get(r.headers["location"], auth=AUTH).text


def test_add_booking_and_book_a_request(client, db):
    r = post(client, "/admin/bookings", {"space_id": "hall-a", "booking_date": "2026-12-26", "start_time": "14:00", "end_time": "16:00", "booked_for": "Ana"})
    assert "ok=" in r.headers["location"] and db.query(Booking).count() == 1
    assert "Ana" in client.get("/admin/bookings", auth=AUTH).text


def test_save_studio_facts(client, db):
    r = post(client, "/admin/studio/facts", {"fact:location.parking": "Free parking at the back."})
    assert "ok=" in r.headers["location"]
    db.expire_all()
    assert db.get(StudioFact, "location.parking").value == "Free parking at the back."


def test_add_faq_and_announcement(client, db):
    post(client, "/admin/faqs", {"question": "Do you have showers?", "answer": "No, but there are changing rooms."})
    assert db.query(Faq).filter(Faq.question == "Do you have showers?").one().verified
    post(client, "/admin/announcements", {"message": "Holiday hours: 10 AM to 6 PM.", "starts_on": "2026-01-01"})
    assert "Holiday hours: 10 AM to 6 PM." in client.get("/").text


def test_embed_snippet(client):
    from html import unescape

    page = unescape(client.get("/admin/embed", auth=AUTH).text)
    assert '<script type="module" src="http://testserver/static/widget/drift-chat.js" data-api="http://testserver"></script>' in page
