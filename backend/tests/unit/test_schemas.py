import pytest
from pydantic import ValidationError

from app.api.schemas import CreateRunRequest


def test_valid_request_defaults() -> None:
    req = CreateRunRequest(goal="Do something useful")
    assert req.goal == "Do something useful"
    assert req.max_steps == 20
    assert req.max_cost_usd == 0.50
    assert req.llm_backend == "mock"


def test_goal_is_trimmed() -> None:
    req = CreateRunRequest(goal="  Find the report  ")
    assert req.goal == "Find the report"


def test_empty_goal_raises() -> None:
    with pytest.raises(ValidationError):
        CreateRunRequest(goal="")


def test_whitespace_only_goal_raises() -> None:
    with pytest.raises(ValidationError):
        CreateRunRequest(goal="   ")


def test_max_steps_zero_raises() -> None:
    with pytest.raises(ValidationError):
        CreateRunRequest(goal="Do it", max_steps=0)


def test_max_steps_over_100_raises() -> None:
    with pytest.raises(ValidationError):
        CreateRunRequest(goal="Do it", max_steps=101)


def test_max_steps_boundary_min() -> None:
    req = CreateRunRequest(goal="Do it", max_steps=1)
    assert req.max_steps == 1


def test_max_steps_boundary_max() -> None:
    req = CreateRunRequest(goal="Do it", max_steps=100)
    assert req.max_steps == 100


def test_max_cost_zero_raises() -> None:
    with pytest.raises(ValidationError):
        CreateRunRequest(goal="Do it", max_cost_usd=0.0)


def test_max_cost_over_10_raises() -> None:
    with pytest.raises(ValidationError):
        CreateRunRequest(goal="Do it", max_cost_usd=10.01)


def test_max_cost_at_ceiling() -> None:
    req = CreateRunRequest(goal="Do it", max_cost_usd=10.0)
    assert req.max_cost_usd == 10.0


def test_invalid_llm_backend_rejected() -> None:
    with pytest.raises(ValidationError):
        CreateRunRequest(goal="Do it", llm_backend="local")  # type: ignore[arg-type]
