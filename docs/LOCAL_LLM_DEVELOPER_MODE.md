# Optional Local LLM Developer Mode

## Purpose

The assignment path must remain deterministic and mock-first. This document defines an optional developer-only local LLM adapter so the runtime can be tested against a real, messy model without changing the submitted behaviour.

Use this mode to answer the practical question:

```text
Can the deterministic runtime safely handle non-deterministic model output?
```

Do not use this mode to replace the mock LLM in tests, screenshots, or the primary walkthrough unless explicitly explaining it as optional experimentation.

## Available local models

Lachie's local model directory may contain files such as:

```text
~/qwen-server/models/mmproj-F16.gguf
~/qwen-server/models/qwen3.5-9b-q6_k.gguf
~/qwen-server/models/qwen3.5-9b-mmproj.gguf
~/qwen-server/models/Qwen3.5-9B-Q6_K.gguf
```

These model files must stay outside the repo.

## Recommended runtime shape

Serve the local GGUF model through an OpenAI-compatible local server, for example llama.cpp server or llama-cpp-python server.

The AgentKit backend should only know about an HTTP-compatible local model endpoint:

```text
LOCAL_LLM_BASE_URL=http://localhost:8080/v1
LOCAL_LLM_MODEL=qwen3.5-9b-q6_k
```

Do not couple AgentKit directly to model file paths unless there is a small helper script outside the core app.

## Configuration

Default submitted mode:

```env
LLM_BACKEND=mock
ALLOW_LOCAL_LLM=false
```

Developer local mode:

```env
LLM_BACKEND=local
ALLOW_LOCAL_LLM=true
LOCAL_LLM_BASE_URL=http://localhost:8080/v1
LOCAL_LLM_MODEL=qwen3.5-9b-q6_k
```

Frontend developer toggle:

```env
VITE_ENABLE_LOCAL_LLM_TOGGLE=true
```

If `ALLOW_LOCAL_LLM=false`, the backend must reject `llm_backend="local"` requests even if the frontend sends them.

## Provider architecture

Create a stable provider interface:

```text
backend/app/llm/
  base.py
  mock_llm.py
  local_llm.py
  factory.py
```

Rules:

- `MockLLMProvider` remains the default.
- `LocalLLMProvider` implements the same interface.
- `get_llm_provider()` chooses based on config and/or per-run developer request.
- Tests use mock mode by default.
- Local mode must not be imported in a way that requires local server dependencies during tests.

## Internal response contract

Both providers must return the same internal response type.

Valid response examples:

```json
{
  "type": "tool_call",
  "tool": "search_docs",
  "args": {"q": "Q3 report"},
  "cost": 0.001
}
```

```json
{
  "type": "final",
  "content": "I found and summarised the Q3 report.",
  "cost": 0.001
}
```

```json
{
  "type": "clarification_request",
  "question": "Which Sarah do you mean?",
  "options": [
    {"id": "sarah_chen", "label": "Sarah Chen"},
    {"id": "sarah_jones", "label": "Sarah Jones"}
  ],
  "cost": 0.001
}
```

Any malformed JSON, unknown tool, invalid args or missing required field must become a structured model error, not a crash.

## Required safety boundary

Local model output must still flow through:

```text
Local model output
  -> response validator
  -> risk policy
  -> HITL gate
  -> tool runtime
  -> persistence
  -> guardrails
```

The local model must never execute tools directly.

## Prompting local models

The local provider should use a strict system prompt:

```text
You are an agent planner inside a controlled runtime.
Return only valid JSON.
Do not use markdown.
Do not explain yourself outside JSON.
You may return exactly one of:
1. tool_call
2. final
3. clarification_request
You cannot execute tools. You can only request a tool call.
Only use tools included in candidate_tools.
```

The response validator is still mandatory because local models may ignore this instruction.

## API contract impact

`POST /runs` may accept optional developer-only `llm_backend`:

```json
{
  "goal": "Find and summarise the Q3 report",
  "max_steps": 20,
  "max_cost_usd": 0.5,
  "llm_backend": "mock"
}
```

Allowed values:

```ts
type LLMBackend = "mock" | "local";
```

Rules:

- Field is optional.
- Omitted means backend default.
- Backend default must be `mock`.
- `local` is accepted only when local mode is explicitly enabled.
- Run responses should include `llm_backend` so the frontend can show developer-mode context when enabled.

## Frontend impact

Do not expose local mode in the normal user flow.

If implemented, show it only in an advanced/developer area:

```text
Advanced
  Model mode
    Mock deterministic
    Local experimental
```

The UI should label local mode as experimental and not required for review.

## Tests

Add tests that do not require the actual local model:

- factory defaults to mock
- factory rejects local mode when disabled
- factory selects local when enabled
- local provider maps valid JSON to internal response
- local provider converts malformed JSON to `INVALID_MODEL_RESPONSE`
- mock provider remains deterministic
- integration tests still use mock provider

Do not write tests that require Qwen, llama.cpp, GPU, or a running local server.

## README wording

Use language like:

```text
The submitted path uses the deterministic mock LLM required by the assignment. An optional local developer mode can route through a local OpenAI-compatible server for experimentation. This mode is not required for review and is not used by the automated tests. Local model output is still validated, risk-checked, persisted and bounded by the same deterministic runtime.
```

Avoid language like:

```text
This project uses a real LLM instead of the mock.
```
