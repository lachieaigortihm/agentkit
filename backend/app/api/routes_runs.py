import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.state_machine import execute_run
from app.api import schemas, serializers
from app.db import repository
from app.db.session import AsyncSessionLocal, get_session

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/runs", tags=["runs"])


async def _execute_run_background(run_id: str) -> None:
    """Background task: owns its own DB session, separate from the request session."""
    async with AsyncSessionLocal() as session:
        try:
            await execute_run(run_id, session)
        except Exception:
            # execute_run already persists an error state; this is a last-resort log.
            logger.exception("Unhandled error in background execution of run %s", run_id)


@router.post("", response_model=schemas.RunCreatedResponse)
async def create_run(
    body: schemas.CreateRunRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
) -> schemas.RunCreatedResponse:
    run = await repository.create_run(
        session,
        goal=body.goal,
        llm_backend=body.llm_backend,
        max_steps=body.max_steps,
        max_cost_usd=body.max_cost_usd,
    )
    background_tasks.add_task(_execute_run_background, run.id)
    return schemas.RunCreatedResponse(run_id=run.id)


@router.get("", response_model=schemas.RunListResponse)
async def list_runs(
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> schemas.RunListResponse:
    runs, next_cursor = await repository.list_runs(session, limit=limit, cursor=cursor)
    items = [
        schemas.RunSummaryResponse(
            id=run.id,
            goal=run.goal,
            status=run.status,
            reason=run.reason,
            outcome_label=serializers.outcome_label(run.status),
            human_status_message=serializers.human_status_message(run.status),
            llm_backend=run.llm_backend,
            total_cost=run.total_cost,
            created_at=run.created_at,
            started_at=run.started_at,
            finished_at=run.finished_at,
        )
        for run in runs
    ]
    return schemas.RunListResponse(items=items, next_cursor=next_cursor)


@router.get("/{run_id}", response_model=schemas.RunDetailResponse)
async def get_run(
    run_id: str,
    session: AsyncSession = Depends(get_session),
) -> schemas.RunDetailResponse:
    run = await repository.get_run(session, run_id)
    if run is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "RUN_NOT_FOUND", "message": f"No run found with id {run_id}"},
        )
    steps = await repository.get_steps_for_run(session, run.id)
    return schemas.RunDetailResponse(
        id=run.id,
        goal=run.goal,
        status=run.status,
        reason=run.reason,
        outcome_label=serializers.outcome_label(run.status),
        human_status_message=serializers.human_status_message(run.status),
        llm_backend=run.llm_backend,
        total_cost=run.total_cost,
        created_at=run.created_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
        final_answer=serializers.extract_final_answer(steps),
        pending_clarification=None,
        steps=[serializers.serialize_step(s) for s in steps],
    )
