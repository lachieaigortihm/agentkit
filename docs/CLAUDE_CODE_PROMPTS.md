# Claude Code Prompt Sequence

Use these prompts in Claude Code CLI.

## Prompt 1 — Plan only

```text
Read CLAUDE.md, AGENTKIT_CLAUDE_CODE_BRIEF.md, CLAUDE_CODE_BACKEND_ARCHITECTURE.md, docs/API_CONTRACT.md and docs/BUILD_PLAN.md.

Do not write code yet.

Produce:
1. A concise implementation plan.
2. Proposed backend and frontend file structure.
3. Any contradictions or ambiguity in the spec.
4. The smallest MVP slice that satisfies the required backend scope.
5. The tests you will create for the first slice.

Important:
- The runtime must be a deterministic state machine.
- The mock LLM must remain deterministic.
- Optional local LLM mode is developer-only and must not replace the mock path.
- The LLM must not own control flow.
- The frontend must be built against docs/API_CONTRACT.md.
- Keep the first implementation slice small.
```

## Prompt 2 — Phase 1 backend only

```text
Proceed with Phase 1 from docs/BUILD_PLAN.md.

Implement backend API and persistence only.

Do not implement the full agent loop yet.
Do not build the frontend yet.

Acceptance criteria:
- FastAPI app runs.
- SQLite persistence works.
- POST /runs creates a persisted run.
- GET /runs returns summaries shaped for the frontend.
- GET /runs/{run_id} returns detail shaped for the frontend.
- Tests cover the API and repository.
- ruff and mypy pass, or pyright is configured and documented.
```

## Prompt 3 — Phase 2 state machine

```text
Proceed with Phase 2 from docs/BUILD_PLAN.md.

Implement the deterministic state machine, context manager, response validator and mock LLM normal success path.

Do not implement real LLM integration.
Do not build frontend yet.
Do not add Docker.

Acceptance criteria:
- Normal mock run reaches succeeded.
- Steps are persisted.
- Final answer is returned top-level through GET /runs/{run_id}.
- Integration test asserts persisted run and steps.
```

## Prompt 4 — Phase 3 tools

```text
Proceed with Phase 3 from docs/BUILD_PLAN.md.

Implement tool registry, tool retriever, tool runtime, retry policy and canned tool implementations.

Acceptance criteria:
- LLM context receives top-K candidate tools, not the full registry.
- Tool calls execute only through runtime.
- Tool errors follow the structured result contract.
- Recoverable errors retry within bounds.
- Tests cover retrieval and retry policy.
```

## Prompt 5 — Phase 4 guardrails

```text
Proceed with Phase 4 from docs/BUILD_PLAN.md.

Implement step cap, cost cap, stuck detector and timeout guard.

Acceptance criteria:
- Each guard has unit tests.
- Stuck detector watches repeated normalized (tool_name, args_hash).
- Cost and step caps terminate with clear reasons.
- API returns human_status_message for each terminal reason.
```

## Prompt 6 — Phase 5 triage/HITL

```text
Proceed with Phase 5 from docs/BUILD_PLAN.md.

Implement deterministic triage, execution plan, risk policy and HITL waiting_for_user state.

Implement POST /runs/{run_id}/resume only if it can be kept small and tested. Otherwise document it as a known gap.

Acceptance criteria:
- High-risk write tools require confirmation.
- Ambiguous contact/document cases can pause as waiting_for_user.
- pending_clarification matches docs/API_CONTRACT.md.
- Tests cover HITL and risk policy.
```


## Prompt 6A — Optional local LLM developer mode

```text
Proceed with optional Phase 5A from docs/BUILD_PLAN.md.

Add an optional local LLM provider without changing the default assignment path.

Requirements:
- MockLLMProvider remains the default.
- All automated tests continue using MockLLMProvider unless explicitly testing provider selection.
- Add LLM_BACKEND config with allowed values: mock, local.
- Add ALLOW_LOCAL_LLM guard. Reject local mode unless explicitly enabled.
- Add LocalLLMProvider that calls an OpenAI-compatible local server.
- LocalLLMProvider must return the same internal LLMResponse type as MockLLMProvider.
- LocalLLMProvider must not call tools directly.
- All local model output must still pass through response_validator.py.
- If local model output is malformed JSON, return a structured INVALID_MODEL_RESPONSE error.
- Add tests that mock the HTTP client and do not require Qwen, llama.cpp, GPU or a running local server.
- Update README and docs/LOCAL_LLM_DEVELOPER_MODE.md if implementation choices differ.

Do not add cloud LLM providers.
Do not require local model dependencies for the test suite.
Do not make local mode visible in the standard frontend unless VITE_ENABLE_LOCAL_LLM_TOGGLE=true.
```

## Prompt 7 — Phase 6 frontend

```text
Proceed with Phase 6 from docs/BUILD_PLAN.md.

Build the minimal Vite React TypeScript frontend against docs/API_CONTRACT.md.

Do not add auth, routing, design-system complexity or extra features.
If optional local LLM mode exists, add only an advanced developer toggle gated by VITE_ENABLE_LOCAL_LLM_TOGGLE=true.

Acceptance criteria:
- User can start a run.
- User can see progress.
- User can see final answer prominently.
- User can list and reopen past runs.
- Terminal reasons are human-readable.
- Raw step details are expandable.
- Empty/loading/error states exist.
- npm run build passes.
```

## Prompt 8 — Review

```text
Use the architecture-review and test-hardening skills.

Review the repo against:
- AGENTKIT_CLAUDE_CODE_BRIEF.md
- CLAUDE_CODE_BACKEND_ARCHITECTURE.md
- docs/API_CONTRACT.md
- docs/BUILD_PLAN.md

Do not add new features. Identify gaps, weak tests, overbuilt areas and contract drift.
```

## Prompt 9 — README

```text
Use the readme-writer skill.

Write or update README.md for submission.

Include:
- what the project is
- backend run commands
- frontend run commands
- test commands
- API examples
- architecture summary
- design decisions
- known gaps
- AI-assist log reference
- walkthrough script
```

---

# Skills visibility and usage

The skills are stored in `.claude/skills/`, which may be hidden in file managers. Use:

```bash
ls -la .claude/skills
find .claude/skills -maxdepth 2 -type f -name 'SKILL.md' -print
```

Recommended prompts:

```text
Use /backend-core-coder to implement Phase 1 only. Follow docs/API_CONTRACT.md and stop after tests pass.
```

```text
Use /frontend-ui-coder to implement the required single-page frontend against docs/API_CONTRACT.md. Do not add extra routes, auth or product features.
```

```text
Use /test-hardening to strengthen behaviour tests for guardrails, retries, persistence and local-LLM adapter boundaries.
```

```text
Use /code-reviewer to review the current diff. Do not edit files until after presenting findings.
```

```text
Use /commit-checker to inspect the diff, run quality gates and suggest a commit message.
```
