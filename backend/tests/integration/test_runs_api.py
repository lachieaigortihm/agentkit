"""Integration tests for the runs API endpoints.

Each test gets a fresh in-memory SQLite database (see conftest.py).
"""

import pytest
from httpx import AsyncClient


async def test_health(client: AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


# ── POST /runs ────────────────────────────────────────────────────────────────

async def test_create_run_returns_run_id(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": "Summarise the Q3 report"})
    assert resp.status_code == 200
    data = resp.json()
    assert "run_id" in data
    assert data["run_id"].startswith("run_")


async def test_create_run_persists_goal(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": "Find the annual budget"})
    run_id = resp.json()["run_id"]

    detail = await client.get(f"/runs/{run_id}")
    assert detail.json()["goal"] == "Find the annual budget"


async def test_create_run_empty_goal_returns_422(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": ""})
    assert resp.status_code == 422


async def test_create_run_missing_goal_returns_422(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={})
    assert resp.status_code == 422


async def test_create_run_whitespace_goal_returns_422(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": "   "})
    assert resp.status_code == 422


async def test_create_run_max_steps_zero_returns_422(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": "Do it", "max_steps": 0})
    assert resp.status_code == 422


async def test_create_run_max_steps_too_large_returns_422(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": "Do it", "max_steps": 101})
    assert resp.status_code == 422


async def test_create_run_invalid_llm_backend_returns_422(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": "Do it", "llm_backend": "openai"})
    assert resp.status_code == 422


async def test_create_run_initial_status_is_created(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": "Check the weather"})
    run_id = resp.json()["run_id"]

    detail = await client.get(f"/runs/{run_id}")
    data = detail.json()
    assert data["status"] == "created"
    assert data["reason"] is None


# ── GET /runs ─────────────────────────────────────────────────────────────────

async def test_list_runs_empty_db(client: AsyncClient) -> None:
    resp = await client.get("/runs")
    assert resp.status_code == 200
    data = resp.json()
    assert data["items"] == []
    assert data["next_cursor"] is None


async def test_list_runs_includes_required_fields(client: AsyncClient) -> None:
    await client.post("/runs", json={"goal": "Find the Q3 report"})

    resp = await client.get("/runs")
    assert resp.status_code == 200
    item = resp.json()["items"][0]

    required = {
        "id", "goal", "status", "reason", "outcome_label", "human_status_message",
        "llm_backend", "total_cost", "created_at", "started_at", "finished_at",
    }
    assert required <= set(item.keys())


async def test_list_runs_human_fields_populated(client: AsyncClient) -> None:
    await client.post("/runs", json={"goal": "A goal"})

    resp = await client.get("/runs")
    item = resp.json()["items"][0]
    assert item["outcome_label"]  # non-empty
    assert item["human_status_message"]  # non-empty


async def test_list_runs_pagination_limit(client: AsyncClient) -> None:
    for i in range(4):
        await client.post("/runs", json={"goal": f"Goal {i}"})

    resp = await client.get("/runs?limit=2")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 2
    assert data["next_cursor"] is not None


async def test_list_runs_pagination_second_page(client: AsyncClient) -> None:
    for i in range(3):
        await client.post("/runs", json={"goal": f"Goal {i}"})

    page1 = (await client.get("/runs?limit=2")).json()
    assert len(page1["items"]) == 2
    cursor = page1["next_cursor"]

    page2 = (await client.get(f"/runs?limit=2&cursor={cursor}")).json()
    assert len(page2["items"]) == 1
    assert page2["next_cursor"] is None


async def test_list_runs_no_duplicate_across_pages(client: AsyncClient) -> None:
    for i in range(5):
        await client.post("/runs", json={"goal": f"Goal {i}"})

    page1 = (await client.get("/runs?limit=3")).json()
    cursor = page1["next_cursor"]
    page2 = (await client.get(f"/runs?limit=3&cursor={cursor}")).json()

    ids_page1 = {item["id"] for item in page1["items"]}
    ids_page2 = {item["id"] for item in page2["items"]}
    assert ids_page1.isdisjoint(ids_page2)


async def test_list_runs_newest_first(client: AsyncClient) -> None:
    goals = []
    for i in range(3):
        resp = await client.post("/runs", json={"goal": f"Goal {i}"})
        goals.append(resp.json()["run_id"])

    items = (await client.get("/runs")).json()["items"]
    # Last created run_id should appear first.
    assert items[0]["id"] == goals[-1]
    assert items[-1]["id"] == goals[0]


# ── GET /runs/{run_id} ────────────────────────────────────────────────────────

async def test_get_run_returns_detail_fields(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/runs", json={"goal": "Summarise the Q3 report", "max_steps": 15}
    )
    run_id = create_resp.json()["run_id"]

    resp = await client.get(f"/runs/{run_id}")
    assert resp.status_code == 200
    data = resp.json()

    required = {
        "id", "goal", "status", "reason", "outcome_label", "human_status_message",
        "llm_backend", "total_cost", "created_at", "started_at", "finished_at",
        "final_answer", "pending_clarification", "steps",
    }
    assert required <= set(data.keys())

    assert data["id"] == run_id
    assert data["goal"] == "Summarise the Q3 report"
    assert data["status"] == "created"
    assert data["reason"] is None
    assert data["final_answer"] is None
    assert data["pending_clarification"] is None
    assert data["steps"] == []


async def test_get_run_404_error_shape(client: AsyncClient) -> None:
    resp = await client.get("/runs/run_doesnotexist")
    assert resp.status_code == 404
    data = resp.json()
    assert "error" in data
    assert data["error"]["code"] == "RUN_NOT_FOUND"
    assert "run_doesnotexist" in data["error"]["message"]


async def test_get_run_llm_backend_stored(client: AsyncClient) -> None:
    resp = await client.post("/runs", json={"goal": "A goal", "llm_backend": "mock"})
    run_id = resp.json()["run_id"]

    detail = (await client.get(f"/runs/{run_id}")).json()
    assert detail["llm_backend"] == "mock"


# ── Repository: step persistence ──────────────────────────────────────────────

async def test_steps_appear_in_run_detail(client: AsyncClient, db_session: object) -> None:
    """Persist a step directly via the repository and assert it appears in the API response."""
    import json

    from sqlalchemy.ext.asyncio import AsyncSession

    from app.db import repository

    session: AsyncSession = db_session  # type: ignore[assignment]

    create_resp = await client.post("/runs", json={"goal": "Retrieve a doc"})
    run_id = create_resp.json()["run_id"]

    await repository.create_step(
        session,
        run_id=run_id,
        step_number=1,
        step_type="tool_call",
        status="succeeded",
        tool_name="search_docs",
        args_json=json.dumps({"q": "annual report"}),
        result_json=json.dumps({"ok": True, "data": {"matches": []}, "error": None}),
        cost=0.002,
    )

    resp = await client.get(f"/runs/{run_id}")
    data = resp.json()
    assert len(data["steps"]) == 1
    step = data["steps"][0]
    assert step["tool_name"] == "search_docs"
    assert step["step_type"] == "tool_call"
    assert step["cost"] == pytest.approx(0.002)
    assert "annual report" in step["friendly_message"]
    assert step["raw_args"] == {"q": "annual report"}


async def test_final_answer_extracted_from_step(client: AsyncClient, db_session: object) -> None:
    """A final step's content should surface as final_answer in the run detail."""
    import json

    from sqlalchemy.ext.asyncio import AsyncSession

    from app.db import repository

    session: AsyncSession = db_session  # type: ignore[assignment]

    create_resp = await client.post("/runs", json={"goal": "What is the revenue?"})
    run_id = create_resp.json()["run_id"]

    await repository.create_step(
        session,
        run_id=run_id,
        step_number=1,
        step_type="final",
        status="succeeded",
        result_json=json.dumps({"content": "Revenue was $1.2M."}),
    )

    resp = await client.get(f"/runs/{run_id}")
    assert resp.json()["final_answer"] == "Revenue was $1.2M."
