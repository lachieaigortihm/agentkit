# CLAUDE.md

## Project mission

Build AgentKit as a small, reviewer-runnable full-stack take-home project.

Read these documents before coding:

- `AGENTKIT_CLAUDE_CODE_BRIEF.md`
- `CLAUDE_CODE_BACKEND_ARCHITECTURE.md`
- `docs/API_CONTRACT.md`
- `docs/BUILD_PLAN.md`
- `docs/LOCAL_LLM_DEVELOPER_MODE.md`

The backend is the core of the assignment. The frontend is required, so the API contract must be planned up front, but backend implementation should come first.

## Core principle

AgentKit is a deterministic agent runtime. The LLM is not the runtime.

The LLM may propose:

- a tool call
- a final answer
- a clarification request

The deterministic state machine owns:

- lifecycle state transitions
- guardrails
- response validation
- tool execution
- retry policy
- human-in-the-loop pauses
- persistence
- terminal reasons
- frontend-facing state

## Non-negotiables

- Use a deterministic mock LLM for the core assignment and all required tests.
- Keep `LLM_BACKEND=mock` as the default submitted path.
- Do not integrate cloud LLM APIs for the core assignment.
- Optional local LLM developer mode is allowed only behind explicit config and must never replace the mock path.
- Do not let raw model output execute tools.
- Every tool call must go through the tool runtime.
- Every tool result must use the structured tool result contract.
- Every run and every step must be persisted.
- Every terminal run must have a clear reason.
- Backend serializers should provide frontend-friendly fields.
- Keep the MVP small, explicit and testable.


## Optional local LLM developer mode

This project may include an optional local LLM provider for Lachie-only experimentation with a local OpenAI-compatible server, such as a Qwen GGUF model served by llama.cpp or llama-cpp-python.

Rules:

- This mode is optional and must not be required for review.
- The submitted, tested path remains deterministic mock mode.
- The default config must be `LLM_BACKEND=mock`.
- Local mode must be enabled explicitly, for example `LLM_BACKEND=local` and `ALLOW_LOCAL_LLM=true`.
- Local model output must use the same internal `LLMResponse` type as the mock provider.
- Local model output must still pass through the response validator, risk policy, HITL gate, tool runtime, persistence and guardrails.
- Local mode must not call tools directly.
- Local mode must not require Qwen/llama dependencies for the automated test suite.
- Malformed JSON or invalid tool calls from the local model must become structured `INVALID_MODEL_RESPONSE` errors.
- Frontend local-mode controls, if implemented, must be hidden behind an advanced developer toggle such as `VITE_ENABLE_LOCAL_LLM_TOGGLE=true`.

Preferred model files may exist outside the repo, for example:

```text
~/qwen-server/models/Qwen3.5-9B-Q6_K.gguf
~/qwen-server/models/qwen3.5-9b-q6_k.gguf
~/qwen-server/models/mmproj-F16.gguf
~/qwen-server/models/qwen3.5-9b-mmproj.gguf
```

Do not commit model files.

## Required backend scope

Implement:

- `POST /runs`
- `GET /runs`
- `GET /runs/{run_id}`
- optional but recommended: `POST /runs/{run_id}/resume`

Runtime components:

- deterministic state machine / orchestrator
- mock LLM provider
- optional local LLM provider behind config
- LLM provider factory
- triage router
- execution planner
- tool registry
- tool retrieval
- context manager
- response validator
- risk / HITL gate
- tool runtime
- retry policy
- guardrail manager
- SQLite persistence
- unit and integration tests

Required guardrails:

- step cap
- cost cap
- stuck detector
- wall-clock timeout

Required terminal reasons:

- `succeeded`
- `step_cap`
- `cost_cap`
- `stuck`
- `timeout`
- `error`

Recommended states:

- `created`
- `triaging`
- `planned`
- `running`
- `waiting_for_user`
- `succeeded`
- `step_cap`
- `cost_cap`
- `stuck`
- `timeout`
- `error`
- `cancelled`

## Required frontend scope

Build a small Vite + React + TypeScript single-page app that can:

- accept a goal in plain language
- start a run
- list past runs
- reopen a past run
- show progress in friendly language
- show raw details only behind an expandable view
- show final answer prominently
- translate terminal reasons into human-readable messages
- handle loading, empty and error states
- poll while a run is active

Do not add auth, complex routing, deployment, a design system, or features outside the assignment unless the core is complete.

## Preferred stack

Backend:

- Python 3.12
- FastAPI
- Pydantic
- SQLAlchemy or SQLModel
- SQLite
- pytest
- ruff
- mypy or pyright

Frontend:

- Vite
- React
- TypeScript
- plain CSS, CSS Modules, Tailwind or a light component library

## Implementation process

Before coding:

1. Confirm current phase from `docs/BUILD_PLAN.md`.
2. List files to create or change.
3. State acceptance criteria.
4. State tests to add.

While coding:

1. Work in small vertical slices.
2. Keep backend and frontend aligned to `docs/API_CONTRACT.md`.
3. If the API contract must change, update `docs/API_CONTRACT.md` first.
4. Add or update tests in the same phase.
5. Do not move to the next phase until checks pass.

Backend quality gates:

```bash
pytest
ruff check .
mypy app
```

Frontend quality gates:

```bash
npm run build
npm run lint
```

If a quality gate is not configured, configure it or document why in `docs/DECISIONS.md`.

## Build priority

1. Shared API contract.
2. Backend API and persistence.
3. Deterministic state machine.
4. Mock LLM scenarios.
5. Tool registry, retrieval and runtime.
6. Guardrails and retries.
7. Triage, planning and HITL.
8. Optional local LLM developer adapter, if core mock path is solid.
9. Frontend MVP against the contract.
10. Test hardening.
11. README and AI-assist log.

## If the spec is ambiguous

Make a reasonable decision, document it in `docs/DECISIONS.md`, and keep moving.

Prefer deterministic behaviour over cleverness, explicit models over magic, readable tests over broad weak coverage, and honest known gaps over overclaiming.

## Do not do

- Do not build cloud external integrations.
- Do not make optional local LLM mode the default.
- Do not add Docker unless the core is complete.
- Do not add authentication.
- Do not create a custom dependency-injection framework.
- Do not swallow errors silently.
- Do not claim the project is production-ready.

## Claude Code skills

Project skills live in `.claude/skills/`. Because `.claude` is a hidden directory, also see `CLAUDE_SKILLS_INDEX.md` for a visible index and recommended invocation order.

Use the skills instead of one giant prompt:

- `/api-contract-guardian` before changing shared API shapes.
- `/backend-core-coder` or `/backend-phase-builder` for backend implementation.
- `/frontend-ui-coder` or `/frontend-mvp-builder` for frontend implementation.
- `/test-hardening` for guard/retry/persistence tests.
- `/code-reviewer` and `/architecture-review` before final submission.
- `/commit-checker` before each commit.
- `/readme-writer` before packaging the assignment.

