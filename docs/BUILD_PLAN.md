# Build Plan

## Rules

- Build backend first, but keep the frontend API contract stable from the start.
- Do not start a new phase until the current phase has tests or documented acceptance checks.
- If the implementation changes the API shape, update `docs/API_CONTRACT.md` before changing code.
- Keep `docs/DECISIONS.md` updated with trade-offs.
- Keep `docs/AI_ASSIST_LOG.md` updated while using Claude Code.

## Phase 0 — Shared contract and repo setup

### Goal

Create the project skeleton and align backend/frontend expectations before coding.

### Tasks

- [ ] Confirm `CLAUDE.md` exists.
- [ ] Confirm `.claude/settings.json` exists.
- [ ] Confirm project skills exist.
- [ ] Review `AGENTKIT_CLAUDE_CODE_BRIEF.md`.
- [ ] Review `CLAUDE_CODE_BACKEND_ARCHITECTURE.md`.
- [ ] Review `docs/API_CONTRACT.md`.
- [ ] Review `docs/LOCAL_LLM_DEVELOPER_MODE.md`.
- [ ] Create top-level `README.md` placeholder.
- [ ] Create backend folder.
- [ ] Create frontend folder.
- [ ] Create initial `docs/DECISIONS.md`.
- [ ] Create initial `docs/AI_ASSIST_LOG.md`.

### Acceptance criteria

- [ ] Claude Code can identify the build phases.
- [ ] API contract is explicit.
- [ ] No backend/frontend implementation yet unless required for scaffolding.

## Phase 1 — Backend API and persistence

### Goal

Create a running FastAPI backend with SQLite persistence and required endpoints.

### Tasks

- [ ] Create backend Python project config.
- [ ] Create FastAPI app.
- [ ] Create config module.
- [ ] Create SQLite session.
- [ ] Create `Run` model.
- [ ] Create `Step` model.
- [ ] Create repository layer.
- [ ] Implement `POST /runs`.
- [ ] Implement `GET /runs`.
- [ ] Implement `GET /runs/{run_id}`.
- [ ] Implement frontend-friendly serializers.
- [ ] Add API tests.
- [ ] Add repository tests.

### Acceptance criteria

- [ ] Backend starts locally.
- [ ] `POST /runs` persists a run.
- [ ] `GET /runs` returns summaries matching contract.
- [ ] `GET /runs/{run_id}` returns detail matching contract.
- [ ] `pytest` passes.
- [ ] `ruff check .` passes.
- [ ] Type check passes or decision is documented.

## Phase 2 — Deterministic state machine and mock LLM

### Goal

Create the core deterministic agent loop.

### Tasks

- [ ] Define run statuses and reasons.
- [ ] Implement state machine skeleton.
- [ ] Implement context manager.
- [ ] Implement mock LLM base/interface.
- [ ] Implement deterministic mock LLM.
- [ ] Implement response validator.
- [ ] Persist each step.
- [ ] Implement normal success scenario.
- [ ] Add integration test for normal success.

### Acceptance criteria

- [ ] A normal run reaches `succeeded`.
- [ ] Steps are persisted.
- [ ] Final answer is persisted and returned top-level.
- [ ] Mock LLM is deterministic.
- [ ] Integration test asserts persisted run and steps.

## Phase 3 — Tool registry, retrieval and runtime

### Goal

Add the controlled tool system.

### Tasks

- [ ] Define tool schemas.
- [ ] Define tool registry with around ten tools.
- [ ] Add safety metadata to each tool.
- [ ] Implement tool retriever.
- [ ] Implement tool runtime.
- [ ] Implement structured tool result contract.
- [ ] Implement retry policy.
- [ ] Add canned tool implementations.
- [ ] Add tests for retrieval.
- [ ] Add tests for tool runtime and retry policy.

### Acceptance criteria

- [ ] LLM only receives top-K relevant tools.
- [ ] Tools execute only through runtime.
- [ ] Structured tool errors are returned.
- [ ] Recoverable errors retry within bounds.
- [ ] Non-recoverable errors do not retry blindly.

## Phase 4 — Guardrails

### Goal

Enforce hard runtime safety limits outside the model.

### Tasks

- [ ] Implement step cap.
- [ ] Implement cost cap.
- [ ] Implement stuck detector.
- [ ] Implement wall-clock timeout.
- [ ] Add stuck mock LLM scenario.
- [ ] Add cost-cap mock LLM scenario.
- [ ] Add tests for each guard.
- [ ] Add integration tests for stuck and cost cap.

### Acceptance criteria

- [ ] `step_cap` terminates correctly.
- [ ] `cost_cap` terminates correctly.
- [ ] `stuck` terminates after repeated `(tool_name, args_hash)`.
- [ ] `timeout` is testable without waiting 60 seconds.
- [ ] Terminal reasons are readable through API.

## Phase 5 — Triage, planning and HITL

### Goal

Add production-shaped routing and pause/resume behaviour without overbuilding.

### Tasks

- [ ] Implement triage router.
- [ ] Implement model policy.
- [ ] Implement execution planner.
- [ ] Persist triage and plan.
- [ ] Implement risk policy.
- [ ] Implement HITL pending clarification state.
- [ ] Implement `waiting_for_user`.
- [ ] Add optional `POST /runs/{run_id}/resume`.
- [ ] Add tests for triage.
- [ ] Add tests for HITL.
- [ ] Add integration test for pause/resume if implemented.

### Acceptance criteria

- [ ] High-risk tools require confirmation.
- [ ] Ambiguous contact/document scenario can pause.
- [ ] `waiting_for_user` is visible through API.
- [ ] Pending clarification shape matches contract.
- [ ] Resume endpoint works or is documented as a known gap.


## Phase 5A — Optional local LLM developer adapter

### Goal

Add a developer-only local LLM provider without changing the deterministic mock-first submitted path.

Only start this phase after the mock LLM, state machine, tool runtime and guardrails are working.

### Tasks

- [ ] Confirm mock mode remains the default.
- [ ] Add `LLM_BACKEND` config with allowed values `mock` and `local`.
- [ ] Add `ALLOW_LOCAL_LLM` config guard.
- [ ] Add `backend/app/llm/factory.py`.
- [ ] Add `backend/app/llm/local_llm.py`.
- [ ] Ensure local provider returns the same internal response type as mock provider.
- [ ] Ensure local model output still passes through response validator.
- [ ] Convert malformed JSON to structured `INVALID_MODEL_RESPONSE`.
- [ ] Add tests that do not require a real local model.
- [ ] Update README notes for optional local mode.
- [ ] Update `docs/DECISIONS.md` if implemented.

### Acceptance criteria

- [ ] Automated tests still run entirely in mock mode by default.
- [ ] `LLM_BACKEND=mock` is default.
- [ ] Local mode is rejected unless `ALLOW_LOCAL_LLM=true`.
- [ ] Local mode cannot bypass validator, HITL, tool runtime, persistence or guardrails.
- [ ] No test requires Qwen, llama.cpp, GPU or a running local server.
- [ ] Documentation clearly describes local mode as optional experimental developer mode.

## Phase 6 — Frontend MVP

### Goal

Build the required single-page frontend against the API contract.

### Tasks

- [ ] Create Vite React TypeScript app.
- [ ] Create API client.
- [ ] If enabled, add advanced developer-only LLM mode toggle.
- [ ] Create TypeScript types from `docs/API_CONTRACT.md`.
- [ ] Create `RunComposer`.
- [ ] Create `RunList`.
- [ ] Create `RunTimeline`.
- [ ] Create `RunStep`.
- [ ] Create `RunStatusBadge`.
- [ ] Create `FinalAnswer`.
- [ ] Create `ClarificationPanel`.
- [ ] Create empty/loading/error states.
- [ ] Implement polling while run is active.
- [ ] Add basic build/lint check.

### Acceptance criteria

- [ ] User can start a run.
- [ ] Any local LLM toggle is hidden unless explicitly enabled.
- [ ] User can see progress.
- [ ] User can see final answer prominently.
- [ ] User can list/reopen past runs.
- [ ] Terminal reasons are human-readable.
- [ ] Raw step data is expandable.
- [ ] No infinite spinner.
- [ ] `npm run build` passes.

## Phase 7 — Hardening

### Goal

Improve reliability and reviewability.

### Tasks

- [ ] Run architecture review skill.
- [ ] Run test hardening skill.
- [ ] Fix missing tests.
- [ ] Check API contract alignment.
- [ ] Remove dead code.
- [ ] Simplify overbuilt abstractions.
- [ ] Ensure backend and frontend commands are documented.
- [ ] Ensure known gaps are honest.

### Acceptance criteria

- [ ] Backend tests pass.
- [ ] Backend lint/type checks pass.
- [ ] Frontend build passes.
- [ ] Assignment compliance review has no critical gaps.

## Phase 8 — README and submission

### Goal

Prepare for reviewer and walkthrough.

### Tasks

- [ ] Write README.
- [ ] Include run commands.
- [ ] Include test commands.
- [ ] Include API examples.
- [ ] Include architecture summary.
- [ ] Include design decisions.
- [ ] Include known gaps.
- [ ] Include AI-assist log.
- [ ] Include walkthrough script.
- [ ] Confirm fresh clone instructions are accurate.
- [ ] Make tidy commits.

### Acceptance criteria

- [ ] Reviewer can run project from README.
- [ ] README does not overclaim production-readiness.
- [ ] AI-assist use is transparent.
- [ ] Walkthrough is ready.
