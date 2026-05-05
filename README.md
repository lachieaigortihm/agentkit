# AgentKit

A minimal, deterministic agent-runtime service built as a take-home assignment for ExpandIQ. The system executes structured tool-calling runs against a mock LLM, persists every step, enforces four safety guards, and exposes a small React frontend so a non-technical reviewer can watch a run in real time.

> **Core principle:** The LLM is not the runtime. The LLM proposes tool calls or a final answer. The deterministic state machine decides what to execute, when to stop, and what to persist.

---

## Quick start

```bash
# Clone and enter the repo
git clone <repo-url> && cd ExpandIQv2

# ── Backend ─────────────────────────────────────────────────────────────────
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
# API available at http://localhost:8000
# Docs at http://localhost:8000/docs

# ── Frontend (new terminal) ──────────────────────────────────────────────────
cd frontend
npm install
npm run dev
# UI available at http://localhost:5173

# ── Tests (from backend/) ────────────────────────────────────────────────────
pytest                     # 237 tests, ~2 seconds
ruff check .               # linter
mypy app                   # type checker
```

> **Note:** Python 3.11 is used instead of the spec's recommended 3.12 because 3.12 was not available in the build environment. All 3.11+ features (`StrEnum`, `datetime.UTC`, `tomllib`) are used where appropriate. This is documented in `docs/DECISIONS.md`.

---

## Running the service

### Backend

```bash
cd backend
source .venv/bin/activate

# Development (auto-reload on save)
uvicorn app.main:app --reload --port 8000

# One-off check that the server is healthy
curl http://localhost:8000/health
# → {"status": "ok"}
```

The backend creates `backend/agentkit.db` (SQLite) on first run. Delete it to reset all data.

### Frontend

```bash
cd frontend
npm install   # first time only
npm run dev
```

The Vite dev server runs on `http://localhost:5173`. Requests to `/runs` are proxied to `http://localhost:8000` so there are no CORS issues.

---

## Running tests and quality checks

All commands run from `backend/`:

```bash
# Full test suite (unit + integration)
pytest

# Verbose output with test names
pytest -v

# Single module
pytest tests/unit/test_guards.py

# Linter (zero warnings expected)
ruff check .

# Type checker (zero errors expected)
mypy app
```

Frontend checks:

```bash
cd frontend

# TypeScript type check
npm run lint        # tsc --noEmit

# Production build (must succeed before submission)
npm run build
```

---

## Example goals to try

Paste any of these into the UI goal field. Each exercises a different code path.

| Goal | Expected outcome |
|---|---|
| `Summarise the Q3 report and email Alice` | Happy path — 5 tool calls then final answer |
| `Get weather retry forecast` | `fetch_weather` recovers after 2 transient failures |
| `Run bad sql query` | `query_sql` returns a semantic error; run still reaches final answer |
| `stuck loop forever` | Stuck detector fires after 3 identical `search_docs` calls |
| `Find the current stock price` | Default 2-step path: one `web_search` then final answer |

To trigger the **cost cap**, create a run via the API with `max_cost_usd=0.001`:

```bash
curl -s -X POST http://localhost:8000/runs \
  -H "Content-Type: application/json" \
  -d '{"goal": "Find the current stock price", "max_cost_usd": 0.001}' \
  | python3 -m json.tool
```

To trigger the **timeout**, use the same `web_search` scenario with a very short timeout — this is exercised in integration tests via `execute_run(..., timeout_secs=0.05)` and does not have a dedicated UI knob (60 s is the hardcoded production ceiling).

---

## API overview

```
POST  /runs                → create run, return { run_id }
GET   /runs?limit=N        → list recent runs, paginated (cursor-based)
GET   /runs/{run_id}       → run detail + all steps
GET   /health              → liveness check
```

Every response uses the same error shape on failure:

```json
{ "error": { "code": "RUN_NOT_FOUND", "message": "No run found with id ..." } }
```

Full contract: [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md).

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│ FastAPI routes (routes_runs.py)                                          │
│   POST /runs  →  create_run  →  BackgroundTasks → _execute_run_bg       │
│   GET  /runs  →  list_runs                                               │
│   GET  /runs/{id}  →  get_run + steps                                   │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │  execute_run(run_id, session)
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ State machine  (agent/state_machine.py)                                  │
│                                                                          │
│   while True:                                                            │
│     1. GuardManager.check_step_cap()                                    │
│     2. GuardManager.check_timeout()    ◄─── belt-and-suspenders         │
│     3. retrieve_tools_for_goal()  →  top-5 tool names (BM25-lite)       │
│     4. build_context()            →  LLMContext (goal + recent steps)   │
│     5. llm.call(context)          →  ToolCallResponse | FinalResponse   │
│     6. validate_response()        →  reject malformed model output      │
│     7. GuardManager.check_cost_cap()                                    │
│     8a. FinalResponse  →  persist final step, mark succeeded            │
│     8b. ToolCallResponse →                                               │
│           asyncio.wait_for(execute_tool(), timeout=remaining)           │
│           ◄─── hard timeout: hanging tools are actively cancelled        │
│           GuardManager.check_stuck()                                    │
│           persist tool step, continue loop                              │
└─────────────────────────────────────────────────────────────────────────┘
         │              │               │
         ▼              ▼               ▼
   MockLLMProvider  GuardManager   execute_tool()
   (mock_llm.py)   (guards.py)    (runtime.py)
                                       │
                               retry_policy.py
                               implementations.py
```

### Deterministic state machine

The backend is structured as an explicit `while True` orchestration loop rather than an LLM-driven loop. This matters because:

- **Safety guards must be enforceable.** A loop where the LLM controls termination cannot reliably enforce step caps, cost budgets, or stuck detection — those checks would be suggestions rather than hard rules.
- **Every step must be persisted.** The state machine writes to the database at each step boundary. If the process dies mid-run, the partial state is readable via `GET /runs/{run_id}`.
- **The LLM output is untrusted.** The `ResponseValidator` rejects empty tool names, negative costs, and whitespace-only final answers before any action is taken. The model cannot execute a tool directly; it can only propose one.
- **Testability.** The loop is a plain Python `async def` that accepts a database session directly. Integration tests call `execute_run(run_id, session)` without any background task indirection, making assertions on database state straightforward.

### Explicit boundaries

| Component | File | Responsibility |
|---|---|---|
| **State machine** | `agent/state_machine.py` | Lifecycle transitions, persistence, guard integration |
| **Guard manager** | `agent/guards.py` | Step cap, cost cap, stuck detector, wall-clock timeout |
| **Response validator** | `agent/response_validator.py` | Rejects malformed LLM proposals before action |
| **Context builder** | `agent/context_manager.py` | Controls what the LLM sees — truncates to last 5 steps |
| **Tool runtime** | `tools/runtime.py` | Dispatch, exception wrapping, retry loop |
| **Retry policy** | `tools/retry_policy.py` | `recoverable=True` → retry up to 2×; `recoverable=False` → fail immediately |
| **BM25 retriever** | `tools/retriever.py` | Top-K tool selection before each LLM call |
| **Mock LLM** | `llm/mock_llm.py` | Deterministic scenario dispatch by goal keywords + step count |

### BM25-lite tool retrieval

Before every LLM call, the state machine selects the top 5 most relevant tools from the registry of 10 using a dependency-free BM25 implementation:

- Goal text is tokenised (lowercase, alphanumeric).
- BM25 scores are computed against each tool's `description` + `tokens` fields (k1=1.5, b=0.75).
- Exact matches against the tool's name tokens receive a **3× boost** so `"send email"` in a goal reliably surfaces `send_email`.
- The top-5 names are passed to the LLM context as `candidate_tools`.

**Why BM25-lite instead of embeddings?**  
For 10 well-named tools in a take-home exercise, BM25 is measurably sufficient: all 17 retrieval ranking tests pass, domain-specific goals surface the right tool in the top-3, and there are zero external dependencies. Embedding-based retrieval (sentence-transformers, OpenAI embeddings) would add setup friction without improving the quality signal at this scale. The retriever is isolated behind a clean interface (`retrieve_top_k(goal, tools, k)`) so upgrading it in production is a one-file change.

### Tool error contract

Every tool returns a typed `ToolResult`. The runtime never receives a raw exception:

```python
ToolResult(ok=True,  data={...}, error=None)
ToolResult(ok=False, data=None,  error=ToolError(code="...", message="...", recoverable=True|False))
```

- `recoverable=True` → runtime retries, up to `MAX_RETRIES=2` additional attempts.
- `recoverable=False` → runtime persists the failure and continues the loop (the mock LLM sees the failed step in `past_steps` and can adjust its next proposal).
- Unexpected Python exceptions inside a tool are caught by the runtime and wrapped into a `TOOL_EXCEPTION` error result with `recoverable=False`.

### Guard implementation notes

**Stuck detector** — args are canonicalised with `json.dumps(args, sort_keys=True)` before comparison so that dict key ordering cannot mask a genuine loop. The detector fires after the **third persisted identical step**; the guardrail step is written at `step_number + 1`.

**Cost cap** — checked immediately after accumulating the LLM call cost, before tool dispatch. This means the cap can fire even if the LLM returned a `FinalResponse` that pushed the total over budget. In practice this prevents a run from incurring unexpected cost on a final synthesis step.

**Wall-clock timeout** — enforced in two places: (1) checked at the top of each loop iteration, and (2) `asyncio.wait_for(..., timeout=guard.remaining_seconds())` wraps every tool dispatch so a genuinely hanging tool is actively cancelled via `TimeoutError` rather than blocking the event loop indefinitely.

---

## Project structure

```
ExpandIQv2/
├── README.md
├── CLAUDE.md                     ← project rules for Claude Code
├── docs/
│   ├── API_CONTRACT.md
│   ├── BUILD_PLAN.md
│   └── DECISIONS.md
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py               ← FastAPI app, logging config, exception handlers
│   │   ├── settings.py
│   │   ├── agent/
│   │   │   ├── state_machine.py  ← orchestration loop
│   │   │   ├── guards.py         ← step cap, cost cap, stuck, timeout
│   │   │   ├── context_manager.py
│   │   │   └── response_validator.py
│   │   ├── api/
│   │   │   ├── routes_runs.py
│   │   │   ├── schemas.py
│   │   │   └── serializers.py    ← human_status_message, friendly_message, etc.
│   │   ├── db/
│   │   │   ├── models.py         ← Run, Step (SQLAlchemy 2.x Mapped)
│   │   │   ├── repository.py
│   │   │   └── session.py
│   │   ├── llm/
│   │   │   ├── base.py           ← LLMProvider ABC, LLMContext, ToolCallResponse, FinalResponse
│   │   │   ├── factory.py
│   │   │   └── mock_llm.py       ← 6 deterministic scenarios
│   │   ├── runs/
│   │   │   └── states.py         ← RunStatus, RunReason, TERMINAL_STATUSES
│   │   └── tools/
│   │       ├── schemas.py        ← ToolDef, ToolResult, ToolError
│   │       ├── registry.py       ← 10 ToolDef instances
│   │       ├── implementations.py ← 10 async tool functions
│   │       ├── retriever.py      ← BM25-lite
│   │       ├── retry_policy.py
│   │       └── runtime.py        ← execute_tool() with retry loop
│   └── tests/
│       ├── conftest.py           ← in-memory SQLite fixtures, reset_tool_state autouse
│       ├── unit/
│       │   ├── test_guards.py           (36 tests)
│       │   ├── test_retrieval.py        (18 tests)
│       │   ├── test_retry_policy.py     (10 tests)
│       │   ├── test_tools.py            (25 tests)
│       │   ├── test_context_manager.py  (13 tests)
│       │   ├── test_mock_llm.py         (16 tests)
│       │   └── test_response_validator.py (9 tests)
│       └── integration/
│           └── test_run_lifecycle.py    (110 tests)
└── frontend/
    ├── vite.config.ts            ← proxies /runs → localhost:8000
    ├── src/
    │   ├── api/
    │   │   ├── client.ts         ← createRun, getRun, listRuns; ApiError class
    │   │   └── types.ts          ← RunStatus, RunDetail, Step, etc.
    │   ├── hooks/
    │   │   ├── useRunPoller.ts   ← polls every 1.5 s while active, stops at terminal
    │   │   └── useRunList.ts     ← polls every 5 s for sidebar refresh
    │   └── components/
    │       ├── ErrorBoundary.tsx ← catches render errors, shows fallback
    │       ├── GoalForm.tsx      ← goal textarea + Advanced toggle
    │       ├── RunDetail.tsx     ← run view with final answer + steps
    │       ├── Sidebar.tsx       ← past runs list
    │       ├── StepList.tsx      ← step rows with expandable raw details
    │       └── StatusBadge.tsx   ← coloured status pill
```

---

## Assignment interpretation

**Section 04 vs Section 07 contradiction** — Section 04 says the frontend is required; Section 07 says it is out of scope. Section 04 is treated as current. A small Vite + React + TypeScript frontend is included.

**Mock LLM determinism** — The mock LLM dispatches solely on goal keyword overlap and step count. Same goal, same step index → identical response, always. No randomness, no network calls.

**Cost cap timing** — The cap is checked after accumulating LLM cost, before tool dispatch. If the LLM's final synthesis response pushes the total over budget, the run terminates with `cost_cap` rather than recording a final answer. This is the safest interpretation for a real cost boundary.

**Stuck detector behaviour** — After the third persisted identical `(tool_name, args_key)` pair, a guardrail step is appended at `step_number + 1`. The triggering tool step is persisted so the run is fully replayable. The guardrail step carries `tool_name="stuck"` so the UI can display a meaningful message.

**Phase 5 (Triage/HITL) was intentionally skipped** — The `waiting_for_user` status, `pending_clarification` field, and `POST /runs/{run_id}/resume` endpoint are defined in the API contract but not implemented in the backend runtime. The frontend renders `pending_clarification: null` from every response. This is a known gap documented below.

HITL and triage routing were central to the architecture design phase — both the ChatGPT planning conversation and the Gemini review pass spent significant time on cascading hallucination risk, the ask_user clarification pattern, and the WAITING_FOR_USER state transition (see `prompts/chatgpt-prompts.txt` sections 2–3 and `prompts/gemini-prompts.txt`). The deliberate decision was to prove the deterministic runtime, tool pipeline, and safety guards end-to-end first. The state machine already reserves `waiting_for_user` and `triaging` states; wiring them up is the logical next slice and would require no structural changes to the persistence layer or API contract.

---

## Known gaps and what's next

These are honest limitations of an MVP take-home build, not oversights.

### 1. Context window pollution

**Current behaviour:** The context manager passes the last 5 steps verbatim to the mock LLM. As step count grows, the `args_json` and `result_json` payloads grow proportionally.

**Production fix:** Rolling summaries — compress older steps into a compact narrative representation before including them in context. A real LLM with a large context window is more forgiving, but bounded context is still best practice.

### 2. Semantic hallucinations

**Current behaviour:** The response validator rejects structurally malformed responses (empty tool name, negative cost, blank final answer) but cannot detect semantically wrong ones — e.g. a tool call with a plausible name but args that will always fail.

**Production fix:** An output verification layer that cross-checks proposed tool args against the tool's schema before dispatch. Hallucinated field names would be caught before hitting the tool runtime.

### 3. Parallel tool execution

**Current behaviour:** All tool calls are dispatched serially, one per loop iteration. The `ToolDef.parallel_safe` flag is defined and surfaced in the registry but never acted on.

**Production fix:** When the LLM proposes multiple tool calls in one response (a pattern used by GPT-4 function calling and Claude's tool use), the runtime should `asyncio.gather` the parallel-safe subset and serialise the rest. The `parallel_safe` and `idempotent` metadata are already in place.

### 4. Triage and HITL router

**Current behaviour:** Every goal goes directly to the execution loop. Ambiguous goals (e.g. "email the report to Sarah" when there are two Sarahs) proceed until a tool fails or the mock LLM gives up.

**Production fix:** A triage router that runs before the main loop. It classifies the goal as `executable`, `needs_clarification`, or `out_of_scope`. Clarification requests pause the run at `status=waiting_for_user` with a structured `pending_clarification` payload, and `POST /runs/{run_id}/resume` resumes after the user responds. The API contract and status enum already support this; the state machine has a stub `waiting_for_user` status ready to wire in.

### 5. Background worker

**Current behaviour:** `POST /runs` dispatches `execute_run` via FastAPI's `BackgroundTasks`. This runs in the same process as the HTTP server. Under load, a long-running agent loop will share the event loop with request handling.

**Production fix:** A dedicated worker process (Celery + Redis, ARQ, or Dramatiq) that consumes a run queue. The API layer enqueues the run and returns immediately; the worker owns execution.

### 6. SQLite in production

**Current behaviour:** SQLite with `aiosqlite` is used for local persistence. It is sufficient for a take-home build and requires no external services.

**Production fix:** PostgreSQL with connection pooling (asyncpg or psycopg3). The SQLAlchemy 2.x async setup is already compatible — swapping is a one-line connection string change.

### 7. Frontend polling vs real-time push

**Current behaviour:** The UI polls `GET /runs/{run_id}` every 1.5 seconds while a run is active.

**Production fix:** Server-Sent Events or WebSockets for true push updates. The backend already writes steps as they complete, so an SSE stream over the run's step log would work without structural changes.

---

## AI-assist log

### Tools used

- **Claude Code** — Anthropic's official CLI agent (agentic coding tool)
- **Model:** Claude Sonnet 4.6 (`claude-sonnet-4-6`)
- **Interface:** Terminal / CLI, with the project's `CLAUDE.md` rules loaded as persistent context
- **Other tools:** None — no Copilot, Cursor, or external code generators

### How the session was run

The session was conducted as a strict, phased, test-driven build. Rather than issuing one large "build AgentKit per the spec" prompt, the user steered Claude Code through eight discrete phases, each with explicit constraints and a hard gate before proceeding:

| Phase | Deliverable | Gate |
|---|---|---|
| 0 | Planning doc only — no code | Contradictions identified, MVP slice defined |
| 1 | FastAPI skeleton, DB models, 3 API endpoints | `pytest`, `ruff`, `mypy` green |
| 2 | Deterministic state machine, mock LLM, response validator | Integration tests on happy path + step cap |
| 3 | 10 real tools, BM25 retriever, tool runtime, retry policy | All guard, retrieval, and tool unit tests green |
| 4 | Full guard manager (step cap, cost cap, stuck, timeout) | Integration tests for all four guards |
| 6 | Vite + React + TypeScript frontend | `npm run build`, `npm run lint` green |
| 7 | Hardening (error boundary, global 500 handler, logging) | All five quality gates still green |
| 8 | README and AI-assist log | This document |

Key decisions the user enforced that shaped the architecture:

1. **"The LLM must not own control flow."** Claude's first draft sketched a recursive LLM-driven loop. The user rejected this and required an explicit `while True` state machine where the LLM's output is treated as untrusted input validated before any action is taken.

2. **"No stubs that aren't real."** Each phase required deleting or replacing placeholder code before moving on. The Phase 2 stub tool executor (`_execute_stub_tool` returning canned dicts) was a deliberate temporary measure, explicitly replaced in Phase 3 with the real tool runtime.

3. **"Do not move to the next phase until all tests pass."** This prevented accumulated technical debt. Ruff and mypy errors were fixed in the same phase that introduced them.

4. **"send_email must be non-idempotent and require an idempotency key."** This forced real production thinking into an otherwise trivial mock — the tool's implementation enforces the contract, caches results by key, and returns a structured `IDEMPOTENCY_KEY_REQUIRED` error rather than silently succeeding.

5. **"The wall-clock timeout must be a hard ceiling using `asyncio.wait_for`."** An early draft checked elapsed time only at the top of the loop. The user required wrapping the tool dispatch in `asyncio.wait_for` so that a genuinely blocking tool call is actively cancelled, not just noticed after it returns.

### What was generated vs reviewed

- **Generated by Claude Code (with user direction):** All source files, all tests, the API contract draft, pyproject.toml, tsconfig, vite.config.
- **Reviewed, corrected, and accepted by the user:** Every phase's output before the gate check. The user caught and required fixes for: the private-attribute access on `guard._stuck_threshold` (now a property), missing `from typing import Any` in state_machine.py after an import refactor, unused imports flagged by ruff, and the BM25 `_noop` dead-code function.
- **Written by the user:** The phase-by-phase prompt sequence, architectural constraints in `CLAUDE.md`, and the decision to skip Phase 5 (Triage/HITL) in favour of completing the frontend and hardening passes.

### Ownership statement

The user reviewed all generated code, ran all quality gates, and directed every significant architectural decision. The final submitted version is the user's responsibility.

### Approximate contribution split

| Activity | Contributor |
|---|---|
| Prompt design and architectural direction | Human |
| Phase gate enforcement and constraint setting | Human |
| Identification of design issues (control flow, idempotency, timeout semantics) | Human |
| Source code generation (all files) | Claude Code |
| Test generation | Claude Code |
| Bug identification and correction | Mixed — ruff/mypy/pytest surfaced issues; Claude Code fixed them |
| Final review and acceptance | Human |

Rough ratio by lines of generated code: **~90% Claude Code, 100% human-directed and reviewed.**
