"""Context manager: controls what the LLM sees on each call.

Intentionally conservative — only the most recent steps are included.
"""

import json
from typing import Any

from app.db.models import Step
from app.llm.base import LLMContext, StepSummary

# Number of recent steps to include. Older steps are dropped to bound context size.
_MAX_PAST_STEPS = 5


def build_context(
    goal: str,
    past_steps: list[Step],
    candidate_tools: list[str] | None = None,
) -> LLMContext:
    """Build the context object the LLM receives on each call.

    Truncates to the most recent ``_MAX_PAST_STEPS`` completed steps.
    Passes the retrieved tool names so the mock LLM can assert they're present.
    """
    recent = past_steps[-_MAX_PAST_STEPS:]
    return LLMContext(
        goal=goal,
        past_steps=[_summarise_step(s) for s in recent],
        candidate_tools=candidate_tools or [],
    )


def _summarise_step(step: Step) -> StepSummary:
    args: dict[str, Any] | None = None
    result: dict[str, Any] | None = None
    if step.args_json:
        try:
            args = json.loads(step.args_json)
        except json.JSONDecodeError:
            pass
    if step.result_json:
        try:
            result = json.loads(step.result_json)
        except json.JSONDecodeError:
            pass
    return StepSummary(
        step_number=step.step_number,
        step_type=step.step_type,
        tool_name=step.tool_name,
        args=args,
        result=result,
    )
