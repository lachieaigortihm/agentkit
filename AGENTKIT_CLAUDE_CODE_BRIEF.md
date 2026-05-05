# AgentKit Take-Home Assignment — Claude Code Build Brief

This file converts the supplied HTML assignment into a clean, implementation-focused Markdown brief for Claude Code. Use it as the main project brief in the repository, or paste it into Claude Code as the initial context.

The goal is **not** to build the most ambitious agent platform possible. The goal is to build a small, deterministic, production-shaped slice of an agent runtime that is easy for reviewers to run, test, inspect, and discuss.

---

## 1. Assignment Summary

Build **AgentKit**, a minimal agent-runtime service that executes a single deterministic tool-calling run against a **mock LLM**.

The system must include:

- A backend API for creating, listing, and reading agent runs.
- A deterministic agent loop.
- A tool registry with around 10 mock tools.
- Tool retrieval before each LLM call.
- Safety guards.
- Structured tool-error handling.
- Per-step persistence to SQLite or Postgres.
- A small frontend that lets a non-technical user start and inspect runs.
- Tests covering the risky behaviour.
- A clear README explaining how to run, test, and review the project.
- An AI-assist log if Claude Code, Cursor, Copilot, Codex, Aider, or similar tools are used.

Recommended implementation stack for this submission:

- **Backend:** Python 3.12, FastAPI, SQLAlchemy async, SQLite, pytest, ruff, pyright or mypy.
- **Frontend:** Vite, React, TypeScript.
- **Persistence:** SQLite via `sqlite+aiosqlite`.
- **Testing:** pytest + httpx for backend integration tests; frontend tests optional unless time remains.

Do **not** use a real LLM API. The assignment explicitly asks for a deterministic mock LLM.

---

## 2. Important Interpretation Notes

The source brief contains one contradiction:

- Section 04 says the **frontend is required**.
- Section 07 says a frontend interface is not in scope.

For this build, treat **Section 04 as the current requirement** and implement the small frontend. The “frontend not in scope” bullet should be treated as stale text from an earlier version of the brief.

Also, do not try to make the service truly production-ready. The README should explicitly say what would still be required before production use.

---

## 3. What ExpandIQ Is Evaluating

The reviewers care about judgement more than volume.

### Correctness

The core flow should work end to end. Safety guards must actually fire. Tool errors must be distinguishable from successful tool results.

### Design Judgement

The code should show clear boundaries between:

- API layer.
- Agent runtime.
- Mock LLM.
- Tool registry.
- Tool retrieval.
- Persistence.
- Frontend state rendering.

The README should explain why SQLite is acceptable for the exercise, why the retrieval approach was chosen, and what was deliberately skipped.

### Code Quality

The code should be readable, typed, and simple. Avoid abstractions that are only useful for imaginary future requirements.

Expected clean checks:

```bash
ruff check .
pyright
pytest
npm run build
```

If using mypy instead of pyright, document that in the README.

### Testing

Tests should target the risky behaviour:

- Tool retrieval ranking.
- Stuck detection.
- Step cap.
- Cost cap.
- Retry classification.
- One full end-to-end run persisted to the database.

Do not aim for exhaustive coverage. Aim for high-signal tests.

### Pragmatism

Stop once the core works. Do not build auth, a custom dependency-injection framework, Kubernetes, complex observability, or real external integrations.

### Communication

The README should be honest. Include:

- What works.
- What was deliberately skipped.
- Known gaps.
- AI-assist log.
- How to run the walkthrough.

### UI / UX Craft

The frontend should feel considered, even if small. It should clearly show:

- Goal input.
- Current run state.
- Friendly step progress.
- Final answer.
- Human-readable terminal reasons.
- Past runs.
- Loading, empty, and error states.

---

## 4. Required Backend API

Implement these endpoints:

```text
POST  /runs                 -> create a run, return { run_id }
GET   /runs                 -> list recent runs, paginated, newest first
GET   /runs/{run_id}        -> return run state and steps
POST  /runs/{run_id}/resume -> optional stretch only
```

### POST /runs Request Body

```json
{
  "goal": "Free-text goal the agent should pursue",
  "max_steps": 20,
  "max_cost_usd": 0.50
}
```

Recommended defaults:

- `max_steps`: 20.
- `max_cost_usd`: 0.50.

Recommended validation:

- `goal` required, non-empty, trimmed.
- `max_steps` between 1 and 100.
- `max_cost_usd` greater than 0 and less than or equal to a sensible cap such as 10.

### GET /runs Response Shape

Return newest first with pagination.

Suggested response:

```json
{
  "items": [
    {
      "id": "run_...",
      "goal": "Summarise the Q3 report",
      "status": "succeeded",
      "reason": "succeeded",
      "total_cost": 0.006,
      "started_at": "2026-05-04T10:00:00Z",
      "finished_at": "2026-05-04T10:00:04Z"
    }
  ],
  "next_cursor": null
}
```

### GET /runs/{run_id} Response Shape

Suggested response:

```json
{
  "id": "run_...",
  "goal": "Summarise the Q3 report",
  "status": "succeeded",
  "reason": "succeeded",
  "total_cost": 0.006,
  "started_at": "2026-05-04T10:00:00Z",
  "finished_at": "2026-05-04T10:00:04Z",
  "steps": [
    {
      "step_number": 1,
      "tool_name": "search_docs",
      "args": { "q": "Q3 report" },
      "result": { "ok": true, "data": { "ids": ["doc_q3"] }, "error": null },
      "cost": 0.002,
      "created_at": "2026-05-04T10:00:01Z"
    }
  ],
  "final_answer": "The Q3 report says ..."
}
```

Recommended design choice:

- Store the final answer as a special step with `tool_name = "final_answer"` and `result_json = {"content": "..."}`.
- This avoids needing a third table while still keeping the full run replayable.

---

## 5. Required Agent Loop

The runtime should execute the following loop:

1. Load the full tool registry.
2. Run a tool-retrieval step to select the top K relevant tools for the goal.
3. Call the deterministic mock LLM with:

```python
{
    "goal": goal,
    "past_steps": past_steps,
    "candidate_tools": candidate_tools,
}
```

4. The mock LLM returns either a tool call or a final answer.
5. If it returns a tool call:
   - Apply safety checks.
   - Dispatch the tool through the tool runtime.
   - Enforce structured tool-error handling.
   - Retry recoverable errors with a bounded retry policy.
   - Persist the step.
   - Continue the loop.
6. If it returns a final answer:
   - Persist the final step.
   - Mark the run as `succeeded` with reason `succeeded`.
7. If a guard fires:
   - Mark the run as terminated.
   - Store a clear reason.
   - Ensure the run can still be read through `GET /runs/{run_id}`.

Recommended implementation approach:

- `POST /runs` should create a run row and return quickly.
- Use a FastAPI `BackgroundTasks` task or an internal async task to execute the run.
- Persist steps as they complete so the frontend can poll and show progress.
- In tests, expose a direct runtime function so integration tests can run deterministically without relying on background scheduling.

---

## 6. Safety Guards

The runtime must enforce these guards.

### 6.1 Step Cap

Uses `max_steps` from the request, defaulting to 20.

If the run reaches the cap before producing a final answer, terminate with:

```text
reason = "step_cap"
```

### 6.2 Cost Cap

Each mock LLM response reports a mock token cost.

The runtime must sum step costs and terminate once total cost crosses `max_cost_usd`.

Terminate with:

```text
reason = "cost_cap"
```

Recommended interpretation:

- Add the current LLM response cost to the run total.
- If it crosses the cap, persist a guard/termination step and finish with `cost_cap` rather than dispatching another tool.
- Document this interpretation in README.

### 6.3 Stuck Detector

Watch for the same tool call repeating three times:

```text
(tool_name, args_hash)
```

Implementation detail:

- Canonicalise args with sorted JSON keys.
- Hash the canonical JSON string.
- Count repeated identical calls.

Terminate with:

```text
reason = "stuck"
```

Recommended interpretation:

- When the third identical call is proposed, persist a termination step and stop without executing the tool again.
- Document this in README.

### 6.4 Wall-Clock Guard

Enforce a 60-second hard ceiling on a single run.

Terminate with:

```text
reason = "timeout"
```

For tests, make the timeout configurable so a short timeout can be tested quickly.

### 6.5 Valid Terminal Reasons

A terminated or completed run must record one of:

```text
step_cap
cost_cap
stuck
timeout
error
succeeded
```

Recommended status values:

```text
queued
running
succeeded
terminated
errored
```

Use `reason` for the precise terminal reason.

---

## 7. Tool Error Contract

Tools must return structured results rather than raising raw exceptions into the agent loop.

Required shape:

```json
{
  "ok": true,
  "data": {},
  "error": null
}
```

or:

```json
{
  "ok": false,
  "data": null,
  "error": {
    "code": "TRANSIENT_NETWORK",
    "message": "Temporary failure",
    "recoverable": true
  }
}
```

The runtime should distinguish:

- Recoverable errors: retry transparently, with a bounded retry count.
- Semantic errors: persist the failed tool result and let the mock LLM see it in `past_steps`.
- Unexpected exceptions: convert into structured tool errors and eventually terminate with `reason = "error"` if unrecoverable.

Recommended retry policy:

- Maximum 2 retries for recoverable errors.
- No unbounded retry loops.
- Persist only the final tool outcome for the step unless you want to include retry metadata inside `result_json`.

Suggested retry metadata:

```json
{
  "ok": true,
  "data": { "...": "..." },
  "error": null,
  "meta": {
    "attempts": 2,
    "retried": true
  }
}
```

---

## 8. Persistence Requirements

Use SQLite unless there is a strong reason not to.

Required tables:

### runs

Fields:

```text
id
goal
status
reason
total_cost
started_at
finished_at
```

Recommended additional field:

```text
created_at
```

### steps

Fields:

```text
run_id
step_number
tool_name
args_json
result_json
cost
created_at
```

Recommended additional fields:

```text
id
```

Important behaviour:

- Persist every completed step.
- Persist the final answer as a special step.
- Persist guard termination information clearly enough that `GET /runs/{run_id}` can explain what happened.
- After a run finishes, it must be readable through `GET /runs/{run_id}`.

---

## 9. Mock LLM Requirements

The mock LLM must be deterministic.

It can use keyword-based dispatch based on:

- The `goal` string.
- The number and contents of `past_steps`.
- The available `candidate_tools`.

Example shape:

```python
def mock_llm(goal: str, past_steps: list, candidate_tools: list) -> dict:
    # Return either:
    # {"type": "tool_call", "tool": "search_docs", "args": {"q": "..."}, "cost": 0.002}
    # or:
    # {"type": "final", "content": "...", "cost": 0.001}
    ...
```

The mock must be rich enough to exercise the loop.

Implement deterministic scenarios for at least these goals:

### 9.1 Happy Path: Document Summary

Example goal:

```text
Summarise the Q3 report and email Alice
```

Expected path:

1. `search_docs`
2. `fetch_doc`
3. `summarise_text`
4. `lookup_contact`
5. `send_email`
6. final answer

### 9.2 Stuck Path

Example goal:

```text
Repeat search until stuck
```

Expected path:

- Mock LLM repeatedly proposes the same `search_docs` call with the same args.
- Stuck detector fires on the third identical proposal.
- Run ends with `reason = "stuck"`.

### 9.3 Cost Cap Path

Example goal:

```text
Expensive research task
```

Expected path:

- Mock LLM emits responses with costs high enough to cross a small cap.
- Run ends with `reason = "cost_cap"`.

### 9.4 Recoverable Tool Error Path

Example goal:

```text
Check weather with retry
```

Expected path:

- `fetch_weather` returns a recoverable error on first attempt for a known city/input.
- Runtime retries.
- Second attempt succeeds.
- Run succeeds.

### 9.5 Semantic Tool Error Path

Example goal:

```text
Query bad SQL
```

Expected path:

- `query_sql` returns a semantic non-recoverable error for non-SELECT SQL or invalid table.
- Runtime persists the structured error.
- Mock LLM either corrects itself or returns a final answer explaining the failure.

---

## 10. Tool Registry

Define around 10 tools.

Each tool should have metadata:

```python
{
    "name": "search_docs",
    "description": "Search internal docs by keyword.",
    "args_schema": {...},
    "parallel_safe": True,
    "idempotent": True,
}
```

Required or suggested tools:

| Tool | Description | Idempotent | Parallel Safe |
|---|---|---:|---:|
| `search_docs` | Search internal docs by keyword. | Yes | Yes |
| `fetch_doc` | Fetch a full doc by id. | Yes | Yes |
| `send_email` | Send an email. Requires idempotency key. | No | No |
| `create_calendar_event` | Schedule an event. | No | No |
| `query_sql` | Run a SELECT against a mock database. | Yes | Yes |
| `summarise_text` | Summarise a passage of text. | Yes | Yes |
| `translate` | Translate text between languages. | Yes | Yes |
| `fetch_weather` | Get weather for a city. | Yes | Yes |
| `lookup_contact` | Find a contact by name. | Yes | Yes |
| `web_search` | Search the web using canned mock data. | Yes | Yes |

Tool bodies can use canned data keyed on input.

Important implementation detail for `send_email`:

- Since it is non-idempotent, require an `idempotency_key` arg.
- If missing, return a semantic error:

```json
{
  "ok": false,
  "data": null,
  "error": {
    "code": "MISSING_IDEMPOTENCY_KEY",
    "message": "send_email requires idempotency_key",
    "recoverable": false
  }
}
```

---

## 11. Tool Retrieval

Before each mock LLM call, select the top K relevant tools from the full registry.

Minimum acceptable implementation:

- Tokenise the goal and tool descriptions.
- Score tools by keyword overlap.
- Include a small boost for exact tool-name words.
- Return top 5.

Better but still simple:

- Implement a tiny BM25-style score.
- Keep it dependency-light.

Do not pass every tool to the LLM every time. The assignment wants you to show that you understand why dumping too many tools into the model context is a bad default.

README should explain:

- The retrieval method used.
- Why it is enough for this exercise.
- What would be upgraded in production.

---

## 12. Required Tests

### Unit Tests

Implement tests for:

1. Tool retrieval ranking.
2. Stuck detection.
3. Step cap.
4. Cost cap.
5. Retry-classification logic.
6. Structured error conversion for unexpected tool exceptions.

### Integration Test

At least one integration test must drive a full run end to end against the mock LLM and assert database state.

Recommended integration test:

```text
create run -> execute runtime -> read run -> assert status succeeded -> assert steps persisted -> assert final answer exists
```

Also useful:

```text
create stuck scenario -> assert reason stuck -> assert repeated call detection persisted
```

Testing philosophy:

- Test behaviour, not implementation details.
- Prefer a small number of high-signal tests.
- Use temp SQLite databases for tests.

---

## 13. Required Frontend

Build a small single-page app that drives the AgentKit service.

Recommended stack:

- Vite.
- React.
- TypeScript.
- Plain CSS, CSS Modules, Tailwind, or a simple component library.

Keep the frontend in the same repo under:

```text
frontend/
```

### UI Scope

One main screen plus a simple list of past runs.

Think of the UI as something a non-technical user could understand, not a raw debug console.

### Required UI Behaviour

1. Ask for a goal in plain language.
   - One text input is enough.
   - Hide `max_steps` and `max_cost_usd` behind an Advanced toggle or just use sensible defaults.

2. Show progress in plain language.
   - Example: `Searching documents for “Q3 report”`.
   - Do not show raw JSON by default.
   - Raw args/results can be behind a details disclosure.

3. Show the final answer prominently.
   - When the run succeeds, the final answer should be the most visible element.

4. Translate terminal reasons into human messages.
   - `cost_cap`: `Reached the $0.50 budget for this run.`
   - `stuck`: `The agent kept repeating the same action, so the run was stopped.`
   - `step_cap`: `The run reached the maximum number of steps.`
   - `timeout`: `The run exceeded the time limit.`
   - `error`: `The run stopped because of an error.`

5. List past runs.
   - Show goal.
   - Show outcome glyph or badge.
   - Show relative timestamp.
   - Clicking a row opens that run.

6. Live updates.
   - Poll `GET /runs/{id}` every 1-2 seconds while running.
   - Stop polling on terminal state.

### Required UI States

Handle:

- Empty state.
- Loading state.
- Running state.
- Succeeded state.
- Capped/terminated state.
- Error state.
- Failed API call state.

Do not leave infinite spinners.

### Accessibility Basics

- Use semantic HTML.
- Preserve focus rings.
- Make buttons keyboard accessible.
- Ensure contrast is reasonable.
- Use labels for inputs.

### Frontend Not Required

Do not build:

- Login.
- Routing/history pages.
- Mobile-perfect responsive design.
- Internationalisation.
- Cancel/retry/edit-and-rerun unless time remains.
- Custom design system.

---

## 14. Recommended Repository Structure

Use a simple monorepo:

```text
agentkit/
  README.md
  CLAUDE.md
  pyproject.toml
  uv.lock                         # if using uv
  .python-version                 # optional
  .gitignore

  backend/
    __init__.py
    main.py                       # FastAPI app
    config.py
    db.py                         # engine/session setup
    models.py                     # SQLAlchemy models
    schemas.py                    # Pydantic request/response models
    runtime.py                    # agent loop
    mock_llm.py
    retrieval.py
    guards.py
    tool_types.py
    tool_registry.py
    tools.py
    errors.py
    logging_config.py

  tests/
    unit/
      test_retrieval.py
      test_guards.py
      test_retry_policy.py
      test_tools.py
    integration/
      test_run_lifecycle.py

  frontend/
    package.json
    index.html
    src/
      main.tsx
      App.tsx
      api.ts
      types.ts
      utils.ts
      styles.css
      components/
        RunComposer.tsx
        RunTimeline.tsx
        RunList.tsx
        RunStatusBadge.tsx
        FinalAnswer.tsx

  prompts/
    ai_assist_log.md
```

`CLAUDE.md` should contain project-specific rules for Claude Code. See Section 18 below for suggested content.

---

## 15. Backend Implementation Plan for Claude Code

Use this as the build sequence.

### Phase 1 — Project Skeleton

Create:

- FastAPI app.
- pyproject.toml.
- ruff config.
- pyright or mypy config.
- SQLite connection.
- basic `/health` endpoint.

Do not implement the full runtime yet.

### Phase 2 — Data Models and API Schemas

Create:

- `Run` SQLAlchemy model.
- `Step` SQLAlchemy model.
- Pydantic schemas for request/response.
- DB init helper for local development.

### Phase 3 — Tool Runtime

Create:

- Tool metadata type.
- Tool result type.
- Tool registry.
- 10 mock tools.
- structured error handling.
- retry policy.

### Phase 4 — Retrieval

Implement top-K keyword or BM25-lite retrieval.

Write unit tests before integrating into runtime.

### Phase 5 — Guards

Implement:

- Step cap.
- Cost cap.
- Stuck detector.
- Timeout guard.

Make timeout configurable for tests.

### Phase 6 — Mock LLM

Implement deterministic scenarios:

- happy path.
- stuck path.
- cost cap path.
- recoverable error path.
- semantic error path.

### Phase 7 — Runtime Loop

Integrate:

- create run.
- mark running.
- retrieve tools.
- call mock LLM.
- dispatch tools.
- persist steps.
- update cost.
- terminate with correct reason.
- persist final answer.

### Phase 8 — API Wiring

Implement:

- `POST /runs`.
- `GET /runs`.
- `GET /runs/{run_id}`.

Ensure the frontend can poll while a run is in progress.

### Phase 9 — Backend Tests

Implement high-signal tests:

- retrieval.
- stuck detector.
- step cap.
- cost cap.
- retry policy.
- integration run lifecycle.

### Phase 10 — Frontend

Create a small Vite React app with:

- goal composer.
- run list.
- run timeline.
- final answer panel.
- status badges.
- human-readable terminal messages.
- polling.
- loading/empty/error states.

### Phase 11 — README and AI-Assist Log

Write the reviewer-facing README.

Include:

- setup commands.
- backend run command.
- frontend run command.
- test commands.
- design decisions.
- interpretation notes.
- known gaps.
- AI-assist log.

---

## 16. Suggested README Structure

The root README should include:

```markdown
# AgentKit

## What this is

## Quick start

## Running the backend

## Running the frontend

## Running tests and checks

## Example goals to try

## API overview

## Architecture

## Design decisions

## Assignment interpretation

## Known gaps

## What I would do next

## AI-assist log
```

### Example Goals to Include in README

```text
Summarise the Q3 report and email Alice
Repeat search until stuck
Expensive research task
Check weather with retry
Query bad SQL
```

### Known Gaps Examples

Be honest. Examples:

- The background worker is in-process and would need a real queue for production.
- SQLite is sufficient for the exercise but Postgres would be preferred for multi-worker production use.
- Tool retrieval is keyword-based and would be upgraded to embeddings or hybrid search for real tools.
- The mock LLM is deterministic by design and does not represent production LLM uncertainty.
- The frontend uses polling rather than SSE/WebSockets.

---

## 17. Suggested AI-Assist Log Format

Create:

```text
prompts/ai_assist_log.md
```

Use this structure:

```markdown
# AI-Assist Log

## Tools Used

- Claude Code
- Model: [model name]
- Other tools: [if any]

## Custom Instructions / Rules

Paste or summarise the contents of CLAUDE.md and any relevant settings.

## Prompt History Summary

### Prompt 1 — Project planning

What I asked:
> ...

What Claude produced:
- ...

What I accepted/rejected:
- ...

### Prompt 2 — Backend skeleton

What I asked:
> ...

What Claude produced:
- ...

What I changed manually:
- ...

## Ownership Statement

I reviewed the generated code and take responsibility for the final submitted version.

## Rough Contribution Split

- Agent generated: approximately X%.
- I wrote or rewrote: approximately Y%.
- I reviewed, tested, and corrected: describe briefly.
```

Important: The reviewers do not want one mega-prompt that says “build AgentKit per this spec”. They prefer iterative prompts where the candidate steers the design.

---

## 18. Suggested CLAUDE.md Content

Create a root-level `CLAUDE.md` with content like this:

```markdown
# Claude Code Instructions for AgentKit

You are helping build a take-home assignment called AgentKit.

The goal is to produce a small, deterministic, production-shaped agent runtime, not a large speculative framework.

## Non-negotiables

- Do not use a real LLM API.
- Use a deterministic mock LLM.
- Keep the backend simple and testable.
- Prefer explicit modules over clever abstractions.
- Persist every completed step.
- Enforce step cap, cost cap, stuck detection, and timeout guard.
- Tools must return structured results using the required error contract.
- Do not swallow errors silently.
- Do not add auth, Docker, Kubernetes, deployment pipelines, or complex observability.
- The frontend must be small, usable, and clear.

## Preferred stack

- Python 3.12
- FastAPI
- async SQLAlchemy
- SQLite
- pytest
- ruff
- pyright or mypy
- Vite + React + TypeScript for frontend

## Code style

- Use type hints everywhere practical.
- Keep functions small and named by behaviour.
- Prefer dataclasses or Pydantic models for structured runtime data.
- Keep test fixtures simple.
- Write tests for behaviour, not private implementation details.

## Build order

1. Backend skeleton.
2. DB models and schemas.
3. Tool registry and structured tool results.
4. Retrieval.
5. Guards.
6. Mock LLM scenarios.
7. Runtime loop.
8. API endpoints.
9. Tests.
10. Frontend.
11. README and AI-assist log.

Before making broad changes, explain the intended change briefly. After implementing, run or suggest the relevant checks.
```

---

## 19. Suggested Claude Code Prompt Sequence

Do not use one giant prompt. Use smaller prompts like these.

### Prompt 1 — Planning

```text
Read AGENTKIT_CLAUDE_CODE_BRIEF.md and propose a small implementation plan. Do not write code yet. Identify any ambiguous requirements and recommend the simplest defensible interpretation.
```

### Prompt 2 — Backend Skeleton

```text
Create the Python FastAPI backend skeleton for AgentKit using Python 3.12, SQLite, async SQLAlchemy, pytest, ruff, and pyright. Keep it minimal. Add a health endpoint and database init wiring, but do not implement the agent loop yet.
```

### Prompt 3 — Models and Schemas

```text
Implement the Run and Step models, Pydantic schemas, and repository helpers needed for POST /runs, GET /runs, and GET /runs/{run_id}. Add tests for basic DB persistence.
```

### Prompt 4 — Tools

```text
Implement the tool registry and the structured tool result contract. Add the ten mock tools from the brief. Ensure send_email requires an idempotency_key. Add unit tests for success, semantic error, recoverable error, and unexpected exception conversion.
```

### Prompt 5 — Retrieval

```text
Implement simple top-K keyword retrieval for tools. It should rank tools based on overlap between the goal and tool name/description. Add tests showing that document goals rank search_docs/fetch_doc highly and email goals rank lookup_contact/send_email highly.
```

### Prompt 6 — Guards

```text
Implement the safety guards: step cap, cost cap, stuck detector using canonical args hash, and configurable timeout. Add unit tests for each guard.
```

### Prompt 7 — Mock LLM

```text
Implement a deterministic mock LLM with scenarios for happy path, stuck path, cost cap path, recoverable weather retry, and semantic SQL error. Keep the logic obvious and easy to inspect.
```

### Prompt 8 — Runtime Loop

```text
Integrate the runtime loop. It should retrieve tools before each LLM call, call the mock LLM, dispatch tools with retry handling, persist each step, update total cost, enforce guards, and persist the final answer as a special final_answer step. Add integration tests that assert database state.
```

### Prompt 9 — API Wiring

```text
Wire the runtime into POST /runs, GET /runs, and GET /runs/{run_id}. POST /runs should return a run_id quickly and allow the frontend to poll progress. For tests, keep a direct runtime execution path available.
```

### Prompt 10 — Frontend

```text
Build a small Vite React TypeScript frontend in frontend/. It should let a user enter a plain-language goal, start a run, poll progress, show friendly step messages, show the final answer prominently, translate terminal reasons into human messages, and list past runs.
```

### Prompt 11 — README

```text
Write the root README for the reviewer. Include quick start commands, backend/frontend run commands, test/check commands, example goals, architecture, design decisions, assignment interpretation, known gaps, what I would do next, and the AI-assist log section.
```

### Prompt 12 — Final Review

```text
Review the repository against AGENTKIT_CLAUDE_CODE_BRIEF.md. Identify any missing requirements, risky code paths, weak tests, or README gaps. Do not add new features unless they directly fix a requirement.
```

---

## 20. Stretch Goals

Only attempt stretch after the core works and tests pass.

Optional stretch goals, in rough order of usefulness:

1. Parallel tool calls where the mock LLM occasionally returns several calls and the runtime executes parallel-safe tools concurrently while serialising unsafe tools.
2. Idempotency layer for `POST /runs` using an `Idempotency-Key` header.
3. Streaming endpoint via SSE or WebSocket.
4. Resume endpoint at `POST /runs/{run_id}/resume`.
5. Embedding-driven tool retrieval using a local sentence-transformers model or stub embedding function.

Recommended choice if time remains:

- Add `Idempotency-Key` support, because it is directly relevant to agent runtimes and non-idempotent tools.

Avoid stretches if they risk weakening the core submission.

---

## 21. Explicitly Not In Scope

Do not spend time on:

- Real OpenAI, Anthropic, or other LLM integration.
- Authentication.
- Multi-tenant user management.
- Docker/Kubernetes/deployment pipelines.
- Azure Functions project scaffolding.
- Exhaustive test coverage.
- Heavy observability tooling.
- Custom frontend design system.
- Mobile-perfect responsive design.
- Complex routing/history pages.

Clear structured logging is enough.

---

## 22. Submission Deliverables

The final submission should include:

1. Git repository or zip archive.
2. Root README.
3. All backend code.
4. All frontend code.
5. Tests.
6. AI-assist log and relevant agent configs if an AI coding agent was used.
7. A tidy commit history if possible.

The project should be runnable from documented commands. If something is not runnable from the README, reviewers will likely assume it does not work.

---

## 23. Reviewer Walkthrough Preparation

Prepare to show:

1. Start backend.
2. Start frontend.
3. Run backend tests live.
4. Create a successful run from the UI.
5. Create a stuck or cost-capped run from the UI.
6. Show database persistence through `GET /runs/{run_id}` or direct DB inspection.
7. Explain one or two design choices:
   - Why deterministic mock LLM.
   - Why SQLite.
   - Why keyword retrieval.
   - How stuck detection works.
   - How recoverable vs semantic tool errors are handled.
8. Explain known gaps honestly.

---

## 24. Final Self-Check

Before submitting, confirm:

- [ ] `POST /runs` creates a run and returns `run_id`.
- [ ] `GET /runs/{id}` returns run state and steps.
- [ ] `GET /runs` lists recent runs newest first.
- [ ] Tool retrieval narrows candidate tools before LLM calls.
- [ ] Step cap terminates correctly with `reason = "step_cap"`.
- [ ] Cost cap terminates correctly with `reason = "cost_cap"`.
- [ ] Stuck detection fires on the third repeated identical tool call.
- [ ] Timeout guard exists and is testable.
- [ ] Tools use the required structured error contract.
- [ ] Recoverable errors are retried with a bounded retry policy.
- [ ] Semantic errors are surfaced as structured tool results.
- [ ] At least one happy-path integration test checks database state.
- [ ] Unit tests cover guards, retrieval, and retry logic.
- [ ] Type checker passes.
- [ ] Linter passes.
- [ ] README includes run commands, design decisions, known gaps, and AI-assist section.
- [ ] AI-assist log exists if Claude Code or another coding agent was used.
- [ ] Frontend lets a user enter a goal and start a run.
- [ ] Frontend shows friendly step progress.
- [ ] Frontend shows final answer prominently.
- [ ] Frontend translates terminal reasons into human-readable messages.
- [ ] Frontend lists past runs.
- [ ] Loading, empty, and failed API states are handled.
- [ ] Keyboard navigation and focus styles are not broken.
- [ ] The repo runs cleanly on a fresh machine using README commands.

---

## 25. Core Principle

A strong submission is not the biggest possible implementation.

A strong submission is:

- Deterministic.
- Easy to run.
- Easy to test.
- Honest about trade-offs.
- Clear in the UI.
- Small enough that every line can be defended in the walkthrough.
