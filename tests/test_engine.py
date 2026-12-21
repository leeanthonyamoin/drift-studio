"""The conversation engine with a fake OpenAI Chat Completions client."""

import httpx
import openai
from sqlalchemy import select

from app.assistant.engine import ERROR_REPLY, FALLBACK_REPLY, TURN_LIMIT_REPLY, Engine, new_conversation
from app.assistant.prompts import SYSTEM_PROMPT
from app.config import Settings
from app.models import Lead
from tests.conftest import NOW, FakeCompletions, text_response, tool_response


def make_engine(responses, **settings):
    settings.setdefault("openai_model", "test-model")
    fake = FakeCompletions(responses)
    return Engine(client=fake, settings=Settings(_env_file=None, **settings)), fake


def test_tool_loop_saves_lead_and_keeps_history_append_only(synced_db):
    engine, fake = make_engine(
        [
            tool_response(("handoff_to_staff", {"reason": "refund", "question": "Wants a refund", "name": "Cy", "contact": "@cy"})),
            text_response("Na-forward ko na po sa staff."),
        ]
    )
    conv = new_conversation(synced_db)
    reply = engine.handle_message(synced_db, conv, "Pa-refund po", now=NOW)

    assert reply.text == "Na-forward ko na po sa staff."
    assert reply.tools_called == ["handoff_to_staff"]
    [lead] = synced_db.scalars(select(Lead)).all()
    assert lead.conversation_id == conv.id and lead.handoff_reason == "refund"

    # user, time system message, assistant(tool_calls), tool result, assistant(text)
    assert [m.role for m in conv.messages] == ["user", "system", "assistant", "tool", "assistant"]
    assert "Monday, 21 December 2026" in conv.messages[1].content["content"]

    # The second request replays the first exactly, then adds the tool result.
    first, second = fake.calls
    assert second["messages"][: len(first["messages"])] == first["messages"]
    assistant, tool = second["messages"][3], second["messages"][4]
    assert assistant["tool_calls"][0]["function"]["name"] == "handoff_to_staff"
    assert tool["role"] == "tool" and tool["tool_call_id"] == "call_0" and '"saved": true' in tool["content"]


def test_request_shape(synced_db):
    engine, fake = make_engine([text_response("Hi!")], openai_model="my-model")
    engine.handle_message(synced_db, new_conversation(synced_db), "hello", now=NOW)
    call = fake.calls[0]
    assert call["model"] == "my-model"
    assert call["messages"][0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert "2026" not in call["messages"][0]["content"]  # the stable prompt carries no date
    assert call["store"] is False and call["max_completion_tokens"] == 4096
    assert {t["function"]["name"] for t in call["tools"]} >= {"search_classes", "handoff_to_staff"}
    assert "reasoning_effort" not in call and "temperature" not in call


def test_reasoning_effort_is_sent_when_set(synced_db):
    engine, fake = make_engine([text_response("Hi!")], openai_reasoning_effort="low")
    engine.handle_message(synced_db, new_conversation(synced_db), "hello", now=NOW)
    assert fake.calls[0]["reasoning_effort"] == "low"


def test_parallel_tool_calls_each_get_a_result(synced_db):
    engine, fake = make_engine([tool_response(("get_rental_info", {}), ("get_rental_policies", {})), text_response("ok")])
    engine.handle_message(synced_db, new_conversation(synced_db), "rental?", now=NOW)
    tools = [m for m in fake.calls[1]["messages"] if m["role"] == "tool"]
    assert [t["tool_call_id"] for t in tools] == ["call_0", "call_1"]


def test_tool_errors_and_bad_json_reach_the_model(synced_db):
    engine, fake = make_engine(
        [tool_response(("search_classes", {"date_from": "bukas"}), ("get_faq", "{not json")), text_response("ok")]
    )
    engine.handle_message(synced_db, new_conversation(synced_db), "class bukas?", now=NOW)
    tools = [m for m in fake.calls[1]["messages"] if m["role"] == "tool"]
    assert "dates must be YYYY-MM-DD" in tools[0]["content"]
    assert "not valid JSON" in tools[1]["content"]


def test_refusal_gives_fallback(synced_db):
    engine, _ = make_engine([text_response(None, refusal="I can't help with that.")])
    conv = new_conversation(synced_db)
    assert engine.handle_message(synced_db, conv, "something odd", now=NOW).text == FALLBACK_REPLY
    assert conv.messages[-1].role == "assistant"


def test_content_filter_gives_fallback(synced_db):
    engine, _ = make_engine([text_response("", finish_reason="content_filter")])
    assert engine.handle_message(synced_db, new_conversation(synced_db), "x", now=NOW).text == FALLBACK_REPLY


def test_api_error_keeps_history_valid(synced_db):
    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    err = openai.InternalServerError("boom", response=httpx.Response(500, request=req), body=None)
    engine, _ = make_engine([tool_response(("get_faq", {"query": "food"})), err])
    conv = new_conversation(synced_db)
    assert engine.handle_message(synced_db, conv, "food?", now=NOW).text == ERROR_REPLY
    assert [m.role for m in conv.messages] == ["user", "system", "assistant", "tool", "assistant"]


def test_missing_key_or_model_is_a_friendly_error(synced_db):
    engine, fake = make_engine([], openai_model="")
    conv = new_conversation(synced_db)
    assert engine.handle_message(synced_db, conv, "hi", now=NOW).text == ERROR_REPLY
    assert fake.calls == [] and conv.messages[-1].role == "assistant"

    engine, _ = make_engine([openai.OpenAIError("The api_key client option must be set")])
    assert engine.handle_message(synced_db, new_conversation(synced_db), "hi", now=NOW).text == ERROR_REPLY


def test_turn_limit(synced_db):
    engine, fake = make_engine([text_response("1"), text_response("2")], max_turns_per_conversation=2)
    conv = new_conversation(synced_db)
    engine.handle_message(synced_db, conv, "a", now=NOW)
    engine.handle_message(synced_db, conv, "b", now=NOW)
    assert engine.handle_message(synced_db, conv, "c", now=NOW).text == TURN_LIMIT_REPLY
    assert len(fake.calls) == 2


def test_runaway_tool_loop_is_capped(synced_db):
    engine, fake = make_engine([tool_response(("get_faq", {"query": "x"}))] * 3, max_tool_rounds=3)
    reply = engine.handle_message(synced_db, new_conversation(synced_db), "loop", now=NOW)
    assert reply.text == ERROR_REPLY and len(fake.calls) == 3


def test_prompt_sets_english_default_and_holds_no_real_schedule():
    assert "professional English" in SYSTEM_PROMPT
    assert "Never offer or suggest another language" in SYSTEM_PROMPT
    # The format example must not contain real classes the model could repeat as fact.
    for real in ("MAVI", "ZANDRO", "Dec 21", "₱350"):
        assert real not in SYSTEM_PROMPT
