"""Unit tests for GuardManager.

Guards are pure checks — no DB, no async. Tests are all synchronous.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.agent.guards import STUCK_THRESHOLD, GuardManager
from app.runs.states import RunReason, RunStatus

# ── Helpers ───────────────────────────────────────────────────────────────────


def _fresh(
    max_steps: int = 10,
    max_cost_usd: float = 1.0,
    timeout_secs: float = 60.0,
    started_seconds_ago: float = 0.0,
) -> GuardManager:
    started_at = datetime.now(UTC) - timedelta(seconds=started_seconds_ago)
    return GuardManager(
        max_steps=max_steps,
        max_cost_usd=max_cost_usd,
        started_at=started_at,
        timeout_secs=timeout_secs,
    )


# ── step_cap ──────────────────────────────────────────────────────────────────


def test_step_cap_not_triggered_at_limit() -> None:
    g = _fresh(max_steps=5)
    assert not g.check_step_cap(5).triggered


def test_step_cap_not_triggered_below_limit() -> None:
    g = _fresh(max_steps=5)
    assert not g.check_step_cap(1).triggered


def test_step_cap_triggered_one_over() -> None:
    g = _fresh(max_steps=5)
    result = g.check_step_cap(6)
    assert result.triggered
    assert result.status == RunStatus.STEP_CAP
    assert result.reason == RunReason.STEP_CAP


def test_step_cap_triggered_well_over() -> None:
    g = _fresh(max_steps=1)
    assert g.check_step_cap(100).triggered


def test_step_cap_detail_contains_max_steps() -> None:
    g = _fresh(max_steps=7)
    result = g.check_step_cap(8)
    assert result.detail.get("max_steps") == 7


# ── cost_cap ──────────────────────────────────────────────────────────────────


def test_cost_cap_not_triggered_below_limit() -> None:
    g = _fresh(max_cost_usd=1.0)
    assert not g.check_cost_cap(0.5).triggered


def test_cost_cap_triggered_at_limit() -> None:
    g = _fresh(max_cost_usd=1.0)
    result = g.check_cost_cap(1.0)
    assert result.triggered


def test_cost_cap_triggered_above_limit() -> None:
    g = _fresh(max_cost_usd=0.001)
    result = g.check_cost_cap(0.002)
    assert result.triggered
    assert result.status == RunStatus.COST_CAP
    assert result.reason == RunReason.COST_CAP


def test_cost_cap_zero_cost_not_triggered() -> None:
    g = _fresh(max_cost_usd=0.001)
    assert not g.check_cost_cap(0.0).triggered


def test_cost_cap_detail_contains_budget() -> None:
    g = _fresh(max_cost_usd=0.5)
    result = g.check_cost_cap(0.6)
    assert result.detail.get("max_cost_usd") == pytest.approx(0.5)
    assert result.detail.get("actual_cost") == pytest.approx(0.6)


# ── stuck ─────────────────────────────────────────────────────────────────────


def test_stuck_not_triggered_below_threshold() -> None:
    g = _fresh()
    for _ in range(STUCK_THRESHOLD - 1):
        assert not g.check_stuck("search_docs", {"q": "test"}).triggered


def test_stuck_triggered_at_threshold() -> None:
    g = _fresh()
    for _ in range(STUCK_THRESHOLD - 1):
        g.check_stuck("search_docs", {"q": "test"})
    result = g.check_stuck("search_docs", {"q": "test"})
    assert result.triggered
    assert result.status == RunStatus.STUCK
    assert result.reason == RunReason.STUCK


def test_stuck_not_triggered_with_different_args() -> None:
    g = _fresh()
    g.check_stuck("search_docs", {"q": "one"})
    g.check_stuck("search_docs", {"q": "two"})
    result = g.check_stuck("search_docs", {"q": "three"})
    assert not result.triggered


def test_stuck_not_triggered_with_different_tools() -> None:
    g = _fresh()
    g.check_stuck("search_docs", {"q": "test"})
    g.check_stuck("fetch_doc", {"q": "test"})
    result = g.check_stuck("web_search", {"q": "test"})
    assert not result.triggered


def test_stuck_resets_after_different_call() -> None:
    """Inserting a different call in the middle resets the streak."""
    g = _fresh()
    g.check_stuck("search_docs", {"q": "test"})
    g.check_stuck("search_docs", {"q": "test"})
    # Different call breaks the streak.
    g.check_stuck("fetch_doc", {"doc_id": "x"})
    # Resume identical calls — should need STUCK_THRESHOLD more to trigger.
    for _ in range(STUCK_THRESHOLD - 1):
        assert not g.check_stuck("search_docs", {"q": "test"}).triggered
    assert g.check_stuck("search_docs", {"q": "test"}).triggered


def test_stuck_args_order_independent() -> None:
    """Args are compared via sorted JSON so dict ordering does not matter."""
    g = _fresh()
    g.check_stuck("search_docs", {"b": 2, "a": 1})
    g.check_stuck("search_docs", {"a": 1, "b": 2})
    result = g.check_stuck("search_docs", {"b": 2, "a": 1})
    assert result.triggered


def test_stuck_detail_contains_tool_name() -> None:
    g = _fresh()
    for _ in range(STUCK_THRESHOLD):
        result = g.check_stuck("my_tool", {"x": 1})
    assert result.detail.get("repeated_tool") == "my_tool"


# ── timeout ───────────────────────────────────────────────────────────────────


def test_timeout_not_triggered_fresh() -> None:
    g = _fresh(timeout_secs=60.0)
    assert not g.check_timeout().triggered


def test_timeout_triggered_when_past_deadline() -> None:
    g = _fresh(timeout_secs=10.0, started_seconds_ago=11.0)
    result = g.check_timeout()
    assert result.triggered
    assert result.status == RunStatus.TIMEOUT
    assert result.reason == RunReason.TIMEOUT


def test_timeout_triggered_exactly_at_deadline() -> None:
    g = _fresh(timeout_secs=10.0, started_seconds_ago=10.0)
    # elapsed >= timeout_secs fires the guard.
    assert g.check_timeout().triggered


def test_timeout_detail_contains_timeout_secs() -> None:
    g = _fresh(timeout_secs=30.0, started_seconds_ago=31.0)
    result = g.check_timeout()
    assert result.detail.get("timeout_secs") == pytest.approx(30.0)


# ── remaining_seconds ─────────────────────────────────────────────────────────


def test_remaining_seconds_positive_for_fresh_guard() -> None:
    g = _fresh(timeout_secs=60.0)
    assert g.remaining_seconds() > 0.0


def test_remaining_seconds_minimum_is_positive() -> None:
    """Even when deadline has passed, remaining_seconds never returns <= 0."""
    g = _fresh(timeout_secs=0.001, started_seconds_ago=10.0)
    assert g.remaining_seconds() > 0.0


def test_remaining_seconds_decreases_over_time() -> None:
    g1 = _fresh(timeout_secs=60.0, started_seconds_ago=0.0)
    g2 = _fresh(timeout_secs=60.0, started_seconds_ago=5.0)
    assert g1.remaining_seconds() > g2.remaining_seconds()
