"""Unit tests for the context manager.

The context manager controls what the LLM sees — critical for keeping context
bounded and relevant as step count grows.
"""

import json
from datetime import UTC, datetime

import pytest

from app.agent.context_manager import build_context
from app.db.models import Step


def _make_step(
    step_number: int,
    tool_name: str = "search_docs",
    args: dict[str, object] | None = None,
    result: dict[str, object] | None = None,
) -> Step:
    step = Step(
        run_id="run_test",
        step_number=step_number,
        step_type="tool_call",
        status="succeeded",
        tool_name=tool_name,
        args_json=json.dumps(args or {"q": "test"}),
        result_json=json.dumps(result or {"ok": True}),
    )
    step.created_at = datetime.now(UTC)
    return step


# ── Goal passthrough ──────────────────────────────────────────────────────────


def test_context_includes_goal() -> None:
    ctx = build_context("Find the annual report", [])
    assert ctx.goal == "Find the annual report"


# ── Empty past steps ──────────────────────────────────────────────────────────


def test_context_with_no_steps_has_empty_past() -> None:
    ctx = build_context("goal", [])
    assert ctx.past_steps == []


# ── Truncation ────────────────────────────────────────────────────────────────


def test_context_includes_all_steps_when_within_limit() -> None:
    steps = [_make_step(i + 1) for i in range(5)]
    ctx = build_context("goal", steps)
    assert len(ctx.past_steps) == 5


def test_context_truncates_to_last_5_steps() -> None:
    steps = [_make_step(i + 1) for i in range(10)]
    ctx = build_context("goal", steps)
    assert len(ctx.past_steps) == 5


def test_context_truncation_keeps_most_recent_steps() -> None:
    steps = [_make_step(i + 1) for i in range(10)]
    ctx = build_context("goal", steps)
    # Should have steps 6-10 (the last 5).
    assert ctx.past_steps[0].step_number == 6
    assert ctx.past_steps[-1].step_number == 10


def test_context_with_exactly_5_steps_keeps_all() -> None:
    steps = [_make_step(i + 1) for i in range(5)]
    ctx = build_context("goal", steps)
    assert [s.step_number for s in ctx.past_steps] == [1, 2, 3, 4, 5]


# ── Step summary content ──────────────────────────────────────────────────────


def test_step_summary_tool_name_passthrough() -> None:
    steps = [_make_step(1, tool_name="fetch_doc")]
    ctx = build_context("goal", steps)
    assert ctx.past_steps[0].tool_name == "fetch_doc"


def test_step_summary_step_number_passthrough() -> None:
    steps = [_make_step(7)]
    ctx = build_context("goal", steps)
    assert ctx.past_steps[0].step_number == 7


def test_step_summary_args_parsed() -> None:
    steps = [_make_step(1, args={"q": "Q3 report", "limit": 5})]
    ctx = build_context("goal", steps)
    assert ctx.past_steps[0].args == {"q": "Q3 report", "limit": 5}


def test_step_summary_result_parsed() -> None:
    steps = [_make_step(1, result={"matches": [{"id": "doc1"}]})]
    ctx = build_context("goal", steps)
    assert ctx.past_steps[0].result == {"matches": [{"id": "doc1"}]}


def test_step_summary_malformed_args_json_gives_none() -> None:
    step = _make_step(1)
    step.args_json = "not valid json {"
    ctx = build_context("goal", [step])
    assert ctx.past_steps[0].args is None


def test_step_summary_null_args_json_gives_none() -> None:
    step = _make_step(1)
    step.args_json = None
    ctx = build_context("goal", [step])
    assert ctx.past_steps[0].args is None


# ── Multiple distinct steps ───────────────────────────────────────────────────


@pytest.mark.parametrize("n_steps", [0, 1, 3, 5, 6, 20])
def test_past_steps_length_never_exceeds_5(n_steps: int) -> None:
    steps = [_make_step(i + 1) for i in range(n_steps)]
    ctx = build_context("goal", steps)
    assert len(ctx.past_steps) <= 5
