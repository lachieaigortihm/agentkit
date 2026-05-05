from datetime import UTC, datetime

import pytest

from app.api.serializers import (
    extract_final_answer,
    human_status_message,
    outcome_label,
    serialize_step,
)
from app.db.models import Step


def _make_step(
    *,
    step_number: int = 1,
    step_type: str = "tool_call",
    status: str = "succeeded",
    tool_name: str | None = None,
    args_json: str | None = None,
    result_json: str | None = None,
    cost: float = 0.0,
) -> Step:
    step = Step(
        run_id="run_test",
        step_number=step_number,
        step_type=step_type,
        status=status,
        tool_name=tool_name,
        args_json=args_json,
        result_json=result_json,
        cost=cost,
    )
    # Default fires on DB insert; set it explicitly for unit tests.
    step.created_at = datetime.now(UTC)
    return step


# ── human_status_message ─────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "status, fragment",
    [
        ("created", "created"),
        ("running", "working"),
        ("succeeded", "successfully"),
        ("step_cap", "maximum number"),
        ("cost_cap", "budget"),
        ("stuck", "repeated"),
        ("timeout", "time limit"),
        ("error", "error"),
        ("cancelled", "cancelled"),
        ("waiting_for_user", "input"),
    ],
)
def test_human_status_message_contains_keyword(status: str, fragment: str) -> None:
    assert fragment.lower() in human_status_message(status).lower()


def test_human_status_message_unknown_falls_back() -> None:
    msg = human_status_message("some_future_status")
    assert "some_future_status" in msg


# ── outcome_label ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "status, label",
    [
        ("succeeded", "Complete"),
        ("running", "Working"),
        ("step_cap", "Step limit reached"),
        ("cost_cap", "Budget reached"),
        ("stuck", "Agent got stuck"),
        ("timeout", "Timed out"),
        ("error", "Error"),
        ("waiting_for_user", "Needs input"),
        ("created", "Queued"),
    ],
)
def test_outcome_label(status: str, label: str) -> None:
    assert outcome_label(status) == label


# ── extract_final_answer ──────────────────────────────────────────────────────

def test_extract_final_answer_none_when_no_final_step() -> None:
    steps = [_make_step(step_number=1, step_type="tool_call", tool_name="search_docs")]
    assert extract_final_answer(steps) is None


def test_extract_final_answer_returns_content() -> None:
    steps = [
        _make_step(step_number=1, step_type="tool_call", tool_name="search_docs"),
        _make_step(
            step_number=2,
            step_type="final",
            result_json='{"content": "The answer is 42."}',
        ),
    ]
    assert extract_final_answer(steps) == "The answer is 42."


def test_extract_final_answer_ignores_malformed_json() -> None:
    steps = [_make_step(step_number=1, step_type="final", result_json="not json {{")]
    assert extract_final_answer(steps) is None


def test_extract_final_answer_empty_list() -> None:
    assert extract_final_answer([]) is None


# ── serialize_step / friendly_message ─────────────────────────────────────────

def test_serialize_step_search_docs_includes_query() -> None:
    step = _make_step(tool_name="search_docs", args_json='{"q": "Q3 report"}')
    out = serialize_step(step)
    assert "Q3 report" in out.friendly_message
    assert "Searching" in out.friendly_message


def test_serialize_step_unknown_tool_name_in_message() -> None:
    step = _make_step(tool_name="mystery_tool_xyz")
    out = serialize_step(step)
    assert "mystery_tool_xyz" in out.friendly_message


def test_serialize_step_final_type() -> None:
    step = _make_step(step_type="final")
    out = serialize_step(step)
    msg = out.friendly_message.lower()
    assert "final answer" in msg or "completed" in msg


def test_serialize_step_guardrail_type() -> None:
    step = _make_step(step_type="guardrail", tool_name="step_cap")
    out = serialize_step(step)
    msg = out.friendly_message.lower()
    assert "guard" in msg or "safety" in msg


def test_serialize_step_raw_args_parsed() -> None:
    step = _make_step(tool_name="search_docs", args_json='{"q": "hello"}')
    out = serialize_step(step)
    assert out.raw_args == {"q": "hello"}


def test_serialize_step_raw_result_parsed() -> None:
    step = _make_step(
        step_type="tool_call",
        result_json='{"ok": true, "data": {"ids": ["doc1"]}, "error": null}',
    )
    out = serialize_step(step)
    assert out.raw_result is not None
    assert out.raw_result["ok"] is True


def test_serialize_step_malformed_args_returns_none() -> None:
    step = _make_step(tool_name="search_docs", args_json="not json")
    out = serialize_step(step)
    assert out.raw_args is None


def test_serialize_step_tool_name_passthrough() -> None:
    step = _make_step(tool_name="fetch_doc", args_json='{"doc_id": "d1"}')
    out = serialize_step(step)
    assert out.tool_name == "fetch_doc"
    assert out.technical_label == "fetch_doc"


def test_serialize_step_cost_passthrough() -> None:
    step = _make_step(tool_name="search_docs", cost=0.003)
    out = serialize_step(step)
    assert out.cost == pytest.approx(0.003)
