from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.config import settings


class CreateRunRequest(BaseModel):
    goal: str = Field(..., description="Plain-language goal for the agent to pursue.")
    max_steps: int = Field(default=20, ge=1, le=100)
    max_cost_usd: float = Field(default=0.50, gt=0.0, le=10.0)
    llm_backend: Literal["mock", "local"] = "mock"

    @field_validator("goal")
    @classmethod
    def goal_must_be_nonempty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("goal must not be empty")
        return v

    @model_validator(mode="after")
    def local_backend_requires_flag(self) -> "CreateRunRequest":
        if self.llm_backend == "local" and not settings.allow_local_llm:
            raise ValueError(
                "llm_backend='local' is not enabled on this server. "
                "Set ALLOW_LOCAL_LLM=true to enable optional local developer mode."
            )
        return self


class RunCreatedResponse(BaseModel):
    run_id: str


class StepResponse(BaseModel):
    step_number: int
    step_type: str
    status: str
    tool_name: str | None
    technical_label: str | None
    friendly_message: str
    cost: float
    raw_args: dict[str, Any] | None
    raw_result: dict[str, Any] | None
    created_at: datetime


class RunSummaryResponse(BaseModel):
    id: str
    goal: str
    status: str
    reason: str | None
    outcome_label: str
    human_status_message: str
    llm_backend: str
    total_cost: float
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class RunDetailResponse(RunSummaryResponse):
    final_answer: str | None
    pending_clarification: dict[str, Any] | None
    steps: list[StepResponse]


class RunListResponse(BaseModel):
    items: list[RunSummaryResponse]
    next_cursor: str | None
