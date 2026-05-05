"""Deterministic agent state machine.

This is the runtime. The LLM proposes; the state machine decides.

Control flow, guardrails, persistence, and termination are all owned here.
The LLM only sees a context dict and returns a proposal — it never executes
tools, transitions state, or decides when the run is done.

Guard integration
-----------------
Four safety guards run on every iteration:
  step_cap   — checked before the LLM call (no step consumed)
  timeout    — checked before the LLM call AND enforced via asyncio.wait_for
               on every tool call so a hanging tool is actively cancelled
  cost_cap   — checked after accumulating LLM call cost
  stuck      — checked after each tool call (3 identical calls in a row)
"""

import asyncio
import json
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.context_manager import build_context
from app.agent.guards import GuardManager
from app.agent.response_validator import ValidationError, validate_response
from app.db import repository
from app.db.models import Step
from app.llm.base import FinalResponse, ToolCallResponse
from app.llm.factory import get_llm_provider
from app.runs.states import TERMINAL_STATUSES, RunReason, RunStatus
from app.tools.registry import TOOLS
from app.tools.retriever import retrieve_tools_for_goal
from app.tools.runtime import execute_tool

logger = logging.getLogger(__name__)

# Default wall-clock timeout for the whole run.
_DEFAULT_TIMEOUT_SECS: float = 60.0


# ── Terminal helper ───────────────────────────────────────────────────────────


async def _terminate(
    session: AsyncSession,
    run_id: str,
    status: RunStatus,
    reason: RunReason,
    total_cost: float,
    step_number: int | None = None,
    step_detail: dict[str, Any] | None = None,
) -> None:
    """Persist an optional guardrail step then mark the run terminal."""
    if step_number is not None:
        await repository.create_step(
            session,
            run_id=run_id,
            step_number=step_number,
            step_type="guardrail",
            status="failed",
            tool_name=reason.value,
            result_json=json.dumps(step_detail or {"reason": reason.value}),
        )
    await repository.update_run(
        session,
        run_id,
        status=status.value,
        reason=reason.value,
        total_cost=total_cost,
        finished_at=datetime.now(UTC),
    )


# ── Public entry point ────────────────────────────────────────────────────────


async def execute_run(
    run_id: str,
    session: AsyncSession,
    *,
    timeout_secs: float = _DEFAULT_TIMEOUT_SECS,
) -> None:
    """Execute the agent loop for one run.

    Designed to be called directly in tests (deterministic, no background task
    indirection) and from ``_execute_run_background`` in production.

    Args:
        run_id:      Identifies the run row to execute.
        session:     AsyncSession to use for all DB operations.
        timeout_secs: Hard wall-clock ceiling for the whole run; overrideable
                      in tests so they complete quickly.
    """
    run = await repository.get_run(session, run_id)
    if run is None:
        # Background task may target the real DB while tests use an in-memory DB.
        logger.warning("execute_run called for unknown run_id %s — skipping", run_id)
        return

    if run.status in TERMINAL_STATUSES:
        logger.info("execute_run: run %s already terminal (%s) — skipping", run_id, run.status)
        return

    llm = get_llm_provider(run.llm_backend)

    started_at = datetime.now(UTC)
    await repository.update_run(
        session,
        run_id,
        status=RunStatus.RUNNING.value,
        started_at=started_at,
    )

    logger.info(
        "Run %s started | goal=%r | llm=%s | max_steps=%d | max_cost=%.2f",
        run_id, run.goal, run.llm_backend, run.max_steps, run.max_cost_usd,
    )

    guard = GuardManager(
        max_steps=run.max_steps,
        max_cost_usd=run.max_cost_usd,
        started_at=started_at,
        timeout_secs=timeout_secs,
    )

    past_steps: list[Step] = []
    total_cost = 0.0
    step_number = 0

    try:
        while True:
            step_number += 1

            # ── Guard: step cap ───────────────────────────────────────────────
            g = guard.check_step_cap(step_number)
            if g.triggered:
                logger.info("Run %s: step_cap at step %d (max %d)", run_id, step_number,
                            run.max_steps)
                await _terminate(session, run_id, g.status, g.reason, total_cost,
                                 step_number=step_number, step_detail=g.detail)
                return

            # ── Guard: timeout (pre-LLM belt-and-suspenders) ──────────────────
            g = guard.check_timeout()
            if g.triggered:
                logger.info("Run %s: timeout at step %d (%.1fs elapsed)", run_id, step_number,
                            guard.timeout_secs)
                await _terminate(session, run_id, g.status, g.reason, total_cost,
                                 step_number=step_number, step_detail=g.detail)
                return

            # ── Retrieve candidate tools and build context ────────────────────
            candidate_tool_names = retrieve_tools_for_goal(run.goal, TOOLS, k=5)
            context = build_context(run.goal, past_steps, candidate_tools=candidate_tool_names)

            # ── Call LLM ─────────────────────────────────────────────────────
            llm_response = await llm.call(context)

            # ── Validate before acting on model output ────────────────────────
            validation_result = validate_response(llm_response)

            if isinstance(validation_result, ValidationError):
                logger.warning("Run %s step %d: invalid LLM response — %s",
                               run_id, step_number, validation_result.reason)
                await repository.create_step(
                    session,
                    run_id=run_id,
                    step_number=step_number,
                    step_type="error",
                    status="failed",
                    result_json=json.dumps({
                        "error": "INVALID_MODEL_RESPONSE",
                        "detail": validation_result.reason,
                    }),
                )
                await _terminate(session, run_id, RunStatus.ERROR, RunReason.ERROR, total_cost)
                return

            # Accumulate LLM call cost.
            total_cost += validation_result.cost

            # ── Guard: cost cap (checked immediately after LLM cost lands) ────
            g = guard.check_cost_cap(total_cost)
            if g.triggered:
                logger.info("Run %s: cost_cap at step %d (%.4f USD >= %.4f limit)",
                            run_id, step_number, total_cost, run.max_cost_usd)
                await _terminate(session, run_id, g.status, g.reason, total_cost,
                                 step_number=step_number, step_detail=g.detail)
                return

            # ── Final answer ──────────────────────────────────────────────────
            if isinstance(validation_result, FinalResponse):
                await repository.create_step(
                    session,
                    run_id=run_id,
                    step_number=step_number,
                    step_type="final",
                    status="succeeded",
                    result_json=json.dumps({"content": validation_result.content}),
                    cost=validation_result.cost,
                )
                await repository.update_run(
                    session,
                    run_id,
                    status=RunStatus.SUCCEEDED.value,
                    reason=RunReason.SUCCEEDED.value,
                    total_cost=total_cost,
                    finished_at=datetime.now(UTC),
                )
                logger.info("Run %s succeeded after %d step(s)", run_id, step_number)
                return

            # ── Tool call ─────────────────────────────────────────────────────
            # After eliminating ValidationError and FinalResponse, mypy knows
            # validation_result is ToolCallResponse.
            tool_call: ToolCallResponse = validation_result

            # Hard timeout: actively cancel a hanging tool call.
            logger.info(
                "Run %s step %d: calling tool '%s' | args=%s",
                run_id, step_number, tool_call.tool_name,
                json.dumps(tool_call.args, default=str),
            )
            try:
                tool_result = await asyncio.wait_for(
                    execute_tool(tool_call.tool_name, tool_call.args, run_id=run_id),
                    timeout=guard.remaining_seconds(),
                )
            except TimeoutError:
                logger.info("Run %s: tool '%s' timed out at step %d",
                            run_id, tool_call.tool_name, step_number)
                await _terminate(
                    session, run_id,
                    RunStatus.TIMEOUT, RunReason.TIMEOUT, total_cost,
                    step_number=step_number,
                    step_detail={
                        "reason": "timeout",
                        "tool_name": tool_call.tool_name,
                        "timeout_secs": guard.timeout_secs,
                    },
                )
                return

            logger.info(
                "Run %s step %d: tool '%s' %s",
                run_id, step_number, tool_call.tool_name,
                "succeeded" if tool_result.ok else
                f"failed ({tool_result.error.code if tool_result.error else 'unknown'})",
            )

            # Persist the tool step.
            step = await repository.create_step(
                session,
                run_id=run_id,
                step_number=step_number,
                step_type="tool_call",
                status="succeeded" if tool_result.ok else "failed",
                tool_name=tool_call.tool_name,
                args_json=json.dumps(tool_call.args),
                result_json=json.dumps(tool_result.to_dict()),
                cost=tool_call.cost,
            )
            past_steps.append(step)

            # Persist running cost so GET /runs/{id} reflects live progress.
            await repository.update_run(session, run_id, total_cost=total_cost)

            # ── Guard: stuck detector (after persisting so the step is recorded) ──
            g = guard.check_stuck(tool_call.tool_name, tool_call.args)
            if g.triggered:
                logger.info("Run %s: stuck after %d identical calls to '%s'",
                            run_id, guard.stuck_threshold, tool_call.tool_name)
                await _terminate(session, run_id, g.status, g.reason, total_cost,
                                 step_number=step_number + 1, step_detail=g.detail)
                return

    except Exception:
        logger.exception("Unexpected error during run %s", run_id)
        try:
            await repository.update_run(
                session,
                run_id,
                status=RunStatus.ERROR.value,
                reason=RunReason.ERROR.value,
                finished_at=datetime.now(UTC),
            )
        except Exception:  # noqa: BLE001
            logger.exception("Also failed to mark run %s as error", run_id)
        raise
