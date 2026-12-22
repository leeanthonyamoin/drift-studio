"""The conversation loop against a fake assistant: what gets stored, which tools run, how failures end."""

import json

import pytest

from app.chat.assistant_client import AppendedMessage, AssistantError, TurnResult
from app.chat.service import ERROR_REPLY, TURN_LIMIT_REPLY, ChatService, new_conversation
from app.config import Settings
from app.models import Lead
from tests.conftest import NOW, FakeAssistant, reply_turn, tool_turn


def service(turns, **settings) -> tuple[ChatService, FakeAssistant]:
    fake = FakeAssistant(turns)
    return ChatService(fake, Settings(**settings)), fake


def roles(conv):
    return [m.role for m in conv.messages]


def test_plain_reply_is_stored_after_the_visitor_message(db):
    svc, fake = service([reply_turn("Hi! How can I help?")])
    conv = new_conversation(db)
    out = svc.handle_message(db, conv, "hello", now=NOW)
    assert out.text == "Hi! How can I help?" and out.tools_called == []
    assert roles(conv) == ["user", "assistant"]
    assert fake.calls[0] == [{"role": "user", "content": "hello"}]
    assert conv.messages[1].input_tokens == 10 and conv.messages[1].stop_reason == "stop"


def test_system_note_from_the_assistant_is_stored_too(db):
    turn = TurnResult(
        append=[AppendedMessage({"role": "system", "content": "Now: Monday"}), AppendedMessage({"role": "assistant", "content": "Hi"})],
        reply="Hi",
    )
    svc, _ = service([turn])
    conv = new_conversation(db)
    svc.handle_message(db, conv, "hello", now=NOW)
    assert roles(conv) == ["user", "system", "assistant"]


def test_tool_calls_run_against_the_database_and_results_go_back(db):
    svc, fake = service([tool_turn(("get_studio_info", {"topic": "contact"})), reply_turn("Message us on Viber.")])
    conv = new_conversation(db)
    out = svc.handle_message(db, conv, "how do I contact you?", now=NOW)
    assert out.text == "Message us on Viber." and out.tools_called == ["get_studio_info"]
    assert roles(conv) == ["user", "assistant", "tool", "assistant"]
    second_call = fake.calls[1]
    assert second_call[-1]["role"] == "tool" and second_call[-1]["tool_call_id"] == "call_0"
    assert "facts" in json.loads(second_call[-1]["content"])


def test_handoff_tool_saves_a_lead_for_this_conversation(db):
    args = {"reason": "complaint", "question": "Late coach", "name": "Ana", "contact": "0917 000 0000"}
    svc, _ = service([tool_turn(("handoff_to_staff", args)), reply_turn("Passed to the staff.")])
    conv = new_conversation(db)
    svc.handle_message(db, conv, "I want to complain", now=NOW)
    lead = db.query(Lead).one()
    assert lead.conversation_id == conv.id and lead.kind == "handoff"


def test_bad_tool_arguments_come_back_as_an_error_not_a_crash(db):
    svc, fake = service([tool_turn(("get_faq", "{not json")), reply_turn("Sorry about that.")])
    conv = new_conversation(db)
    assert svc.handle_message(db, conv, "parking?", now=NOW).text == "Sorry about that."
    assert "not valid JSON" in fake.calls[1][-1]["content"]


def test_unreachable_assistant_gives_the_error_reply(db):
    svc, _ = service([AssistantError("down")])
    conv = new_conversation(db)
    assert svc.handle_message(db, conv, "hello", now=NOW).text == ERROR_REPLY
    assert roles(conv) == ["user", "assistant"]


def test_failure_after_tool_calls_keeps_the_history_valid(db):
    """Every tool call needs a tool result before the next assistant message."""
    svc, _ = service([tool_turn(("get_faq", {"query": "x"})), AssistantError("down")])
    conv = new_conversation(db)
    svc.handle_message(db, conv, "hello", now=NOW)
    assert roles(conv) == ["user", "assistant", "tool", "assistant"]
    assert conv.messages[-1].content == {"role": "assistant", "content": ERROR_REPLY}


def test_empty_reply_becomes_the_error_reply(db):
    svc, _ = service([TurnResult(append=[AppendedMessage({"role": "assistant", "content": ""})], reply="")])
    conv = new_conversation(db)
    assert svc.handle_message(db, conv, "hello", now=NOW).text == ERROR_REPLY


def test_tool_round_limit_stops_the_loop(db):
    svc, fake = service([tool_turn(("get_faq", {"query": "x"}))] * 3, max_tool_rounds=3)
    conv = new_conversation(db)
    assert svc.handle_message(db, conv, "hello", now=NOW).text == ERROR_REPLY
    assert len(fake.calls) == 3


def test_turn_limit_stops_before_calling_the_assistant(db):
    svc, fake = service([], max_turns_per_conversation=1)
    conv = new_conversation(db)
    conv.turn_count = 1
    assert svc.handle_message(db, conv, "hello", now=NOW).text == TURN_LIMIT_REPLY
    assert fake.calls == []


@pytest.mark.parametrize("turns", [[reply_turn("one"), reply_turn("two")]])
def test_second_message_sends_the_whole_history(db, turns):
    svc, fake = service(turns)
    conv = new_conversation(db)
    svc.handle_message(db, conv, "first", now=NOW)
    svc.handle_message(db, conv, "second", now=NOW)
    assert [m["content"] for m in fake.calls[1]] == ["first", "one", "second"]
