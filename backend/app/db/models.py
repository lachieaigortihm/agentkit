import secrets
from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: f"run_{secrets.token_hex(8)}"
    )
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    llm_backend: Mapped[str] = mapped_column(String(16), nullable=False, default="mock")
    # Runtime limits stored so the agent loop can enforce them (used in Phase 2+).
    max_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    max_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.50)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Step(Base):
    __tablename__ = "steps"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: f"step_{secrets.token_hex(8)}"
    )
    run_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    step_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="succeeded")
    tool_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    args_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
