# Decisions

Use this file to record meaningful implementation decisions.

## Decision template

```md
## YYYY-MM-DD — Decision title

### Decision

What was chosen.

### Context

Why the decision came up.

### Alternatives considered

What else was possible.

### Reason

Why this choice was made.

### Consequences

What this makes easier or harder.
```

## 2026-05-04 — Backend-first, frontend-aware build

### Decision

Plan the API contract before implementing backend internals, then build backend first and frontend second.

### Context

The assignment requires both a backend agent runtime and a small frontend. Building the backend in isolation risks creating responses that are technically correct but awkward for the UI.

### Alternatives considered

- Build backend completely, then retrofit frontend.
- Build frontend mock first, then backend.
- Build both simultaneously.

### Reason

The backend is the core of the assignment, but the frontend has clear requirements around progress display, final answers, terminal reasons and past runs. A shared contract reduces rework.

### Consequences

Requires discipline to update `docs/API_CONTRACT.md` when response shapes change.

## 2026-05-04 — Deterministic state machine owns the runtime

### Decision

Use a deterministic state machine/orchestrator to own run lifecycle.

### Context

Agent loops can repeat, hallucinate tool calls, exceed cost, or execute unsafe actions. The assignment asks for safety guards, structured tool errors and persistence.

### Alternatives considered

- Let mock LLM determine the full sequence.
- Implement a simple recursive function without explicit state.

### Reason

A state machine makes guardrails, persistence, HITL and terminal reasons explicit and testable.

### Consequences

Slightly more structure than a tiny script, but much clearer for review.

## 2026-05-04 — Deterministic mock LLM remains the submitted path

### Decision

Use the deterministic mock LLM for the core assignment, automated tests and reviewer walkthrough. Permit an optional local LLM developer adapter only behind explicit config.

### Context

The assignment asks for a mock LLM so runs are deterministic and replayable. Lachie may also want to test the runtime against local Qwen after the assignment path is working.

### Alternatives considered

- Replace the mock with local Qwen.
- Add optional local Qwen behind a flag.
- Add cloud LLM integrations.

### Reason

Replacing the mock would add variability, setup friction and scope creep. A local adapter can still be useful if it is clearly separated from the submitted path and cannot bypass the state machine.

### Consequences

The project demonstrates runtime design rather than model intelligence. Optional local mode can later test whether the same runtime safely handles non-deterministic model output.

## 2026-05-04 — SQLite for persistence

### Decision

Use SQLite for local persistence.

### Context

The assignment allows SQLite or Postgres. The reviewer should be able to run the project easily.

### Alternatives considered

- Postgres under Docker.
- In-memory persistence.

### Reason

SQLite is enough for run/step persistence and easier for a take-home review.

### Consequences

Not production database architecture, but acceptable and honest for MVP.

## 2026-05-04 — HITL as `waiting_for_user`

### Decision

Represent clarification/confirmation as a paused run state, not an error.

### Context

Ambiguity and high-risk actions should pause the run rather than forcing the model to guess.

### Alternatives considered

- Treat ambiguity as terminal error.
- Let LLM guess and continue.
- Require frontend confirmation for all actions.

### Reason

A paused state is closer to production agent behaviour and preserves resumability.

### Consequences

Requires persistence of pending clarification state and optional resume endpoint.

## 2026-05-04 — Backend serializers provide frontend-friendly fields

### Decision

Expose `human_status_message`, `outcome_label`, `friendly_message`, `final_answer` and `pending_clarification` from backend serializers.

### Context

The frontend should be a user-facing app, not a raw debug console.

### Alternatives considered

- Let frontend infer messages from raw status codes.
- Return only database fields.

### Reason

Centralising status translation keeps backend and frontend consistent and reduces UI logic.

### Consequences

Serializers become an important contract boundary.


## 2026-05-04 — Optional local LLM mode is developer-only

### Decision

If implemented, local Qwen/real-LLM support is a developer-only adapter behind `LLM_BACKEND=local` and `ALLOW_LOCAL_LLM=true`.

### Context

Local testing against Qwen may be useful for seeing whether the runtime is useful beyond the job interview. However, the assignment explicitly asks for deterministic mock LLM behaviour.

### Alternatives considered

- Ignore local LLM entirely.
- Replace the mock with local Qwen.
- Add local mode as a first-class user feature.

### Reason

A provider boundary shows production thinking while preserving assignment compliance. The important architectural point is that model choice is swappable but runtime control is not.

### Consequences

Adds a small amount of provider/factory complexity. Must be kept out of the normal tests and clearly documented as optional.
