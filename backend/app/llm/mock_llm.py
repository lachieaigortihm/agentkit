"""Deterministic mock LLM.

Responses are scripted per-scenario. Given the same goal and the same number of
past steps, ``MockLLMProvider.call`` always returns the same result. No network
calls are made.

Adding a new scenario means adding a keyword-detection helper and a step
sequence. Existing scenarios must not be changed without updating their tests.
"""

from app.llm.base import (
    FinalResponse,
    LLMContext,
    LLMProvider,
    LLMResponse,
    ToolCallResponse,
)

_COST_PER_CALL: float = 0.002  # USD — small enough to stay under default max_cost_usd


# ── Scenario: Happy path ──────────────────────────────────────────────────────
#
# Goal keywords that trigger this scenario (≥2 must match).
_HAPPY_PATH_KEYWORDS: frozenset[str] = frozenset(
    {"q3", "report", "summarise", "summarize", "email", "alice"}
)

# The exact scripted sequence for the happy-path goal.
# Indexed by ``len(context.past_steps)`` at call time.
_HAPPY_PATH_SEQUENCE: list[LLMResponse] = [
    ToolCallResponse(
        tool_name="search_docs",
        args={"q": "Q3 report"},
        cost=_COST_PER_CALL,
    ),
    ToolCallResponse(
        tool_name="fetch_doc",
        args={"doc_id": "doc_q3_report"},
        cost=_COST_PER_CALL,
    ),
    ToolCallResponse(
        tool_name="summarise_text",
        args={"text": "Q3 revenue grew 12%. Support volume fell 8%."},
        cost=_COST_PER_CALL,
    ),
    ToolCallResponse(
        tool_name="lookup_contact",
        args={"name": "Alice"},
        cost=_COST_PER_CALL,
    ),
    ToolCallResponse(
        tool_name="send_email",
        args={
            "to": "alice@example.com",
            "subject": "Q3 Summary",
            "body": "Revenue up 12%, support volume down 8%.",
            "idempotency_key": "happy_path_send_001",
        },
        cost=_COST_PER_CALL,
    ),
    FinalResponse(
        content=(
            "The Q3 report was summarised and emailed to Alice. "
            "Revenue grew 12% while support volume fell 8%."
        ),
        cost=_COST_PER_CALL,
    ),
]


def _matches_happy_path(goal: str) -> bool:
    words = set(goal.lower().split())
    return len(words & _HAPPY_PATH_KEYWORDS) >= 2


# ── Scenario: Weather retry ───────────────────────────────────────────────────
# Triggers when goal contains "weather" AND "retry".
_WEATHER_KEYWORDS: frozenset[str] = frozenset({"weather", "retry"})


def _matches_weather_retry(goal: str) -> bool:
    words = set(goal.lower().split())
    return _WEATHER_KEYWORDS.issubset(words)


_WEATHER_SEQUENCE: list[LLMResponse] = [
    ToolCallResponse(
        tool_name="fetch_weather",
        args={"city": "Sydney"},
        cost=_COST_PER_CALL,
    ),
    FinalResponse(
        content="The weather in Sydney is 22°C and Sunny.",
        cost=_COST_PER_CALL,
    ),
]


# ── Scenario: Stuck loop ─────────────────────────────────────────────────────
# Triggers when goal contains both "stuck" and "loop".
# Always returns the same tool call to exercise the stuck detector.
_STUCK_KEYWORDS: frozenset[str] = frozenset({"stuck", "loop"})


def _matches_stuck(goal: str) -> bool:
    words = set(goal.lower().split())
    return _STUCK_KEYWORDS.issubset(words)


# ── Scenario: Timeout (slow tool) ────────────────────────────────────────────
# Triggers when goal contains both "timeout" and "slow".
# Calls web_search so the integration test can inject a delay on that tool.
_TIMEOUT_KEYWORDS: frozenset[str] = frozenset({"timeout", "slow"})


def _matches_timeout(goal: str) -> bool:
    words = set(goal.lower().split())
    return _TIMEOUT_KEYWORDS.issubset(words)


# ── Scenario: SQL semantic error ──────────────────────────────────────────────
# Triggers when goal contains "sql" AND ("bad" OR "query").
_SQL_ERROR_KEYWORDS: frozenset[str] = frozenset({"sql", "bad", "query"})


def _matches_sql_error(goal: str) -> bool:
    words = set(goal.lower().split())
    return len(words & _SQL_ERROR_KEYWORDS) >= 2


_SQL_ERROR_SEQUENCE: list[LLMResponse] = [
    ToolCallResponse(
        tool_name="query_sql",
        args={"sql": "SELECT * FROM bad_table"},
        cost=_COST_PER_CALL,
    ),
    FinalResponse(
        content="The SQL query failed because the table does not exist.",
        cost=_COST_PER_CALL,
    ),
]


# ── MockLLMProvider ───────────────────────────────────────────────────────────


class MockLLMProvider(LLMProvider):
    """Deterministic mock LLM for the core assignment and all automated tests.

    Scenario dispatch is intentionally transparent — every decision is a plain
    Python condition on the goal string and step count.
    """

    async def call(self, context: LLMContext) -> LLMResponse:
        step_index = len(context.past_steps)

        if _matches_happy_path(context.goal):
            return self._happy_path(step_index)

        if _matches_weather_retry(context.goal):
            return self._from_sequence(_WEATHER_SEQUENCE, step_index)

        if _matches_sql_error(context.goal):
            return self._from_sequence(_SQL_ERROR_SEQUENCE, step_index)

        if _matches_stuck(context.goal):
            # Always return the same tool call — the stuck detector fires after 3.
            return ToolCallResponse(
                tool_name="search_docs",
                args={"q": "loop_test"},
                cost=_COST_PER_CALL,
            )

        if _matches_timeout(context.goal):
            # Call web_search so the integration test can inject a delay on it.
            return ToolCallResponse(
                tool_name="web_search",
                args={"q": "slow query"},
                cost=_COST_PER_CALL,
            )

        return self._default(context.goal, step_index)

    # ── Scenario implementations ──────────────────────────────────────────────

    def _happy_path(self, step_index: int) -> LLMResponse:
        if step_index < len(_HAPPY_PATH_SEQUENCE):
            return _HAPPY_PATH_SEQUENCE[step_index]
        return FinalResponse(
            content="The Q3 report was summarised and emailed to Alice.",
            cost=_COST_PER_CALL,
        )

    def _from_sequence(self, sequence: list[LLMResponse], step_index: int) -> LLMResponse:
        """Return the indexed item from a scripted sequence, or a final answer."""
        if step_index < len(sequence):
            return sequence[step_index]
        return FinalResponse(content="Task complete.", cost=_COST_PER_CALL)

    def _default(self, goal: str, step_index: int) -> LLMResponse:
        """Any unrecognised goal: search once, then produce a final answer."""
        if step_index == 0:
            return ToolCallResponse(
                tool_name="search_docs",
                args={"q": goal[:100]},
                cost=_COST_PER_CALL,
            )
        return FinalResponse(
            content=f"I completed a search related to: {goal}",
            cost=_COST_PER_CALL,
        )
