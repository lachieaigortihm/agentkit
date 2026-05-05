"""Convert persisted model state into frontend-friendly API shapes.

These functions are pure — they read models and produce display data
without touching the database.
"""

import json
from typing import Any

from app.api.schemas import StepResponse
from app.db.models import Step

_STATUS_MESSAGES: dict[str, str] = {
    "created": "The run has been created and is queued.",
    "triaging": "The agent is assessing the goal.",
    "planned": "The agent has a plan and is ready to start.",
    "running": "The agent is working through the next step.",
    "waiting_for_user": "The agent needs your input before it can continue.",
    "succeeded": "The run completed successfully.",
    "step_cap": "The run stopped because it reached the maximum number of steps.",
    "cost_cap": "The run stopped because it reached the configured budget.",
    "stuck": "The run stopped because the agent repeated the same action too many times.",
    "timeout": "The run stopped because it exceeded the time limit.",
    "error": "The run stopped because an error occurred.",
    "cancelled": "The run was cancelled.",
}

_OUTCOME_LABELS: dict[str, str] = {
    "created": "Queued",
    "triaging": "Starting",
    "planned": "Ready",
    "running": "Working",
    "waiting_for_user": "Needs input",
    "succeeded": "Complete",
    "step_cap": "Step limit reached",
    "cost_cap": "Budget reached",
    "stuck": "Agent got stuck",
    "timeout": "Timed out",
    "error": "Error",
    "cancelled": "Cancelled",
}

# Maps tool_name -> a format string whose placeholders match common arg keys.
_TOOL_FRIENDLY_TEMPLATES: dict[str, str] = {
    "search_docs": 'Searching documents for "{q}".',
    "fetch_doc": 'Fetching document "{doc_id}".',
    "send_email": "Sending email to {to}.",
    "lookup_contact": 'Looking up contact "{name}".',
    "fetch_weather": "Getting weather for {city}.",
    "query_sql": "Running a SQL query.",
    "summarise_text": "Summarising text.",
    "translate": "Translating text.",
    "web_search": 'Searching the web for "{q}".',
    "create_calendar_event": "Creating a calendar event.",
}


def human_status_message(status: str) -> str:
    return _STATUS_MESSAGES.get(status, f"Status: {status}.")


def outcome_label(status: str) -> str:
    return _OUTCOME_LABELS.get(status, status.replace("_", " ").title())


def extract_final_answer(steps: list[Step]) -> str | None:
    """Find the final-answer step and return its content, or None."""
    for step in steps:
        if step.step_type == "final" and step.result_json:
            try:
                data: dict[str, Any] = json.loads(step.result_json)
                content = data.get("content")
                return str(content) if content is not None else None
            except (json.JSONDecodeError, AttributeError):
                pass
    return None


def _step_friendly_message(step: Step) -> str:
    if step.step_type == "final":
        return "Run completed with a final answer."
    if step.step_type == "guardrail":
        guard = step.tool_name or "unknown guard"
        return f"Safety guard stopped the run ({guard})."
    if step.step_type == "error":
        return "The run encountered an error."
    if step.step_type == "tool_call" and step.tool_name:
        template = _TOOL_FRIENDLY_TEMPLATES.get(step.tool_name)
        if template:
            args: dict[str, Any] = {}
            if step.args_json:
                try:
                    args = json.loads(step.args_json)
                except json.JSONDecodeError:
                    pass
            try:
                return template.format(**args)
            except KeyError:
                return f"Running {step.tool_name}."
        return f"Running {step.tool_name}."
    return f"Step {step.step_number}: {step.step_type}."


def serialize_step(step: Step) -> StepResponse:
    raw_args: dict[str, Any] | None = None
    raw_result: dict[str, Any] | None = None
    if step.args_json:
        try:
            raw_args = json.loads(step.args_json)
        except json.JSONDecodeError:
            pass
    if step.result_json:
        try:
            raw_result = json.loads(step.result_json)
        except json.JSONDecodeError:
            pass
    return StepResponse(
        step_number=step.step_number,
        step_type=step.step_type,
        status=step.status,
        tool_name=step.tool_name,
        technical_label=step.tool_name,
        friendly_message=_step_friendly_message(step),
        cost=step.cost,
        raw_args=raw_args,
        raw_result=raw_result,
        created_at=step.created_at,
    )
