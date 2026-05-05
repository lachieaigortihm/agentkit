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
