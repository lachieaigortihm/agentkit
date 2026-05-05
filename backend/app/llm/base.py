"""LLM provider interface and shared data types.

The state machine treats the LLM as an *unreliable planner* that may propose
a tool call or a final answer. All decision-making stays in the state machine;
the provider only translates context into a proposal.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TypeAlias


@dataclass
class ToolCallResponse:
    """LLM is proposing a single tool call."""

    tool_name: str
    args: dict[str, Any]
    cost: float  # mock token cost in USD for this call


@dataclass
class FinalResponse:
    """LLM has produced a final answer — no more tool calls."""

    content: str
    cost: float


# Every provider must return one of these two types.
LLMResponse: TypeAlias = ToolCallResponse | FinalResponse


@dataclass
class StepSummary:
    """Lightweight representation of one completed step for LLM context."""

    step_number: int
    step_type: str
    tool_name: str | None
    args: dict[str, Any] | None
    result: dict[str, Any] | None


@dataclass
class LLMContext:
    """Everything the LLM sees on a single call."""

    goal: str
    past_steps: list[StepSummary]
    candidate_tools: list[str] = field(default_factory=list)  # tool names surfaced by retriever


class LLMProvider(ABC):
    @abstractmethod
    async def call(self, context: LLMContext) -> LLMResponse: ...
