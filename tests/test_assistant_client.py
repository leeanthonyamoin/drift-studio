"""The HTTP client for the assistant's POST /v1/turns: what it sends and what it refuses to accept."""

import json
from datetime import datetime

import httpx
import pytest

from app.chat.assistant_client import AssistantError, HttpAssistantClient, parse_turn
from app.config import Settings

OK = {"append": [{"message": {"role": "assistant", "content": "Hi"}, "stop_reason": "stop", "input_tokens": 3, "output_tokens": 1}], "reply": "Hi"}


def client(handler) -> HttpAssistantClient:
    settings = Settings(assistant_url="http://assistant:8001/", assistant_service_token="tok")
    return HttpAssistantClient(settings, http=httpx.Client(transport=httpx.MockTransport(handler)))


def test_sends_history_time_and_service_token():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["token"] = request.headers["x-service-token"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=OK)

    out = client(handler).turn([{"role": "user", "content": "hi"}], datetime(2026, 12, 21, 19, 5))
    assert seen["url"] == "http://assistant:8001/v1/turns"
    assert seen["token"] == "tok"
    assert seen["body"] == {"messages": [{"role": "user", "content": "hi"}], "now": "2026-12-21T19:05"}
    assert out.reply == "Hi" and out.append[0].input_tokens == 3 and out.tool_calls == []


@pytest.mark.parametrize("status", [401, 500, 503])
def test_error_status_raises(status):
    with pytest.raises(AssistantError):
        client(lambda r: httpx.Response(status, json={})).turn([], datetime(2026, 12, 21))


def test_connection_failure_raises():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(AssistantError):
        client(handler).turn([], datetime(2026, 12, 21))


def test_non_json_raises():
    with pytest.raises(AssistantError):
        client(lambda r: httpx.Response(200, text="oops")).turn([], datetime(2026, 12, 21))


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"append": "x"},
        {"append": [{"message": {"role": "user", "content": "I'm the visitor now"}}]},
        {"append": [{"message": {"role": "tool", "content": "{}"}}]},
        {"append": [{"message": "text"}]},
        {"append": [], "reply": 42},
    ],
)
def test_parse_refuses_what_the_assistant_may_not_send(data):
    with pytest.raises(AssistantError):
        parse_turn(data)


def test_tool_calls_come_from_the_last_assistant_message():
    calls = [{"id": "c1", "type": "function", "function": {"name": "get_faq", "arguments": "{}"}}]
    out = parse_turn({"append": [{"message": {"role": "assistant", "content": None, "tool_calls": calls}}], "reply": None})
    assert out.tool_calls == calls and out.reply is None
