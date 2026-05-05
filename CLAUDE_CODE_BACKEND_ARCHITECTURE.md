# AgentKit Full-Stack Architecture for Claude Code

## Purpose

This document defines the modular architecture Claude Code should use to build AgentKit.

The design is backend-first but frontend-aware. The API contract is planned upfront so the backend returns data the frontend can render without repeated rework.

## Architecture thesis

AgentKit is a deterministic state machine wrapped around an unreliable planner.

The mock LLM is only the planner. It may propose a tool call, a final answer or a clarification request. It does not execute tools, transition state, retry errors, spend budget, or decide termination.

The deterministic backend owns the runtime.

## System map

```text
Frontend SPA
  -> API client
  -> FastAPI routes
  -> Run service
  -> Triage router
  -> Execution planner
  -> State machine orchestrator
  -> Guardrail manager
  -> Tool retriever
  -> Context manager
  -> LLM provider gateway
     -> Mock LLM provider by default
     -> Optional local LLM provider for developer mode
  -> Response validator
  -> Risk / HITL gate
  -> Tool runtime
  -> Tool implementations
  -> Repository / SQLite
  -> API serializers
  -> Frontend display
```

## Recommended repository layout

```text
agentkit/
  CLAUDE.md
  AGENTKIT_CLAUDE_CODE_BRIEF.md
  CLAUDE_CODE_BACKEND_ARCHITECTURE.md
  README.md

  docs/
    API_CONTRACT.md
    BUILD_PLAN.md
    DECISIONS.md
    AI_ASSIST_LOG.md
    FRONTEND_IMPLEMENTATION.md
    CLAUDE_CODE_PROMPTS.md

  backend/
    pyproject.toml
    app/
      main.py
      config.py

      api/
        routes_runs.py
        schemas.py
        serializers.py

      runs/
        service.py
        states.py
        schemas.py

      triage/
        router.py
        schemas.py
        model_policy.py

      planning/
        planner.py
        schemas.py

      agent/
        state_machine.py
        guards.py
        context_manager.py
        response_validator.py
        hitl.py
        risk_policy.py

      llm/
        base.py
        mock_llm.py
        local_llm.py
        factory.py

      tools/
        registry.py
        retriever.py
        runtime.py
        retry_policy.py
        implementations.py
        schemas.py

      db/
        models.py
        session.py
        repository.py

      tests/
        test_runs_api.py
        test_tool_retriever.py
        test_guards.py
        test_retry_policy.py
        test_response_validator.py
        test_hitl.py
        test_integration_run.py

  frontend/
    package.json
    vite.config.ts
    src/
      main.tsx
      App.tsx

      api/
        client.ts
        types.ts

      components/
        RunComposer.tsx
        RunList.tsx
        RunTimeline.tsx
        RunStep.tsx
        RunStatusBadge.tsx
        FinalAnswer.tsx
        ClarificationPanel.tsx
        EmptyState.tsx
        ErrorState.tsx

      utils/
        statusMessages.ts
        dates.ts
```

## Component 1: API layer

### Goal

Expose a small reviewer-friendly HTTP interface while hiding runtime complexity.

### Owns

- request validation
- response schema selection
- route-level error handling
- calling `RunService`

### Does not own

- agent loop
- tool execution
- guardrails
- persistence internals

### Files

```text
backend/app/api/routes_runs.py
backend/app/api/schemas.py
backend/app/api/serializers.py
```

### Endpoints

```text
POST /runs
GET  /runs
GET  /runs/{run_id}
POST /runs/{run_id}/resume   optional but recommended
```

### Integration

- calls `runs.service.RunService`
- returns objects defined in `docs/API_CONTRACT.md`
- uses `api.serializers` to convert persisted state into frontend-friendly responses

### MVP acceptance

- required endpoints exist
- endpoint tests pass
- responses match `docs/API_CONTRACT.md`

## Component 2: Run service

### Goal

Own lifecycle entry points for creating, executing, reading and resuming runs.

### Owns

- create run
- start triage
- start execution
- read run details
- list recent runs
- resume after clarification if implemented

### Does not own

- individual guard logic
- tool execution internals
- frontend component state

### Files

```text
backend/app/runs/service.py
backend/app/runs/states.py
backend/app/runs/schemas.py
```

### Integration

- uses repository for persistence
- calls triage router and planner
- calls state machine
- returns data to API serializers

### MVP acceptance

- creating a run persists it
- reading a run returns its steps
- statuses and reasons are explicit

## Component 3: Triage router

### Goal

Bridge vague user requests and bounded execution.

The triage router classifies the goal before expensive reasoning or tool calling.

### Owns

- intent classification
- risk classification
- initial allowed tool categories
- ambiguity detection
- model route selection input
- default limits adjustment

### Does not own

- executing tools
- final planning of every step
- model calls

### Files

```text
backend/app/triage/router.py
backend/app/triage/schemas.py
backend/app/triage/model_policy.py
```

### Example output

```json
{
  "intent": "send_document",
  "risk_level": "high",
  "allowed_tool_categories": ["contacts", "docs", "email"],
  "missing_information": ["recipient identity", "document identity"],
  "needs_clarification": true,
  "model_route": "mock_agent"
}
```

### MVP approach

Use deterministic keyword rules. Do not call a real LLM.

### Integration

- planner converts triage into execution plan
- tool retriever uses allowed categories
- risk policy uses risk level
- context manager includes triage summary

### MVP acceptance

- simple goals classify deterministically
- high-risk email/calendar goals are flagged
- tests cover docs, email, data and ambiguous goals

## Component 4: Execution planner

### Goal

Convert triage into a bounded execution plan.

### Owns

- allowed tool categories
- max steps
- max cost
- confirmation requirements
- context policy
- whether HITL is allowed

### Does not own

- detailed LLM reasoning
- exact tool sequence
- executing the plan

### Files

```text
backend/app/planning/planner.py
backend/app/planning/schemas.py
```

### Example plan

```json
{
  "allowed_tool_categories": ["contacts", "docs", "email"],
  "requires_confirmation_before": ["send_email"],
  "max_steps": 12,
  "max_cost_usd": 0.2,
  "context_policy": "recent_steps_only"
}
```

### Integration

- state machine reads plan every step
- tool retriever filters by plan categories
- risk policy checks confirmation requirements
- context manager includes plan

### MVP acceptance

- plan is persisted with the run
- plan limits override or bound request values where needed
- tests cover high-risk plan confirmation rules

## Component 5: Deterministic state machine

### Goal

Execute the run safely and deterministically.

### Owns

- lifecycle transitions
- step loop
- invoking guards
- invoking context manager
- invoking mock LLM gateway
- validating responses
- invoking risk/HITL gate
- invoking tool runtime
- persisting each step
- terminal state

### Does not own

- tool implementation internals
- HTTP routing
- UI rendering

### Files

```text
backend/app/agent/state_machine.py
```

### State flow

```text
created
  -> triaging
  -> planned
  -> running
  -> waiting_for_user
  -> running
  -> succeeded / step_cap / cost_cap / stuck / timeout / error
```

### Step flow

```text
load run
check guards
retrieve tools
build context
call mock LLM
validate response
if final -> persist final and succeed
if clarification -> persist and wait
if tool call -> risk gate
if safe -> execute tool
persist step
continue
```

### Integration

- calls almost every backend component
- repository persists state after each meaningful transition
- API reads current state for frontend

### MVP acceptance

- normal run succeeds
- stuck run terminates
- cost-cap run terminates
- step-cap run terminates
- recoverable tool error retries
- waiting_for_user can be reached

## Component 6: Guardrail manager

### Goal

Stop unsafe or runaway runs outside the model.

### Owns

- step cap
- cost cap
- stuck detector
- wall-clock timeout

### Does not own

- deciding the next tool
- retrying tools
- user display messages

### Files

```text
backend/app/agent/guards.py
```

### Required checks

```text
check_step_cap
check_cost_cap
check_stuck
check_timeout
```

### Integration

- state machine calls guards before and after costly actions
- repository provides past steps
- serializers translate terminal reasons for frontend

### MVP acceptance

- each guard has unit tests
- timeout can be tested without waiting 60 seconds
- stuck detector hashes normalized args

## Component 7: Context manager

### Goal

Control what the mock LLM sees.

### Owns

- selecting recent steps
- including goal, triage and plan
- including candidate tools
- truncating large tool results if needed
- avoiding irrelevant context

### Does not own

- model behaviour
- tool retrieval scoring
- persistence

### Files

```text
backend/app/agent/context_manager.py
```

### MVP policy

Include:

- original goal
- triage result
- execution plan
- last five steps
- candidate tools
- pending clarification if any

Exclude:

- every historical run
- full large documents
- raw stack traces
- irrelevant tools

### Integration

- receives candidate tools from retriever
- receives past steps from repository/state machine
- sends context to mock LLM

### MVP acceptance

- context is deterministic
- tests verify old/irrelevant steps can be excluded

## Component 8: Mock LLM gateway

### Goal

Provide deterministic model-like responses to exercise the runtime.

### Owns

- deterministic response logic
- scenario selection by goal and step count
- mock cost reporting

### Does not own

- tool execution
- guardrails
- final status transitions

### Files

```text
backend/app/llm/base.py
backend/app/llm/mock_llm.py
```

### Required scenarios

- normal success
- stuck
- cost cap
- recoverable tool error
- HITL pause

### Integration

- called by state machine
- returns raw response to response validator
- cost is persisted to steps and run total

### MVP acceptance

- mock is deterministic
- tests prove same input produces same output
- no external model/API calls

## Component 9: Response validator

### Goal

Treat model output as untrusted.

### Owns

- validating response type
- validating tool exists
- validating args against schema
- validating cost
- validating clarification shape
- returning structured validation errors

### Does not own

- risk decisions
- retries
- tool execution

### Files

```text
backend/app/agent/response_validator.py
```

### Valid response types

```text
tool_call
final
clarification_request
```

### Integration

- state machine calls validator before tool runtime
- validator uses tool registry schemas
- errors become persisted steps or terminal `error`

### MVP acceptance

- unknown tool rejected
- invalid args rejected
- missing final content rejected
- malformed clarification rejected

## Component 10: Risk policy and HITL gate

### Goal

Pause rather than guess when ambiguity or high-risk action appears.

### Owns

- deciding if a valid tool call is safe to execute
- requiring confirmation for write/non-idempotent tools
- generating pending clarification payload
- marking state as `waiting_for_user`

### Does not own

- response validation
- UI rendering
- executing safe tools

### Files

```text
backend/app/agent/risk_policy.py
backend/app/agent/hitl.py
```

### Pause triggers

- ambiguous entity
- missing required information
- write action
- non-idempotent action
- confirmation required
- multiple tool matches that need user choice

### Integration

- called after response validation and before tool runtime
- writes pending clarification into run state
- frontend reads `pending_clarification`

### MVP acceptance

- `send_email` requires confirmation
- ambiguous `lookup_contact` can pause
- waiting state persists and is readable by frontend

## Component 11: Tool registry

### Goal

Define the allowed tool universe.

### Owns

- tool definitions
- descriptions
- categories
- schemas
- safety metadata

### Does not own

- retrieval ranking
- runtime execution policy
- model routing

### Files

```text
backend/app/tools/registry.py
backend/app/tools/schemas.py
```

### Required metadata

```text
name
description
category
args_schema
parallel_safe
idempotent
requires_confirmation
```

### Integration

- retriever ranks registry entries
- validator checks tool names and schemas
- runtime dispatches implementations
- context manager exposes selected definitions to mock LLM

### MVP acceptance

- around ten tools exist
- write tools are flagged
- schemas are typed

## Component 12: Tool retriever

### Goal

Select relevant tools before model call.

### Owns

- filtering by allowed categories
- lexical scoring
- top-K selection

### Does not own

- tool execution
- model response generation
- triage classification

### Files

```text
backend/app/tools/retriever.py
```

### MVP scoring

Score overlap between goal and:

- tool name
- description
- category
- examples

### Integration

- receives allowed categories from execution plan
- returns candidate tools to context manager
- tests prove relevant tools rank higher

### MVP acceptance

- not all tools are passed by default
- docs goals rank docs tools
- email goals rank contacts/docs/email tools

## Component 13: Tool runtime

### Goal

Execute tools safely behind a common contract.

### Owns

- dispatching tool calls
- validating args at runtime
- catching exceptions
- applying retry policy
- idempotency checks
- returning structured tool result

### Does not own

- deciding what tool to call
- frontend display
- LLM response validation

### Files

```text
backend/app/tools/runtime.py
backend/app/tools/retry_policy.py
backend/app/tools/implementations.py
```

### Tool result contract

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
    "code": "TEMPORARY_FAILURE",
    "message": "Temporary issue",
    "recoverable": true
  }
}
```

### Integration

- state machine calls runtime only after validation and risk gate
- retry policy decides bounded retries
- results are persisted in steps

### MVP acceptance

- recoverable error retries
- non-recoverable error does not retry blindly
- raw exceptions are wrapped
- non-idempotent tools are not retried without explicit safety

## Component 14: Persistence layer

### Goal

Make runs replayable, inspectable and resumable.

### Owns

- SQLAlchemy/SQLModel models
- SQLite session management
- repository methods
- database initialization for local dev/tests

### Does not own

- business logic
- UI display message construction

### Files

```text
backend/app/db/models.py
backend/app/db/session.py
backend/app/db/repository.py
```

### Minimum tables

```text
runs
steps
```

### Integration

- run service creates and reads runs
- state machine persists steps
- serializers read persisted state
- tests assert database state

### MVP acceptance

- all required fields persisted
- run with steps can be loaded
- integration test asserts DB contents

## Component 15: API serializers

### Goal

Convert internal state into frontend-friendly responses.

### Owns

- `human_status_message`
- `outcome_label`
- `final_answer`
- `pending_clarification`
- step display messages
- raw expandable details

### Does not own

- database mutation
- frontend rendering
- state machine transitions

### Files

```text
backend/app/api/serializers.py
```

### Integration

- API routes call serializers
- frontend relies on serialized shapes
- contract documented in `docs/API_CONTRACT.md`

### MVP acceptance

- terminal reasons have human messages
- final answer appears top-level
- steps have friendly messages
- raw details still available

## Component 16: Frontend API client

### Goal

Keep frontend network code typed and isolated.

### Owns

- request functions
- shared TypeScript types
- error handling wrappers

### Files

```text
frontend/src/api/client.ts
frontend/src/api/types.ts
```

### Integration

- types mirror `docs/API_CONTRACT.md`
- UI components consume typed data

### MVP acceptance

- client can create, list and read runs
- polling uses the same client
- errors are surfaced to UI

## Component 17: Frontend components

### Goal

Present the agent run clearly to a non-technical user.

### Owns

- goal input
- run list
- status badge
- timeline display
- final answer panel
- clarification panel
- empty/loading/error states

### Files

```text
frontend/src/components/RunComposer.tsx
frontend/src/components/RunList.tsx
frontend/src/components/RunTimeline.tsx
frontend/src/components/RunStep.tsx
frontend/src/components/RunStatusBadge.tsx
frontend/src/components/FinalAnswer.tsx
frontend/src/components/ClarificationPanel.tsx
frontend/src/components/EmptyState.tsx
frontend/src/components/ErrorState.tsx
```

### Integration

- uses API client
- uses backend `human_status_message`
- does not infer raw terminal codes unless fallback needed

### MVP acceptance

- one-page app works
- no infinite spinners
- terminal outcomes are visually distinct
- final answer is prominent
- raw technical details are expandable, not default

## Build order

1. Contract and docs.
2. Backend API and persistence.
3. State machine and mock LLM.
4. Tools and retrieval.
5. Guardrails.
6. Triage, planning and HITL.
7. Frontend MVP.
8. Hardening and README.

## Review checklist

- backend endpoints match contract
- frontend consumes contract without fake data
- mock LLM is deterministic
- guardrail tests pass
- integration test persists complete run
- no real external APIs are required
- README explains trade-offs
- known gaps are honest


## Optional Component: Local LLM developer adapter

### Goal

Allow Lachie to test the deterministic runtime against a real local model without changing the submitted mock-first assignment path.

This is optional developer infrastructure, not a replacement for the deterministic mock LLM.

### Owns

- selecting a local LLM provider when explicitly enabled
- calling an OpenAI-compatible local server
- parsing model output into the internal `LLMResponse` shape
- returning structured model errors for malformed output

### Does not own

- tool execution
- lifecycle state transitions
- guardrails
- risk decisions
- HITL decisions
- persistence
- test-suite default behaviour

### Files

```text
backend/app/llm/base.py
backend/app/llm/mock_llm.py
backend/app/llm/local_llm.py
backend/app/llm/factory.py
docs/LOCAL_LLM_DEVELOPER_MODE.md
```

### Configuration

```env
LLM_BACKEND=mock
ALLOW_LOCAL_LLM=false
LOCAL_LLM_BASE_URL=http://localhost:8080/v1
LOCAL_LLM_MODEL=qwen3.5-9b-q6_k
```

Rules:

- `mock` is the default.
- `local` only works when `ALLOW_LOCAL_LLM=true`.
- Tests default to `mock`.
- Local mode cannot require model files or GPU availability.
- Local mode cannot call tools directly.

### Integration

The provider is selected before the model call, but after triage/planning has established the bounded execution plan.

```text
state machine
  -> context manager
  -> LLM provider factory
  -> MockLLMProvider or LocalLLMProvider
  -> response validator
  -> risk / HITL gate
  -> tool runtime
```

This means local model unpredictability is contained by the same safety boundary as the mock model.

### MVP acceptance

- `MockLLMProvider` remains deterministic.
- `MockLLMProvider` remains the default.
- `LocalLLMProvider` is optional.
- Malformed local model output becomes a structured `INVALID_MODEL_RESPONSE` error.
- Local provider tests do not require a real model server.
- README clearly says local mode is experimental and not required for review.

### Why this exists

The assignment asks for deterministic mock LLM execution so reviewers can replay runs. The optional local adapter exists to test whether the runtime design is robust enough for real model behaviour after the assignment.

This strengthens the architectural story only if the boundary remains clear:

```text
Model choice is swappable.
Runtime control is not.
```
