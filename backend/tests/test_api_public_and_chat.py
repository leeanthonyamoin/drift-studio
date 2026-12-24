"""Public pages' data and the visitor chat endpoint."""

import pytest

from app.api import chat as chat_api
from app.chat.service import ChatService
from app.config import Settings, get_settings
from app.manage import announcements
from app.models import StudioFact
from app.ratelimit import RateLimiter
from tests.conftest import FakeAssistant, reply_turn


def test_home_has_name_tagline_and_active_announcements(client, db):
    announcements.create(db, announcements.AnnouncementInput("Holiday hours: 10 AM to 3 PM on Dec 24.", "2026-12-20", "2026-12-26"))
    announcements.create(db, announcements.AnnouncementInput("Old news", "2026-01-01", "2026-01-02"))
    data = client.get("/api/v1/public/home").json()
    assert data["name"] and "description" in data and all(isinstance(o, str) for o in data["offerings"])
    assert [a["message"] for a in data["announcements"]] == ["Holiday hours: 10 AM to 3 PM on Dec 24."]


def test_classes_are_two_weeks_of_days_with_classes(client, synced_db):
    data = client.get("/api/v1/public/classes").json()
    assert [w["name"] for w in data["weeks"]] == ["This week", "Next week"]
    assert len(data["weeks"][0]["days"]) == 7 and data["weeks"][0]["days"][0]["today"] is True
    first = next(c for w in data["weeks"] for d in w["days"] for c in d["classes"])
    assert first["coaches"] and first["price_php"] and first["ask"].startswith("Is there a slot left")
    assert data["count"] > 0 and data["styles"] and data["coaches"]


def test_contact_rental_and_faqs_load(client):
    contact = client.get("/api/v1/public/contact").json()
    assert "address" in contact and isinstance(contact["unknown"], list)
    rental = client.get("/api/v1/public/rental").json()
    assert rental["venues"] and rental["venues"][0]["rooms"]
    faqs = client.get("/api/v1/public/faqs").json()
    assert faqs["answered"] and all(f["answer"] for f in faqs["answered"])


def test_contact_has_the_map_links_once_they_are_confirmed(client, db):
    assert client.get("/api/v1/public/contact").json()["map_url"] is None
    db.merge(StudioFact(key="location.map_url", value="https://maps.example/drift", verified=True))
    db.merge(StudioFact(key="location.waze_url", value="https://waze.example/drift", verified=True))
    db.commit()
    contact = client.get("/api/v1/public/contact").json()
    assert (contact["map_url"], contact["waze_url"]) == ("https://maps.example/drift", "https://waze.example/drift")
    assert "Google Maps link" not in contact["unknown"]


def test_public_data_never_shows_unverified_values(client):
    """The fixture's camp prices are unverified; nothing public may show them."""
    for path in ("home", "classes", "contact", "rental", "faqs"):
        text = client.get(f"/api/v1/public/{path}").text
        assert "TODO" not in text and "1990" not in text


# --- Chat ------------------------------------------------------------------


@pytest.fixture
def chat(client):
    fake = FakeAssistant([reply_turn(f"reply {i}") for i in range(5)])
    client.app.dependency_overrides[chat_api.get_chat_service] = lambda: ChatService(fake, Settings())
    return client


def test_chat_starts_and_continues_a_conversation(chat):
    first = chat.post("/api/v1/chat", json={"message": "hi"}).json()
    assert first["reply"] == "reply 0" and first["conversation_id"]
    second = chat.post("/api/v1/chat", json={"message": "again", "conversation_id": first["conversation_id"]}).json()
    assert second == {"conversation_id": first["conversation_id"], "reply": "reply 1"}


def test_unknown_conversation_id_starts_a_new_one(chat):
    out = chat.post("/api/v1/chat", json={"message": "hi", "conversation_id": "nope"}).json()
    assert out["conversation_id"] != "nope"


@pytest.mark.parametrize("message", ["", "   ", "x" * 1001])
def test_chat_refuses_empty_or_long_messages(chat, message):
    assert chat.post("/api/v1/chat", json={"message": message}).status_code == 422


def test_chat_rate_limit(chat, monkeypatch):
    monkeypatch.setattr(chat_api, "limiter", RateLimiter(1, 100))
    assert chat.post("/api/v1/chat", json={"message": "hi"}).status_code == 200
    res = chat.post("/api/v1/chat", json={"message": "hi"})
    assert res.status_code == 429 and "Too many" in res.json()["detail"]


def test_chat_has_a_limit_for_everyone_together(chat, monkeypatch):
    monkeypatch.setattr(chat_api, "everyone", RateLimiter(100, 1))
    assert chat.post("/api/v1/chat", json={"message": "hi"}).status_code == 200
    assert chat.post("/api/v1/chat", json={"message": "hi"}).status_code == 429


def test_chat_can_be_switched_off(chat, monkeypatch):
    monkeypatch.setattr(get_settings(), "chat_enabled", False)
    assert chat.post("/api/v1/chat", json={"message": "hi"}).status_code == 404


def test_openapi_schema_is_served(client):
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    assert "/api/v1/chat" in paths and "/api/v1/owner/classes" in paths
