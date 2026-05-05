from enum import StrEnum


class RunStatus(StrEnum):
    CREATED = "created"
    TRIAGING = "triaging"
    PLANNED = "planned"
    RUNNING = "running"
    WAITING_FOR_USER = "waiting_for_user"
    SUCCEEDED = "succeeded"
    STEP_CAP = "step_cap"
    COST_CAP = "cost_cap"
    STUCK = "stuck"
    TIMEOUT = "timeout"
    ERROR = "error"
    CANCELLED = "cancelled"


class RunReason(StrEnum):
    SUCCEEDED = "succeeded"
    STEP_CAP = "step_cap"
    COST_CAP = "cost_cap"
    STUCK = "stuck"
    TIMEOUT = "timeout"
    ERROR = "error"
    CANCELLED = "cancelled"
    NEEDS_CLARIFICATION = "needs_clarification"


TERMINAL_STATUSES: frozenset[RunStatus] = frozenset(
    {
        RunStatus.SUCCEEDED,
        RunStatus.STEP_CAP,
        RunStatus.COST_CAP,
        RunStatus.STUCK,
        RunStatus.TIMEOUT,
        RunStatus.ERROR,
        RunStatus.CANCELLED,
    }
)

ACTIVE_STATUSES: frozenset[RunStatus] = frozenset(
    {
        RunStatus.CREATED,
        RunStatus.TRIAGING,
        RunStatus.PLANNED,
        RunStatus.RUNNING,
    }
)
