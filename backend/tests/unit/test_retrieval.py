"""Unit tests for the BM25-lite tool retriever.

Core invariant: a goal that clearly mentions a tool's domain should rank
that tool in the top-k results.
"""

import pytest

from app.tools.registry import TOOLS
from app.tools.retriever import retrieve_tools_for_goal, retrieve_top_k
from app.tools.schemas import ToolDef

# ── Helpers ───────────────────────────────────────────────────────────────────


def _top_names(goal: str, k: int = 5) -> list[str]:
    return [t.name for t in retrieve_top_k(goal, TOOLS, k=k)]


# ── Basic contract ────────────────────────────────────────────────────────────


def test_returns_at_most_k_results() -> None:
    result = retrieve_top_k("find something", TOOLS, k=3)
    assert len(result) <= 3


def test_returns_tool_def_instances() -> None:
    result = retrieve_top_k("search documents", TOOLS)
    for item in result:
        assert isinstance(item, ToolDef)


def test_empty_tool_list_returns_empty() -> None:
    assert retrieve_top_k("any goal", []) == []


def test_single_tool_returns_that_tool() -> None:
    single = [TOOLS[0]]
    result = retrieve_top_k("anything", single, k=5)
    assert result == single


def test_retrieve_tools_for_goal_returns_names() -> None:
    names = retrieve_tools_for_goal("search documents", TOOLS)
    assert all(isinstance(n, str) for n in names)


# ── Relevance ranking ─────────────────────────────────────────────────────────


def test_docs_goal_ranks_search_docs_first() -> None:
    names = _top_names("search documents for the Q3 report")
    assert names[0] == "search_docs"


def test_email_goal_ranks_send_email_high() -> None:
    names = _top_names("send an email to Alice")
    assert "send_email" in names[:3]


def test_weather_goal_ranks_fetch_weather_high() -> None:
    names = _top_names("what is the weather in Sydney")
    assert "fetch_weather" in names[:3]


def test_sql_goal_ranks_query_sql_high() -> None:
    names = _top_names("run a SQL query against the analytics database")
    assert "query_sql" in names[:3]


def test_translate_goal_ranks_translate_high() -> None:
    names = _top_names("translate this text to French")
    assert "translate" in names[:3]


def test_calendar_goal_ranks_calendar_high() -> None:
    names = _top_names("create a calendar event for the meeting")
    assert "create_calendar_event" in names[:3]


def test_contact_goal_ranks_lookup_contact_high() -> None:
    names = _top_names("look up Alice's contact details")
    assert "lookup_contact" in names[:3]


def test_web_search_goal_ranks_web_search_high() -> None:
    names = _top_names("search the web for current stock price")
    assert "web_search" in names[:3]


def test_summarise_goal_ranks_summarise_high() -> None:
    names = _top_names("summarise this long document")
    assert "summarise_text" in names[:3]


# ── Edge cases ────────────────────────────────────────────────────────────────


def test_empty_goal_returns_k_tools() -> None:
    result = retrieve_top_k("", TOOLS, k=5)
    assert len(result) == 5


def test_whitespace_goal_returns_k_tools() -> None:
    result = retrieve_top_k("   ", TOOLS, k=5)
    assert len(result) == 5


def test_k_larger_than_tool_count_returns_all() -> None:
    result = retrieve_top_k("anything", TOOLS, k=100)
    assert len(result) == len(TOOLS)


@pytest.mark.parametrize("k", [1, 2, 3, 5])
def test_k_respected(k: int) -> None:
    result = retrieve_top_k("search documents", TOOLS, k=k)
    assert len(result) <= k
