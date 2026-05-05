"""Guard manager: the four safety guardrails for every agent run.

Guards are pure checks — they never write to the database. The state machine
calls them at the appropriate points in its loop and decides what to persist.

Guard              Trigger condition
-----------------  --------------------------------------------------
step_cap           step_number > max_steps
cost_cap           total_cost >= max_cost_usd
stuck              last N consecutive tool calls are identical (name + args)
timeout            wall-clock elapsed >= timeout_secs
"""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.runs.states import RunReason, RunStatus

# How many consecutive identical tool calls before declaring the agent stuck.
STUCK_THRESHOLD: int = 3


@dataclass
class GuardResult:
    """The outcome of a single guard check."""

    triggered: bool
    status: RunStatus = RunStatus.ERROR
    reason: RunReason = RunReason.ERROR
    detail: dict[str, Any] = field(default_factory=dict)


class GuardManager:
    """Stateful guard manager for one run.

    Create one instance per ``execute_run`` call and pass it into every
    guard check site in the loop.
    """

    def __init__(
        self,
        max_steps: int,
        max_cost_usd: float,
        started_at: datetime,
        timeout_secs: float = 60.0,
        stuck_threshold: int = STUCK_THRESHOLD,
    ) -> None:
        self._max_steps = max_steps
        self._max_cost_usd = max_cost_usd
        self._started_at = started_at
        self.timeout_secs = timeout_secs  # exposed for state machine logging
        self._stuck_threshold = stuck_threshold
        # Ring-buffer of (tool_name, stable_args_key) for stuck detection.
        self._recent_calls: list[tuple[str, str]] = []

    # ── Individual guard checks ───────────────────────────────────────────────

    def check_step_cap(self, step_number: int) -> GuardResult:
        """Fires when step_number has exceeded the per-run maximum."""
        if step_number > self._max_steps:
            return GuardResult(
                triggered=True,
                status=RunStatus.STEP_CAP,
                reason=RunReason.STEP_CAP,
                detail={"reason": "step_cap", "max_steps": self._max_steps},
            )
        return GuardResult(triggered=False)

    def check_cost_cap(self, total_cost: float) -> GuardResult:
        """Fires when accumulated cost meets or exceeds the per-run budget."""
        if total_cost >= self._max_cost_usd:
            return GuardResult(
                triggered=True,
                status=RunStatus.COST_CAP,
                reason=RunReason.COST_CAP,
                detail={
                    "reason": "cost_cap",
                    "max_cost_usd": self._max_cost_usd,
                    "actual_cost": total_cost,
                },
            )
        return GuardResult(triggered=False)

    def check_stuck(self, tool_name: str, args: dict[str, Any]) -> GuardResult:
        """Fires when the last N tool calls share the same name and arguments.

        The args key is stable (sorted JSON) so argument ordering cannot mask
        a genuine loop.
        """
        args_key = json.dumps(args, sort_keys=True)
        self._recent_calls.append((tool_name, args_key))

        # Only keep the last N entries to bound memory.
        if len(self._recent_calls) > self._stuck_threshold:
            self._recent_calls = self._recent_calls[-self._stuck_threshold :]

        if len(self._recent_calls) == self._stuck_threshold:
            if len(set(self._recent_calls)) == 1:
                return GuardResult(
                    triggered=True,
                    status=RunStatus.STUCK,
                    reason=RunReason.STUCK,
                    detail={
                        "reason": "stuck",
                        "repeated_tool": tool_name,
                        "threshold": self._stuck_threshold,
                    },
                )
        return GuardResult(triggered=False)

    def check_timeout(self) -> GuardResult:
        """Fires when wall-clock elapsed time meets or exceeds the deadline."""
        elapsed = self._elapsed_seconds()
        if elapsed >= self.timeout_secs:
            return GuardResult(
                triggered=True,
                status=RunStatus.TIMEOUT,
                reason=RunReason.TIMEOUT,
                detail={
                    "reason": "timeout",
                    "timeout_secs": self.timeout_secs,
                    "elapsed_secs": round(elapsed, 3),
                },
            )
        return GuardResult(triggered=False)

    def remaining_seconds(self) -> float:
        """Seconds left before the wall-clock timeout deadline.

        Returns at least 0.001 so asyncio.wait_for always gets a positive
        timeout — the TimeoutError path still fires when remaining is tiny.
        """
        remaining = self.timeout_secs - self._elapsed_seconds()
        return max(remaining, 0.001)

    # ── Internal ──────────────────────────────────────────────────────────────

    @property
    def stuck_threshold(self) -> int:
        return self._stuck_threshold

    def _elapsed_seconds(self) -> float:
        return (datetime.now(UTC) - self._started_at).total_seconds()
