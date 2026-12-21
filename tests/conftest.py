import json
from datetime import datetime
from types import SimpleNamespace
from typing import Any

# Monday 21 Dec 2026, 10:00 in Manila.
NOW = datetime(2026, 12, 21, 10, 0)


# --- A fake OpenAI Chat Completions client --------------------------------


def _usage() -> SimpleNamespace:
    return SimpleNamespace(prompt_tokens=10, completion_tokens=5)


def text_response(text: str | None, finish_reason: str = "stop", refusal: str | None = None) -> SimpleNamespace:
    message = SimpleNamespace(role="assistant", content=text, refusal=refusal, tool_calls=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish_reason)], usage=_usage())


def tool_response(*calls: tuple[str, Any]) -> SimpleNamespace:
    tool_calls = [
        SimpleNamespace(
            id=f"call_{i}",
            type="function",
            function=SimpleNamespace(name=name, arguments=args if isinstance(args, str) else json.dumps(args)),
        )
        for i, (name, args) in enumerate(calls)
    ]
    message = SimpleNamespace(role="assistant", content=None, refusal=None, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="tool_calls")], usage=_usage())


class FakeCompletions:
    def __init__(self, responses: list[Any]):
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        # Deep-copy what was sent, the way the API would see it.
        self.calls.append(json.loads(json.dumps(kwargs, default=str)))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
