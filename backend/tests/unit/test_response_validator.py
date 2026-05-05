"""Unit tests for the response validator.

The validator is the boundary between model output and runtime action.
It must reject anything that would cause the state machine to misbehave.
"""

from app.agent.response_validator import ValidationError, validate_response
from app.llm.base import FinalResponse, ToolCallResponse

# ── Valid responses pass through unchanged ────────────────────────────────────


def test_valid_tool_call_passes_through() -> None:
    resp = ToolCallResponse(tool_name="search_docs", args={"q": "test"}, cost=0.002)
    result = validate_response(resp)
    assert result is resp


def test_valid_final_passes_through() -> None:
    resp = FinalResponse(content="Here is the answer.", cost=0.001)
    result = validate_response(resp)
    assert result is resp


def test_zero_cost_is_valid_for_tool_call() -> None:
    resp = ToolCallResponse(tool_name="search_docs", args={}, cost=0.0)
    result = validate_response(resp)
    assert result is resp


def test_zero_cost_is_valid_for_final() -> None:
    resp = FinalResponse(content="Done.", cost=0.0)
    result = validate_response(resp)
    assert result is resp


def test_empty_args_dict_is_valid() -> None:
    resp = ToolCallResponse(tool_name="summarise_text", args={}, cost=0.001)
    result = validate_response(resp)
    assert result is resp


# ── tool_name validation ──────────────────────────────────────────────────────


def test_empty_tool_name_fails() -> None:
    resp = ToolCallResponse(tool_name="", args={}, cost=0.001)
    result = validate_response(resp)
    assert isinstance(result, ValidationError)
    assert "tool_name" in result.reason


def test_whitespace_only_tool_name_fails() -> None:
    resp = ToolCallResponse(tool_name="   ", args={}, cost=0.001)
    result = validate_response(resp)
    assert isinstance(result, ValidationError)


# ── content validation ────────────────────────────────────────────────────────


def test_empty_final_content_fails() -> None:
    resp = FinalResponse(content="", cost=0.001)
    result = validate_response(resp)
    assert isinstance(result, ValidationError)
    assert "content" in result.reason


def test_whitespace_only_final_content_fails() -> None:
    resp = FinalResponse(content="   ", cost=0.001)
    result = validate_response(resp)
    assert isinstance(result, ValidationError)


# ── cost validation ───────────────────────────────────────────────────────────


def test_negative_cost_tool_call_fails() -> None:
    resp = ToolCallResponse(tool_name="search_docs", args={}, cost=-0.001)
    result = validate_response(resp)
    assert isinstance(result, ValidationError)
    assert "cost" in result.reason


def test_negative_cost_final_fails() -> None:
    resp = FinalResponse(content="Done.", cost=-0.001)
    result = validate_response(resp)
    assert isinstance(result, ValidationError)
    assert "cost" in result.reason


# ── ValidationError carries a reason ─────────────────────────────────────────


def test_validation_error_has_non_empty_reason() -> None:
    resp = ToolCallResponse(tool_name="", args={}, cost=0.0)
    result = validate_response(resp)
    assert isinstance(result, ValidationError)
    assert result.reason.strip()


# ── Type narrowing: result can be used safely after isinstance check ──────────


def test_isinstance_narrowing_works() -> None:
    """Verify the union type narrows correctly so state machine code type-checks."""
    resp = ToolCallResponse(tool_name="search_docs", args={"q": "x"}, cost=0.001)
    result = validate_response(resp)
    if isinstance(result, ValidationError):
        raise AssertionError("Should not be a ValidationError")
    if isinstance(result, FinalResponse):
        raise AssertionError("Should not be a FinalResponse")
    # Must be ToolCallResponse here — mypy narrows correctly.
    assert result.tool_name == "search_docs"
