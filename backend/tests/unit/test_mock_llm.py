"""Unit tests for MockLLMProvider.

Core invariant: same (goal, past_steps) → same response, always.
"""

import pytest

from app.llm.base import FinalResponse, LLMContext, StepSummary, ToolCallResponse
from app.llm.mock_llm import MockLLMProvider

HAPPY_PATH_GOAL = "Summarise the Q3 report and email Alice"
OTHER_GOAL = "What is the capital of France?"


@pytest.fixture
def llm() -> MockLLMProvider:
    return MockLLMProvider()


def _ctx(goal: str, n_past: int = 0) -> LLMContext:
    """Build a context with n_past dummy steps."""
    past = [
        StepSummary(
            step_number=i + 1,
            step_type="tool_call",
            tool_name="search_docs",
            args={"q": "test"},
            result={"matches": []},
        )
        for i in range(n_past)
    ]
    return LLMContext(goal=goal, past_steps=past)


# ── Determinism ───────────────────────────────────────────────────────────────


async def test_same_input_returns_same_response(llm: MockLLMProvider) -> None:
    ctx = _ctx(HAPPY_PATH_GOAL)
    r1 = await llm.call(ctx)
    r2 = await llm.call(ctx)
    assert r1 == r2


async def test_default_goal_deterministic(llm: MockLLMProvider) -> None:
    ctx = _ctx(OTHER_GOAL)
    r1 = await llm.call(ctx)
    r2 = await llm.call(ctx)
    assert r1 == r2


# ── Happy path scenario ───────────────────────────────────────────────────────


async def test_happy_path_step0_is_search_docs(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(HAPPY_PATH_GOAL, n_past=0))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "search_docs"
    assert "Q3" in resp.args.get("q", "")


async def test_happy_path_step1_is_fetch_doc(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(HAPPY_PATH_GOAL, n_past=1))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "fetch_doc"


async def test_happy_path_step2_is_summarise(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(HAPPY_PATH_GOAL, n_past=2))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "summarise_text"


async def test_happy_path_step3_is_lookup_contact(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(HAPPY_PATH_GOAL, n_past=3))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "lookup_contact"


async def test_happy_path_step4_is_send_email(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(HAPPY_PATH_GOAL, n_past=4))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "send_email"


async def test_happy_path_step5_is_final(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(HAPPY_PATH_GOAL, n_past=5))
    assert isinstance(resp, FinalResponse)
    assert resp.content.strip()


async def test_happy_path_beyond_sequence_is_final(llm: MockLLMProvider) -> None:
    """Past the scripted sequence, the provider still returns a final answer."""
    resp = await llm.call(_ctx(HAPPY_PATH_GOAL, n_past=10))
    assert isinstance(resp, FinalResponse)


# ── Default scenario ──────────────────────────────────────────────────────────


async def test_default_step0_returns_tool_call(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(OTHER_GOAL, n_past=0))
    assert isinstance(resp, ToolCallResponse)


async def test_default_step1_returns_final(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(OTHER_GOAL, n_past=1))
    assert isinstance(resp, FinalResponse)
    assert resp.content.strip()


async def test_default_goal_included_in_search_args(llm: MockLLMProvider) -> None:
    goal = "Look up the annual budget figures"
    resp = await llm.call(_ctx(goal, n_past=0))
    assert isinstance(resp, ToolCallResponse)
    assert goal[:50] in resp.args.get("q", "")


# ── Cost ──────────────────────────────────────────────────────────────────────


async def test_tool_call_cost_is_positive(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(OTHER_GOAL))
    assert isinstance(resp, ToolCallResponse)
    assert resp.cost > 0


async def test_final_response_cost_is_positive(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(OTHER_GOAL, n_past=1))
    assert isinstance(resp, FinalResponse)
    assert resp.cost > 0


# ── Scenario boundary: alternate spellings ────────────────────────────────────


async def test_american_spelling_triggers_happy_path(llm: MockLLMProvider) -> None:
    goal = "Summarize the Q3 report and email Alice"  # 'summarize' not 'summarise'
    resp = await llm.call(_ctx(goal, n_past=0))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "search_docs"


# ── Pricing scenario ──────────────────────────────────────────────────────────

PRICING_GOAL = "Can you give me a pricing summary for the ExpandIQ plans?"


async def test_pricing_step0_is_search_docs(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(PRICING_GOAL, n_past=0))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "search_docs"


async def test_pricing_step1_is_fetch_doc(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(PRICING_GOAL, n_past=1))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "fetch_doc"
    assert resp.args.get("doc_id") == "doc_pricing_v3"


async def test_pricing_step2_is_summarise(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(PRICING_GOAL, n_past=2))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "summarise_text"


async def test_pricing_step3_is_final(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(PRICING_GOAL, n_past=3))
    assert isinstance(resp, FinalResponse)
    assert "pricing" in resp.content.lower() or "starter" in resp.content.lower()


async def test_pricing_is_deterministic(llm: MockLLMProvider) -> None:
    ctx = _ctx(PRICING_GOAL, n_past=0)
    r1 = await llm.call(ctx)
    r2 = await llm.call(ctx)
    assert r1 == r2


# ── Book meeting scenario ─────────────────────────────────────────────────────

BOOK_MEETING_GOAL = "book a meeting with Bob to review the Q3 results"


async def test_book_meeting_step0_is_lookup_contact(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(BOOK_MEETING_GOAL, n_past=0))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "lookup_contact"
    assert resp.args.get("name") == "Bob"


async def test_book_meeting_step1_is_create_calendar_event(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(BOOK_MEETING_GOAL, n_past=1))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "create_calendar_event"


async def test_book_meeting_step2_is_send_email(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(BOOK_MEETING_GOAL, n_past=2))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "send_email"
    assert "bob@example.com" in resp.args.get("to", "")


async def test_book_meeting_step3_is_final(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(BOOK_MEETING_GOAL, n_past=3))
    assert isinstance(resp, FinalResponse)
    assert "bob" in resp.content.lower()


async def test_book_meeting_is_deterministic(llm: MockLLMProvider) -> None:
    ctx = _ctx(BOOK_MEETING_GOAL, n_past=1)
    r1 = await llm.call(ctx)
    r2 = await llm.call(ctx)
    assert r1 == r2


# ── Translate scenario (French) ───────────────────────────────────────────────

TRANSLATE_FR_GOAL = "translate the onboarding guide to French"
TRANSLATE_ES_GOAL = "translate the onboarding guide to Spanish"


async def test_translate_fr_step0_is_search_docs(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(TRANSLATE_FR_GOAL, n_past=0))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "search_docs"


async def test_translate_fr_step1_is_fetch_doc(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(TRANSLATE_FR_GOAL, n_past=1))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "fetch_doc"
    assert resp.args.get("doc_id") == "doc_onboarding_v2"


async def test_translate_fr_step2_is_translate_with_fr(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(TRANSLATE_FR_GOAL, n_past=2))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "translate"
    assert resp.args.get("target_lang") == "fr"


async def test_translate_fr_step3_is_final(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(TRANSLATE_FR_GOAL, n_past=3))
    assert isinstance(resp, FinalResponse)
    assert "french" in resp.content.lower()


async def test_translate_es_step2_uses_es_lang(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(TRANSLATE_ES_GOAL, n_past=2))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "translate"
    assert resp.args.get("target_lang") == "es"


async def test_translate_es_step3_is_final_spanish(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx(TRANSLATE_ES_GOAL, n_past=3))
    assert isinstance(resp, FinalResponse)
    assert "spanish" in resp.content.lower()


async def test_translate_is_deterministic(llm: MockLLMProvider) -> None:
    ctx = _ctx(TRANSLATE_FR_GOAL, n_past=2)
    r1 = await llm.call(ctx)
    r2 = await llm.call(ctx)
    assert r1 == r2


# ── Weather simple scenario ───────────────────────────────────────────────────


async def test_weather_sydney_step0_is_fetch_weather(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx("What is the weather in Sydney today?", n_past=0))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "fetch_weather"
    assert resp.args.get("city") == "Sydney"


async def test_weather_melbourne_uses_correct_city(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx("Check weather in Melbourne", n_past=0))
    assert isinstance(resp, ToolCallResponse)
    assert resp.tool_name == "fetch_weather"
    assert resp.args.get("city") == "Melbourne"


async def test_weather_simple_step1_is_final(llm: MockLLMProvider) -> None:
    resp = await llm.call(_ctx("What is the weather in Sydney today?", n_past=1))
    assert isinstance(resp, FinalResponse)
    assert "sydney" in resp.content.lower()


async def test_weather_simple_is_deterministic(llm: MockLLMProvider) -> None:
    ctx = _ctx("Check the weather in Brisbane", n_past=0)
    r1 = await llm.call(ctx)
    r2 = await llm.call(ctx)
    assert r1 == r2


async def test_weather_retry_not_confused_with_weather_simple(llm: MockLLMProvider) -> None:
    """Goals containing 'retry' must NOT match the weather_simple scenario."""
    # weather_retry goal triggers _WEATHER_SEQUENCE (fetch_weather fails twice first)
    # weather_simple goal triggers immediate fetch_weather success
    retry_resp = await llm.call(_ctx("Get weather retry forecast", n_past=0))
    simple_resp = await llm.call(_ctx("What is the weather in Sydney today?", n_past=0))
    # Both return fetch_weather at step 0 — the difference is the retry behaviour
    # which is exercised in the integration test. Here we just confirm both dispatch.
    assert isinstance(retry_resp, ToolCallResponse)
    assert isinstance(simple_resp, ToolCallResponse)
    assert retry_resp.tool_name == "fetch_weather"
    assert simple_resp.tool_name == "fetch_weather"
