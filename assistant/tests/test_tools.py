"""Tool definitions: well-formed, and the same names the backend runs."""

from app.assistant.tools import OPENAI_TOOLS, TOOLS

# The backend runs these (backend/app/chat/tools.py). Both sides must agree.
BACKEND_TOOLS = (
    "get_studio_info", "search_classes", "get_camps", "get_rental_info", "estimate_rental_cost",
    "get_rental_policies", "get_faq", "save_rental_inquiry", "handoff_to_staff", "get_booked_times",
    "get_announcements", "book_class",
)


def test_tool_definitions_are_well_formed():
    names = [t["name"] for t in TOOLS]
    assert len(names) == len(set(names))
    for t in TOOLS:
        assert t["description"]
        assert t["input_schema"]["type"] == "object"
        assert t["input_schema"]["additionalProperties"] is False


def test_every_tool_is_one_the_backend_runs():
    assert sorted(t["name"] for t in TOOLS) == sorted(BACKEND_TOOLS)


def test_openai_format_matches():
    assert [t["function"]["name"] for t in OPENAI_TOOLS] == [t["name"] for t in TOOLS]
    assert all(t["type"] == "function" for t in OPENAI_TOOLS)
