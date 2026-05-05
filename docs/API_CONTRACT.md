# API Contract

## Purpose

This document is the shared contract between backend and frontend.

If the backend response shape changes, update this document first.

The frontend should not infer important state from raw database fields. The backend should provide clear display fields such as `human_status_message`, `outcome_label`, `friendly_message`, `final_answer`, and `pending_clarification`.

## Base URL

Local development:

```text
http://localhost:8000
```

The frontend may use a Vite dev proxy.

## Run statuses

```ts
export type RunStatus =
  | "created"
  | "triaging"
  | "planned"
  | "running"
  | "waiting_for_user"
  | "succeeded"
  | "step_cap"
  | "cost_cap"
  | "stuck"
  | "timeout"
  | "error"
  | "cancelled";
```

## Terminal reasons

```ts
export type RunReason =
  | "succeeded"
  | "step_cap"
  | "cost_cap"
  | "stuck"
  | "timeout"
  | "error"
  | "cancelled"
  | "needs_clarification"
  | null;
```

Notes:

- `status` describes the lifecycle state.
- `reason` explains why the run stopped or paused.
- For active states, `reason` can be `null`.
- For `waiting_for_user`, `reason` should usually be `needs_clarification`.

## LLM backend mode

The submitted/default backend mode is deterministic mock mode. A developer-only local mode may be supported for local experimentation.

```ts
export type LLMBackend = "mock" | "local";
```

Rules:

- `mock` is the default.
- `local` is optional and must be explicitly enabled by backend config.
- Automated tests should use `mock`.
- Local model output must still pass through response validation, risk policy, HITL, tool runtime, persistence and guardrails.
- The frontend should only expose this control behind an advanced developer toggle.

## POST /runs

Create and start a run.

### Request

```json
{
  "goal": "Find the Q3 report and summarise it",
  "max_steps": 20,
  "max_cost_usd": 0.5,
  "llm_backend": "mock"
}
```

### Response

Notes:

- `llm_backend` is optional and developer-only.
- Omit `llm_backend` for normal assignment usage.
- If `llm_backend = "local"` and local mode is disabled, return a clear validation error.

Preferred MVP response:

```json
{
  "run_id": "run_123"
}
```

Frontend should then call `GET /runs/{run_id}` and poll while active.

## GET /runs

List recent runs, newest first.

### Query params

```text
limit=20
cursor=<optional>
```

### Response

```json
{
  "items": [
    {
      "id": "run_123",
      "goal": "Find the Q3 report and summarise it",
      "status": "succeeded",
      "reason": "succeeded",
      "outcome_label": "Complete",
      "human_status_message": "The run completed successfully.",
      "llm_backend": "mock",
      "total_cost": 0.009,
      "created_at": "2026-05-04T10:00:00Z",
      "started_at": "2026-05-04T10:00:00Z",
      "finished_at": "2026-05-04T10:00:04Z"
    }
  ],
  "next_cursor": null
}
```

## GET /runs/{run_id}

Return run detail and steps.

### Response

```json
{
  "id": "run_123",
  "goal": "Find the Q3 report and summarise it",
  "status": "succeeded",
  "reason": "succeeded",
  "outcome_label": "Complete",
  "human_status_message": "The run completed successfully.",
  "llm_backend": "mock",
  "final_answer": "The Q3 report says revenue grew 12% while support volume fell 8%.",
  "total_cost": 0.009,
  "created_at": "2026-05-04T10:00:00Z",
  "started_at": "2026-05-04T10:00:00Z",
  "finished_at": "2026-05-04T10:00:04Z",
  "pending_clarification": null,
  "steps": [
    {
      "step_number": 1,
      "step_type": "tool_call",
      "status": "succeeded",
      "tool_name": "search_docs",
      "technical_label": "search_docs",
      "friendly_message": "Searching documents for “Q3 report”.",
      "cost": 0.002,
      "raw_args": {
        "q": "Q3 report"
      },
      "raw_result": {
        "ok": true,
        "data": {
          "matches": [
            {
              "id": "doc_q3_report",
              "title": "Q3 Report"
            }
          ]
        },
        "error": null
      },
      "created_at": "2026-05-04T10:00:01Z"
    }
  ]
}
```

## Step types

```ts
export type StepType =
  | "triage"
  | "llm_response"
  | "tool_call"
  | "tool_result"
  | "clarification_request"
  | "final"
  | "guardrail"
  | "error";
```

## Step statuses

```ts
export type StepStatus =
  | "pending"
  | "running"
  | "succeeded"
  | "failed"
  | "skipped"
  | "retrying";
```

## Pending clarification

When `status = "waiting_for_user"`, response should include:

```json
{
  "question": "Which Sarah should I use?",
  "kind": "choice",
  "options": [
    {
      "id": "sarah_chen",
      "label": "Sarah Chen — Finance",
      "description": "sarah.chen@example.com"
    },
    {
      "id": "sarah_jones",
      "label": "Sarah Jones — Sales",
      "description": "sarah.jones@example.com"
    }
  ],
  "pending_action": {
    "tool_name": "send_email",
    "summary": "Send the Q3 report once the recipient is confirmed."
  }
}
```

Type shape:

```ts
export type ClarificationKind = "choice" | "confirm" | "free_text";

export interface PendingClarification {
  question: string;
  kind: ClarificationKind;
  options?: Array<{
    id: string;
    label: string;
    description?: string;
  }>;
  pending_action?: {
    tool_name?: string;
    summary: string;
  };
}
```

## POST /runs/{run_id}/resume

Optional but recommended for HITL.

### Request

```json
{
  "answer": {
    "type": "choice",
    "selected_option_id": "sarah_chen"
  }
}
```

or:

```json
{
  "answer": {
    "type": "confirm",
    "confirmed": true
  }
}
```

or:

```json
{
  "answer": {
    "type": "free_text",
    "text": "Use Sarah Chen in Finance"
  }
}
```

### Response

```json
{
  "run_id": "run_123",
  "status": "running"
}
```

Frontend should poll `GET /runs/{run_id}` after resuming.

## Human status messages

| Status/reason | `outcome_label` | `human_status_message` |
|---|---|---|
| `running` | Working | The agent is working through the next step. |
| `succeeded` | Complete | The run completed successfully. |
| `cost_cap` | Budget reached | The run stopped because it reached the configured budget. |
| `step_cap` | Step limit reached | The run stopped because it reached the maximum number of steps. |
| `stuck` | Agent got stuck | The run stopped because the agent repeated the same action too many times. |
| `timeout` | Timed out | The run stopped because it exceeded the time limit. |
| `waiting_for_user` | Needs input | The agent needs your input before it can continue. |
| `error` | Error | The run stopped because an error occurred. |

## Frontend polling rules

Poll every 1–2 seconds while status is one of:

```text
created
triaging
planned
running
```

Do not poll while status is:

```text
waiting_for_user
succeeded
step_cap
cost_cap
stuck
timeout
error
cancelled
```

## Error response shape

```json
{
  "error": {
    "code": "RUN_NOT_FOUND",
    "message": "No run exists with id run_123"
  }
}
```

## Contract acceptance checklist

- [ ] `POST /runs` returns a `run_id`.
- [ ] `GET /runs` returns frontend-friendly summaries.
- [ ] `GET /runs/{run_id}` returns detail and steps.
- [ ] Run detail includes `human_status_message`.
- [ ] Run detail includes `final_answer`.
- [ ] Run detail includes `pending_clarification`.
- [ ] Steps include `friendly_message`.
- [ ] Steps include expandable raw details.
- [ ] Frontend does not require fake state or hardcoded mock data.
