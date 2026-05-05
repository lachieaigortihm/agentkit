"""Integration tests for the full agent run lifecycle.

These tests call ``execute_run`` directly (bypassing BackgroundTasks) so the
state machine runs synchronously against the in-memory test database.  This
makes assertions on database state straightforward and deterministic.
"""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.state_machine import execute_run
from app.api.serializers import extract_final_answer
from app.db import repository
from app.runs.states import RunStatus
from app.tools.implementations import set_tool_delay

HAPPY_GOAL = "Summarise the Q3 report and email Alice"
DEFAULT_GOAL = "Find the current stock price"

# The happy-path scenario has exactly 5 tool calls + 1 final = 6 steps.
HAPPY_PATH_STEP_COUNT = 6
HAPPY_PATH_TOOL_STEP_COUNT = 5


# ── Happy path ────────────────────────────────────────────────────────────────


async def test_happy_path_run_succeeds(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED
    assert updated.reason == "succeeded"


async def test_happy_path_started_and_finished_at_set(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.started_at is not None
    assert updated.finished_at is not None
    assert updated.finished_at >= updated.started_at


async def test_happy_path_exact_step_count(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    assert len(steps) == HAPPY_PATH_STEP_COUNT


async def test_happy_path_tool_steps_present(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    tool_steps = [s for s in steps if s.step_type == "tool_call"]
    assert len(tool_steps) == HAPPY_PATH_TOOL_STEP_COUNT


async def test_happy_path_final_step_present(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    final_steps = [s for s in steps if s.step_type == "final"]
    assert len(final_steps) == 1


async def test_happy_path_step_numbers_are_sequential(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    numbers = [s.step_number for s in steps]
    assert numbers == list(range(1, len(steps) + 1))


async def test_happy_path_final_answer_content(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    answer = extract_final_answer(steps)
    assert answer is not None
    assert len(answer) > 10  # non-trivial content


async def test_happy_path_total_cost_equals_sum_of_step_costs(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    steps = await repository.get_steps_for_run(db_session, run.id)
    assert updated is not None
    expected = sum(s.cost for s in steps)
    assert abs(updated.total_cost - expected) < 1e-9


async def test_happy_path_tool_steps_have_costs(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    for step in steps:
        assert step.cost >= 0


async def test_happy_path_tool_steps_have_args_and_results(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    tool_steps = [s for s in steps if s.step_type == "tool_call"]
    for step in tool_steps:
        assert step.args_json is not None
        assert step.result_json is not None


async def test_happy_path_tool_sequence_is_correct(db_session: AsyncSession) -> None:
    """Verify the exact tool call order is deterministic."""
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    tool_steps = [s for s in steps if s.step_type == "tool_call"]
    tool_names = [s.tool_name for s in tool_steps]
    assert tool_names == [
        "search_docs",
        "fetch_doc",
        "summarise_text",
        "lookup_contact",
        "send_email",
    ]


# ── Default goal (2-step run) ─────────────────────────────────────────────────


async def test_default_goal_succeeds(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=DEFAULT_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED


async def test_default_goal_produces_2_steps(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=DEFAULT_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    # 1 tool call + 1 final = 2
    assert len(steps) == 2
    assert steps[0].step_type == "tool_call"
    assert steps[1].step_type == "final"


# ── Step cap guardrail ────────────────────────────────────────────────────────


async def test_step_cap_terminates_run(db_session: AsyncSession) -> None:
    # max_steps=1: step 1 executes a tool call; step 2 is blocked by the cap.
    run = await repository.create_run(db_session, goal=HAPPY_GOAL, max_steps=1)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.STEP_CAP
    assert updated.reason == "step_cap"


async def test_step_cap_persists_guardrail_step(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL, max_steps=1)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    guardrail_steps = [s for s in steps if s.step_type == "guardrail"]
    assert len(guardrail_steps) == 1
    assert guardrail_steps[0].tool_name == "step_cap"


async def test_step_cap_run_is_readable_via_api(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL, max_steps=1)
    await execute_run(run.id, db_session)

    resp = await client.get(f"/runs/{run.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "step_cap"
    assert data["reason"] == "step_cap"
    assert len(data["steps"]) >= 1


# ── Idempotency: already-terminal runs ───────────────────────────────────────


async def test_execute_run_skips_already_terminal_run(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    steps_after_first = await repository.get_steps_for_run(db_session, run.id)
    first_step_count = len(steps_after_first)

    # Second call must be a no-op.
    await execute_run(run.id, db_session)

    steps_after_second = await repository.get_steps_for_run(db_session, run.id)
    assert len(steps_after_second) == first_step_count


# ── Full stack: execute directly, read via API ────────────────────────────────


async def test_completed_run_readable_via_api(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    resp = await client.get(f"/runs/{run.id}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "succeeded"
    assert data["reason"] == "succeeded"
    assert data["final_answer"] is not None
    assert len(data["steps"]) == HAPPY_PATH_STEP_COUNT


async def test_completed_run_appears_in_list(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await repository.create_run(db_session, goal=HAPPY_GOAL)
    await execute_run(run.id, db_session)

    resp = await client.get("/runs")
    items = resp.json()["items"]
    ids = [item["id"] for item in items]
    assert run.id in ids

    # The list item should show the terminal status.
    item = next(i for i in items if i["id"] == run.id)
    assert item["status"] == "succeeded"
    assert item["outcome_label"] == "Complete"


async def test_missing_run_id_skips_gracefully(db_session: AsyncSession) -> None:
    """execute_run with a nonexistent run_id must return without raising."""
    await execute_run("run_doesnotexist", db_session)  # should not raise


# ── Weather retry scenario ────────────────────────────────────────────────────


async def test_weather_retry_run_succeeds(db_session: AsyncSession) -> None:
    """fetch_weather fails twice then succeeds; the run must still succeed."""
    run = await repository.create_run(db_session, goal="Get weather retry forecast")
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED


async def test_weather_retry_produces_correct_steps(db_session: AsyncSession) -> None:
    """Weather scenario: 1 tool step (fetch_weather) + 1 final = 2 steps."""
    run = await repository.create_run(db_session, goal="Get weather retry forecast")
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    assert len(steps) == 2
    assert steps[0].step_type == "tool_call"
    assert steps[0].tool_name == "fetch_weather"
    assert steps[1].step_type == "final"


async def test_weather_retry_tool_step_succeeded(db_session: AsyncSession) -> None:
    """The fetch_weather step must show status succeeded after retries."""
    run = await repository.create_run(db_session, goal="Get weather retry forecast")
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    weather_step = steps[0]
    assert weather_step.status == "succeeded"


# ── SQL semantic error scenario ───────────────────────────────────────────────


async def test_sql_error_run_succeeds(db_session: AsyncSession) -> None:
    """query_sql fails with a semantic error; the run still reaches final answer."""
    run = await repository.create_run(db_session, goal="Run bad sql query")
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED


async def test_sql_error_produces_correct_steps(db_session: AsyncSession) -> None:
    """SQL error scenario: 1 tool step (query_sql) + 1 final = 2 steps."""
    run = await repository.create_run(db_session, goal="Run bad sql query")
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    assert len(steps) == 2
    assert steps[0].step_type == "tool_call"
    assert steps[0].tool_name == "query_sql"
    assert steps[1].step_type == "final"


async def test_sql_error_tool_step_is_failed(db_session: AsyncSession) -> None:
    """The query_sql step should record status=failed because ok=False."""
    run = await repository.create_run(db_session, goal="Run bad sql query")
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    sql_step = steps[0]
    assert sql_step.status == "failed"


async def test_run_status_transitions_correctly(db_session: AsyncSession) -> None:
    """Verify created → running → succeeded status progression."""
    run = await repository.create_run(db_session, goal=DEFAULT_GOAL)
    assert run.status == "created"

    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    # Should not still be 'created' or 'running' — must be terminal.
    assert updated.status == RunStatus.SUCCEEDED
    assert updated.started_at is not None
    assert updated.finished_at is not None


# ── Cost cap guard ────────────────────────────────────────────────────────────


async def test_cost_cap_terminates_run(db_session: AsyncSession) -> None:
    """Set max_cost_usd below one LLM call cost so the cap fires immediately."""
    # Each LLM call costs 0.002; budget = 0.001 → cap after first call.
    run = await repository.create_run(db_session, goal=DEFAULT_GOAL, max_cost_usd=0.001)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.COST_CAP
    assert updated.reason == "cost_cap"


async def test_cost_cap_persists_guardrail_step(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=DEFAULT_GOAL, max_cost_usd=0.001)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    guardrail_steps = [s for s in steps if s.step_type == "guardrail"]
    assert len(guardrail_steps) == 1
    assert guardrail_steps[0].tool_name == "cost_cap"


async def test_cost_cap_total_cost_persisted(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=DEFAULT_GOAL, max_cost_usd=0.001)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    # Cost must be persisted even on cap termination.
    assert updated.total_cost > 0


async def test_cost_cap_readable_via_api(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await repository.create_run(db_session, goal=DEFAULT_GOAL, max_cost_usd=0.001)
    await execute_run(run.id, db_session)

    resp = await client.get(f"/runs/{run.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "cost_cap"
    assert data["reason"] == "cost_cap"


# ── Stuck guard ───────────────────────────────────────────────────────────────


async def test_stuck_terminates_run(db_session: AsyncSession) -> None:
    """Mock LLM returns the same tool call repeatedly — stuck detector fires."""
    run = await repository.create_run(db_session, goal="stuck loop forever", max_steps=20)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.STUCK
    assert updated.reason == "stuck"


async def test_stuck_persists_guardrail_step(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal="stuck loop forever", max_steps=20)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    guardrail_steps = [s for s in steps if s.step_type == "guardrail"]
    assert len(guardrail_steps) == 1
    assert guardrail_steps[0].tool_name == "stuck"


async def test_stuck_has_correct_tool_steps_before_guardrail(db_session: AsyncSession) -> None:
    """3 identical tool_call steps come first, then 1 guardrail = 4 steps total."""
    run = await repository.create_run(db_session, goal="stuck loop forever", max_steps=20)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    tool_steps = [s for s in steps if s.step_type == "tool_call"]
    guardrail_steps = [s for s in steps if s.step_type == "guardrail"]
    assert len(tool_steps) == 3
    assert len(guardrail_steps) == 1
    # Guardrail must come after the last tool step.
    assert guardrail_steps[0].step_number > tool_steps[-1].step_number


async def test_stuck_readable_via_api(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await repository.create_run(db_session, goal="stuck loop forever", max_steps=20)
    await execute_run(run.id, db_session)

    resp = await client.get(f"/runs/{run.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "stuck"
    assert data["reason"] == "stuck"


# ── Timeout guard ─────────────────────────────────────────────────────────────


async def test_timeout_terminates_run(db_session: AsyncSession) -> None:
    """Tool sleeps longer than timeout_secs — asyncio.wait_for cancels it."""
    set_tool_delay("web_search", 2.0)  # tool will sleep for 2 seconds
    run = await repository.create_run(db_session, goal="timeout slow web search")
    await execute_run(run.id, db_session, timeout_secs=0.05)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.TIMEOUT
    assert updated.reason == "timeout"


async def test_timeout_persists_guardrail_step(db_session: AsyncSession) -> None:
    set_tool_delay("web_search", 2.0)
    run = await repository.create_run(db_session, goal="timeout slow web search")
    await execute_run(run.id, db_session, timeout_secs=0.05)

    steps = await repository.get_steps_for_run(db_session, run.id)
    guardrail_steps = [s for s in steps if s.step_type == "guardrail"]
    assert len(guardrail_steps) == 1
    assert guardrail_steps[0].tool_name == "timeout"


async def test_timeout_finished_at_is_set(db_session: AsyncSession) -> None:
    set_tool_delay("web_search", 2.0)
    run = await repository.create_run(db_session, goal="timeout slow web search")
    await execute_run(run.id, db_session, timeout_secs=0.05)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.finished_at is not None


async def test_timeout_readable_via_api(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    set_tool_delay("web_search", 2.0)
    run = await repository.create_run(db_session, goal="timeout slow web search")
    await execute_run(run.id, db_session, timeout_secs=0.05)

    resp = await client.get(f"/runs/{run.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "timeout"
    assert data["reason"] == "timeout"


# ── Pricing scenario ──────────────────────────────────────────────────────────

PRICING_GOAL = "Can you give me a pricing summary for the ExpandIQ plans?"
# search_docs + fetch_doc + summarise_text + final = 4 steps
PRICING_STEP_COUNT = 4
PRICING_TOOL_STEP_COUNT = 3


async def test_pricing_run_succeeds(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=PRICING_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED
    assert updated.reason == "succeeded"


async def test_pricing_exact_step_count(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=PRICING_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    assert len(steps) == PRICING_STEP_COUNT


async def test_pricing_tool_sequence(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=PRICING_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    tool_steps = [s for s in steps if s.step_type == "tool_call"]
    assert [s.tool_name for s in tool_steps] == ["search_docs", "fetch_doc", "summarise_text"]


async def test_pricing_final_answer_contains_pricing_info(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=PRICING_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    answer = extract_final_answer(steps)
    assert answer is not None
    assert any(kw in answer.lower() for kw in ("starter", "pro", "enterprise", "pricing"))


# ── Book meeting scenario ─────────────────────────────────────────────────────

BOOK_MEETING_GOAL = "book a meeting with Bob to review the Q3 results"
# lookup_contact + create_calendar_event + send_email + final = 4 steps
BOOK_MEETING_STEP_COUNT = 4


async def test_book_meeting_run_succeeds(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=BOOK_MEETING_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED


async def test_book_meeting_exact_step_count(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=BOOK_MEETING_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    assert len(steps) == BOOK_MEETING_STEP_COUNT


async def test_book_meeting_tool_sequence(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=BOOK_MEETING_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    tool_steps = [s for s in steps if s.step_type == "tool_call"]
    assert [s.tool_name for s in tool_steps] == [
        "lookup_contact",
        "create_calendar_event",
        "send_email",
    ]


async def test_book_meeting_final_answer_mentions_bob(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=BOOK_MEETING_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    answer = extract_final_answer(steps)
    assert answer is not None
    assert "bob" in answer.lower()


# ── Translate scenario ────────────────────────────────────────────────────────

TRANSLATE_FR_GOAL = "translate the onboarding guide to French"
TRANSLATE_ES_GOAL = "translate the onboarding guide to Spanish"
# search_docs + fetch_doc + translate + final = 4 steps
TRANSLATE_STEP_COUNT = 4


async def test_translate_fr_run_succeeds(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=TRANSLATE_FR_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED


async def test_translate_fr_exact_step_count(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=TRANSLATE_FR_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    assert len(steps) == TRANSLATE_STEP_COUNT


async def test_translate_fr_tool_sequence(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=TRANSLATE_FR_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    tool_steps = [s for s in steps if s.step_type == "tool_call"]
    assert [s.tool_name for s in tool_steps] == ["search_docs", "fetch_doc", "translate"]


async def test_translate_es_run_succeeds(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=TRANSLATE_ES_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED


async def test_translate_es_uses_correct_tool(db_session: AsyncSession) -> None:
    """Confirm the translate tool is called (Spanish path uses same tool name)."""
    run = await repository.create_run(db_session, goal=TRANSLATE_ES_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    tool_steps = [s for s in steps if s.step_type == "tool_call"]
    assert tool_steps[-1].tool_name == "translate"


# ── Weather simple scenario ───────────────────────────────────────────────────

WEATHER_SIMPLE_GOAL = "What is the weather in Sydney today?"
# fetch_weather + final = 2 steps
WEATHER_SIMPLE_STEP_COUNT = 2


async def test_weather_simple_run_succeeds(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=WEATHER_SIMPLE_GOAL)
    await execute_run(run.id, db_session)

    updated = await repository.get_run(db_session, run.id)
    assert updated is not None
    assert updated.status == RunStatus.SUCCEEDED


async def test_weather_simple_exact_step_count(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=WEATHER_SIMPLE_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    assert len(steps) == WEATHER_SIMPLE_STEP_COUNT


async def test_weather_simple_tool_is_fetch_weather(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=WEATHER_SIMPLE_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    assert steps[0].tool_name == "fetch_weather"
    assert steps[1].step_type == "final"


async def test_weather_simple_final_answer_contains_city(db_session: AsyncSession) -> None:
    run = await repository.create_run(db_session, goal=WEATHER_SIMPLE_GOAL)
    await execute_run(run.id, db_session)

    steps = await repository.get_steps_for_run(db_session, run.id)
    answer = extract_final_answer(steps)
    assert answer is not None
    assert "sydney" in answer.lower()
