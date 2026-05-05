"""Unit tests for the retry policy.

Tests the should_retry() predicate in isolation — no tool calls made.
"""

import pytest

from app.tools.retry_policy import MAX_RETRIES, should_retry
from app.tools.schemas import ToolError, ToolResult


def _ok() -> ToolResult:
    return ToolResult(ok=True, data={"result": "ok"}, error=None)


def _recoverable(code: str = "TRANSIENT") -> ToolResult:
    return ToolResult(
        ok=False,
        data=None,
        error=ToolError(code=code, message="transient failure", recoverable=True),
    )


def _permanent(code: str = "SEMANTIC") -> ToolResult:
    return ToolResult(
        ok=False,
        data=None,
        error=ToolError(code=code, message="permanent failure", recoverable=False),
    )


def _no_error() -> ToolResult:
    return ToolResult(ok=False, data=None, error=None)


# ── Successful results are never retried ──────────────────────────────────────


def test_success_is_never_retried_at_attempt_0() -> None:
    assert should_retry(_ok(), 0) is False


def test_success_is_never_retried_at_attempt_1() -> None:
    assert should_retry(_ok(), 1) is False


# ── Recoverable errors are retried up to MAX_RETRIES ─────────────────────────


def test_recoverable_retried_at_attempt_0() -> None:
    assert should_retry(_recoverable(), 0) is True


def test_recoverable_retried_at_attempt_max_minus_1() -> None:
    assert should_retry(_recoverable(), MAX_RETRIES - 1) is True


def test_recoverable_not_retried_at_attempt_max() -> None:
    assert should_retry(_recoverable(), MAX_RETRIES) is False


def test_recoverable_not_retried_beyond_max() -> None:
    assert should_retry(_recoverable(), MAX_RETRIES + 5) is False


# ── Permanent (semantic) errors are never retried ────────────────────────────


@pytest.mark.parametrize("attempt", [0, 1, 2, 10])
def test_permanent_error_never_retried(attempt: int) -> None:
    assert should_retry(_permanent(), attempt) is False


# ── Malformed results (ok=False but no error object) are not retried ──────────


def test_no_error_object_not_retried() -> None:
    assert should_retry(_no_error(), 0) is False


# ── MAX_RETRIES constant is sane ──────────────────────────────────────────────


def test_max_retries_is_positive() -> None:
    assert MAX_RETRIES > 0


def test_max_retries_is_2() -> None:
    """The spec requires exactly 2 retries."""
    assert MAX_RETRIES == 2
