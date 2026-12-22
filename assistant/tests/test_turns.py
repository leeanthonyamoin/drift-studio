"""POST /v1/turns over HTTP: the service token, input checks and the response shape."""

import pytest
from fastapi.testclient import TestClient

from app import turns
from app.assistant.engine import Engine
from app.config import Settings, get_settings
from app.main import create_app
from tests.conftest import FakeCompletions, text_response, tool_response

TOKEN = "service-secret"
BODY = {"messages": [{"role": "user", "content": "hello"}], "now": "2026-12-21T10:00"}


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(get_settings(), "assistant_service_token", TOKEN)
    return FakeCompletions([])


@pytest.fixture
def client(fake):
    app = create_app()
    app.dependency_overrides[turns.get_engine] = lambda: Engine(client=fake, settings=Settings(_env_file=None, openai_model="m"))
    return TestClient(app)


def post(client, body=BODY, token=TOKEN):
    return client.post("/v1/turns", json=body, headers={"X-Service-Token": token} if token is not None else {})


def test_reply_turn(client, fake):
    fake.responses.append(text_response("Hi!"))
    res = post(client)
    assert res.status_code == 200
    data = res.json()
    assert data["reply"] == "Hi!"
    assert [a["message"]["role"] for a in data["append"]] == ["system", "assistant"]
    assert data["append"][1] == {"message": {"role": "assistant", "content": "Hi!"}, "stop_reason": "stop", "input_tokens": 10, "output_tokens": 5}


def test_tool_call_turn_has_null_reply(client, fake):
    fake.responses.append(tool_response(("get_faq", {"query": "parking"})))
    data = post(client).json()
    assert data["reply"] is None and data["append"][-1]["message"]["tool_calls"][0]["function"]["name"] == "get_faq"


def test_tool_messages_pass_through_untouched(client, fake):
    fake.responses.append(text_response("ok"))
    history = [
        {"role": "user", "content": "parking?"},
        {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "get_faq", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "c1", "content": "{}"},
    ]
    post(client, {"messages": history, "now": "2026-12-21T10:00"})
    assert fake.calls[0]["messages"][1:] == history


@pytest.mark.parametrize("token", [None, "", "wrong"])
def test_bad_or_missing_token_is_refused(client, token):
    assert post(client, token=token).status_code == 401


def test_no_token_configured_refuses_everything(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "assistant_service_token", "")
    assert post(client, token="").status_code == 503


@pytest.mark.parametrize(
    "body",
    [
        {"messages": [], "now": "2026-12-21T10:00"},
        {"messages": [{"role": "hacker", "content": "x"}], "now": "2026-12-21T10:00"},
        {"messages": [{"role": "user", "content": "x"}], "now": "tomorrow"},
        {"messages": [{"role": "user", "content": "x"}] * 401, "now": "2026-12-21T10:00"},
    ],
)
def test_bad_input_is_422(client, body):
    assert post(client, body).status_code == 422


def test_health_and_no_public_docs(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 404 and client.get("/openapi.json").status_code == 404
