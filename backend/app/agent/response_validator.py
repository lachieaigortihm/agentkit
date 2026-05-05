"""Response validator: treats all LLM output as untrusted.

The mock LLM always returns valid output; this validator is the boundary that
keeps Phase 5A (local LLM mode) from bypassing safety checks with malformed
responses.
"""

from dataclasses import dataclass

from app.llm.base import FinalResponse, LLMResponse, ToolCallResponse


@dataclass
class ValidationError:
    """Returned when the LLM response fails structural validation."""

    reason: str


def validate_response(response: LLMResponse) -> LLMResponse | ValidationError:
    """Validate that the LLM response is safe to act on.

    Returns the response unchanged if valid, or a ``ValidationError`` describing
    the problem. The caller must check which was returned before acting.
    """
    if isinstance(response, ToolCallResponse):
        return _validate_tool_call(response)
    if isinstance(response, FinalResponse):
        return _validate_final(response)
    # Unreachable with the typed LLMResponse union, but guards future drift.
    return ValidationError(f"Unrecognised response type: {type(response).__name__}")


def _validate_tool_call(r: ToolCallResponse) -> ToolCallResponse | ValidationError:
    if not r.tool_name or not r.tool_name.strip():
        return ValidationError("tool_name must be a non-empty string")
    if not isinstance(r.args, dict):
        return ValidationError("args must be a dict")
    if r.cost < 0:
        return ValidationError(f"cost must be non-negative, got {r.cost}")
    return r


def _validate_final(r: FinalResponse) -> FinalResponse | ValidationError:
    if not r.content or not r.content.strip():
        return ValidationError("final content must be a non-empty string")
    if r.cost < 0:
        return ValidationError(f"cost must be non-negative, got {r.cost}")
    return r
