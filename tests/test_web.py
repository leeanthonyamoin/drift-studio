"""HTTP layer: chat endpoint, rate limit, banner and admin auth."""

import pytest
from fastapi.testclient import TestClient

from app.channels import web
from app.config import get_settings
from app.db import get_db, session_factory
from app.main import create_app
from app.ratelimit import RateLimiter
from tests.conftest import FakeCompletions, text_response


@pytest.fixture
def client(db, monkeypatch):
    from app.assistant.engine import Engine

    fake = FakeCompletions([text_response(f"reply {i}") for i in range(20)])
    app = create_app(run_lifespan=False)

    def _db():
        s = session_factory()()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _db
    from app.config import Settings

    app.dependency_overrides[web.get_engine] = lambda: Engine(client=fake, settings=Settings(_env_file=None, openai_model="test-model"))
    monkeypatch.setattr(web, "limiter", RateLimiter(per_minute=3, per_day=100))
    return TestClient(app)


def test_chat_page_shows_the_disclaimer(client):
    html = client.get("/").text
    assert "Nothing here is a real booking." in html
    assert "closed" not in html.lower()


def test_chat_round_trip_keeps_conversation(client):
    r1 = client.post("/api/chat", json={"message": "Hi"}).json()
    r2 = client.post("/api/chat", json={"message": "Again", "conversation_id": r1["conversation_id"]}).json()
    assert r1["reply"] == "reply 0" and r2["conversation_id"] == r1["conversation_id"]


def test_unknown_conversation_starts_a_new_one(client):
    r = client.post("/api/chat", json={"message": "Hi", "conversation_id": "not-a-real-id"}).json()
    assert r["conversation_id"] != "not-a-real-id"


def test_message_validation(client):
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/chat", json={"message": "x" * 5000}).status_code == 422


def test_rate_limit(client):
    codes = [client.post("/api/chat", json={"message": "hi"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_admin_off_without_password(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password", "")
    assert client.get("/admin", auth=("admin", "")).status_code == 404


def test_admin_requires_password(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password", "s3cret")
    assert client.get("/admin").status_code == 401
    assert client.get("/admin", auth=("admin", "wrong")).status_code == 401
    assert client.get("/admin", auth=("admin", "s3cret")).status_code == 200
    assert client.get("/admin/data", auth=("admin", "s3cret")).status_code == 200


def test_admin_conversation_page_renders(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password", "s3cret")
    cid = client.post("/api/chat", json={"message": "Magkano po?"}).json()["conversation_id"]
    page = client.get(f"/admin/conversations/{cid}", auth=("admin", "s3cret"))
    assert page.status_code == 200
    assert "Magkano po?" in page.text and "reply 0" in page.text and "Current date and time in Manila" in page.text


def test_admin_posts_need_same_origin(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password", "s3cret")
    r = client.post("/admin/leads/1/delete", auth=("admin", "s3cret"), headers={"origin": "https://evil.example"})
    assert r.status_code == 403
