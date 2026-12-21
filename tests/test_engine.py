"""One stateless turn with a fake OpenAI Chat Completions client."""

import httpx
import openai

from app.assistant.engine import ERROR_REPLY, FALLBACK_REPLY, Engine
from app.assistant.prompts import SYSTEM_PROMPT
from app.config import Settings
from tests.conftest import NOW, FakeCompletions, text_response, tool_response

USER = [{"role": "user", "content": "Pa-refund po"}]


def make_engine(responses, **settings):
    settings.setdefault("openai_model", "test-model")
    fake = FakeCompletions(responses)
    return Engine(client=fake, settings=Settings(_env_file=None, **settings)), fake


def roles(turn):
    return [a.message["role"] for a in turn.append]


def test_new_visitor_message_gets_a_time_note_then_the_reply():
    engine, fake = make_engine([text_response("Hi!")])
    turn = engine.take_turn(USER, NOW)
    assert turn.reply == "Hi!" and roles(turn) == ["system", "assistant"]
    assert "Monday, 21 December 2026, 10:00 AM" in turn.append[0].message["content"]
    sent = fake.calls[0]["messages"]
    assert sent[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert sent[1:] == [*USER, turn.append[0].message]
    assert turn.append[1].input_tokens == 10 and turn.append[1].stop_reason == "stop"


def test_tool_calls_come_back_with_no_reply():
    args = {"reason": "refund", "question": "Wants a refund", "name": "Cy", "contact": "@cy"}
    engine, _ = make_engine([tool_response(("handoff_to_staff", args))])
    turn = engine.take_turn(USER, NOW)
    assert turn.reply is None and turn.tool_names == ["handoff_to_staff"]
    call = turn.append[-1].message["tool_calls"][0]
    assert call == {"id": "call_0", "type": "function", "function": {"name": "handoff_to_staff", "arguments": call["function"]["arguments"]}}


def test_after_tool_results_there_is_no_new_time_note():
    history = [
        *USER,
        {"role": "system", "content": "Current date and time in Manila: Monday."},
        {"role": "assistant", "content": None, "tool_calls": [{"id": "call_0", "type": "function", "function": {"name": "get_faq", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "call_0", "content": "{\"answers\": []}"},
    ]
    engine, fake = make_engine([text_response("Na-forward ko na po.")])
    turn = engine.take_turn(history, NOW)
    assert roles(turn) == ["assistant"] and turn.reply == "Na-forward ko na po."
    assert fake.calls[0]["messages"][1:] == history  # replayed exactly, for prompt caching


def test_request_shape():
    engine, fake = make_engine([text_response("Hi!")], openai_model="my-model")
    engine.take_turn(USER, NOW)
    call = fake.calls[0]
    assert call["model"] == "my-model"
    assert "2026" not in call["messages"][0]["content"]  # the stable prompt carries no date
    assert call["store"] is False and call["max_completion_tokens"] == 4096
    assert {t["function"]["name"] for t in call["tools"]} >= {"search_classes", "handoff_to_staff"}
    assert "reasoning_effort" not in call and "temperature" not in call


def test_reasoning_effort_is_sent_when_set():
    engine, fake = make_engine([text_response("Hi!")], openai_reasoning_effort="low")
    engine.take_turn(USER, NOW)
    assert fake.calls[0]["reasoning_effort"] == "low"


def test_refusal_gives_fallback():
    engine, _ = make_engine([text_response(None, refusal="I can't help with that.")])
    turn = engine.take_turn(USER, NOW)
    assert turn.reply == FALLBACK_REPLY and turn.append[-1].message == {"role": "assistant", "content": FALLBACK_REPLY}


def test_content_filter_and_empty_text_give_fallback():
    for response in (text_response("", finish_reason="content_filter"), text_response("   ")):
        engine, _ = make_engine([response])
        turn = engine.take_turn(USER, NOW)
        assert turn.reply == FALLBACK_REPLY and turn.append[-1].message["content"] == FALLBACK_REPLY


def test_api_error_ends_with_an_assistant_message():
    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    err = openai.InternalServerError("boom", response=httpx.Response(500, request=req), body=None)
    engine, _ = make_engine([err])
    turn = engine.take_turn(USER, NOW)
    assert turn.reply == ERROR_REPLY and roles(turn) == ["system", "assistant"]


def test_missing_key_or_model_is_a_friendly_error():
    engine, fake = make_engine([], openai_model="")
    assert engine.take_turn(USER, NOW).reply == ERROR_REPLY and fake.calls == []
    engine, _ = make_engine([openai.OpenAIError("The api_key client option must be set")])
    assert engine.take_turn(USER, NOW).reply == ERROR_REPLY


def test_prompt_sets_english_default_and_holds_no_real_schedule():
    assert "professional English" in SYSTEM_PROMPT
    assert "Never offer or suggest another language" in SYSTEM_PROMPT
    # The format example must not contain real classes the model could repeat as fact.
    for real in ("MAVI", "ZANDRO", "Dec 21", "₱350"):
        assert real not in SYSTEM_PROMPT


def test_prompt_never_says_closed_or_demo():
    assert "closed" not in SYSTEM_PROMPT.lower() and "demo" not in SYSTEM_PROMPT.lower()
