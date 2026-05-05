import base64
from datetime import datetime
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Run, Step
from app.runs.states import RunStatus


async def create_run(
    session: AsyncSession,
    *,
    goal: str,
    llm_backend: str = "mock",
    max_steps: int = 20,
    max_cost_usd: float = 0.50,
) -> Run:
    run = Run(
        goal=goal,
        status=RunStatus.CREATED.value,
        llm_backend=llm_backend,
        max_steps=max_steps,
        max_cost_usd=max_cost_usd,
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return run


async def get_run(session: AsyncSession, run_id: str) -> Run | None:
    result = await session.execute(select(Run).where(Run.id == run_id))
    return result.scalar_one_or_none()


async def get_steps_for_run(session: AsyncSession, run_id: str) -> list[Step]:
    result = await session.execute(
        select(Step).where(Step.run_id == run_id).order_by(Step.step_number)
    )
    return list(result.scalars().all())


async def list_runs(
    session: AsyncSession,
    limit: int = 20,
    cursor: str | None = None,
) -> tuple[list[Run], str | None]:
    """Return (runs, next_cursor). Ordered newest-first.

    Cursor encodes the (created_at, id) of the last seen item so pagination
    is stable even if two runs share the same timestamp.
    """
    stmt = select(Run).order_by(Run.created_at.desc(), Run.id.desc())

    if cursor:
        decoded = base64.urlsafe_b64decode(cursor.encode()).decode()
        cursor_ts_str, cursor_id = decoded.rsplit("|", 1)
        cursor_ts = datetime.fromisoformat(cursor_ts_str)
        stmt = stmt.where(
            or_(
                Run.created_at < cursor_ts,
                and_(Run.created_at == cursor_ts, Run.id < cursor_id),
            )
        )

    stmt = stmt.limit(limit + 1)
    result = await session.execute(stmt)
    runs = list(result.scalars().all())

    next_cursor: str | None = None
    if len(runs) > limit:
        runs = runs[:limit]
        last = runs[-1]
        raw = f"{last.created_at.isoformat()}|{last.id}"
        next_cursor = base64.urlsafe_b64encode(raw.encode()).decode()

    return runs, next_cursor


async def update_run(session: AsyncSession, run_id: str, **kwargs: Any) -> Run | None:
    run = await get_run(session, run_id)
    if run is None:
        return None
    for key, value in kwargs.items():
        setattr(run, key, value)
    await session.commit()
    await session.refresh(run)
    return run


async def create_step(
    session: AsyncSession,
    *,
    run_id: str,
    step_number: int,
    step_type: str,
    status: str = "succeeded",
    tool_name: str | None = None,
    args_json: str | None = None,
    result_json: str | None = None,
    cost: float = 0.0,
) -> Step:
    step = Step(
        run_id=run_id,
        step_number=step_number,
        step_type=step_type,
        status=status,
        tool_name=tool_name,
        args_json=args_json,
        result_json=result_json,
        cost=cost,
    )
    session.add(step)
    await session.commit()
    await session.refresh(step)
    return step
