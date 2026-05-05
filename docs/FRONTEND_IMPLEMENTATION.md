# Frontend Implementation Notes

## Purpose

Build only the frontend required by the assignment.

The frontend should help a reviewer and non-technical user understand what the agent is doing. It should not become a separate product.

## Stack

- Vite
- React
- TypeScript
- CSS, CSS Modules, Tailwind or light component library

## One-page layout

Recommended layout:

```text
┌────────────────────────────────────────────────────────────┐
│ Header: AgentKit                                           │
├───────────────────────┬────────────────────────────────────┤
│ Past runs             │ Main run area                       │
│                       │                                    │
│ - Complete            │ Goal input                          │
│ - Needs input         │ Status badge                        │
│ - Budget reached      │ Human status message                │
│                       │ Final answer panel                  │
│                       │ Timeline                            │
│                       │ Clarification panel if needed       │
└───────────────────────┴────────────────────────────────────┘
```

## Components

### RunComposer

Goal:

- accept a plain-language goal
- submit `POST /runs`
- hide technical knobs by default

Props:

```ts
interface RunComposerProps {
  onRunCreated: (runId: string) => void;
}
```

### RunList

Goal:

- display recent runs
- show outcome label
- allow reopening a run

Props:

```ts
interface RunListProps {
  runs: RunSummary[];
  selectedRunId?: string;
  onSelectRun: (runId: string) => void;
}
```

### RunStatusBadge

Goal:

- visually distinguish statuses

Inputs:

```ts
status: RunStatus
outcomeLabel: string
```

### FinalAnswer

Goal:

- show final answer prominently when available

Rules:

- hide if `final_answer` is null
- do not bury final answer at bottom of timeline

### RunTimeline

Goal:

- show steps in friendly language
- keep raw details expandable

### RunStep

Goal:

- one timeline row
- default: friendly message
- expanded: raw args/result

### ClarificationPanel

Goal:

- show pending question if `status = waiting_for_user`
- allow resume if resume endpoint exists
- if resume is not implemented, display clear known-gap message

### EmptyState

Use when:

- no run selected
- no past runs
- app first loads

### ErrorState

Use when:

- API call fails
- backend unavailable

Do not leave spinner running forever.


## Optional developer-only LLM mode toggle

The normal frontend should not show technical model controls.

If optional local LLM developer mode is implemented, expose it only when:

```env
VITE_ENABLE_LOCAL_LLM_TOGGLE=true
```

Recommended UI:

```text
Advanced developer options
  Model mode
    Mock deterministic
    Local experimental
```

Rules:

- Default selection is mock.
- Clearly label local mode as experimental.
- Do not expose local mode in screenshots or normal reviewer walkthrough unless explaining it as optional.
- Send `llm_backend` in `POST /runs` only when the developer toggle is enabled.
- If backend rejects local mode, show a clear error instead of spinning.

## API client

Create:

```text
frontend/src/api/client.ts
frontend/src/api/types.ts
```

Required functions:

```ts
createRun(input: CreateRunRequest): Promise<CreateRunResponse>
listRuns(): Promise<ListRunsResponse>
getRun(runId: string): Promise<RunDetail>
resumeRun?(runId: string, input: ResumeRunRequest): Promise<ResumeRunResponse>
```

## Polling

Poll every 1–2 seconds while status is:

```text
created
triaging
planned
running
```

Stop polling when status is:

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

## UX rules

- The goal, current status and final answer should be visually prominent.
- Friendly messages should be default.
- Raw tool details should be expandable.
- Terminal reasons should be translated into human language.
- Loading, empty and error states must be handled.
- Keyboard focus styles must not be removed.
- Avoid heavy animations or complex routing.

## Acceptance checklist

- [ ] User can start a run.
- [ ] User can see active progress.
- [ ] User can see final answer prominently.
- [ ] User can list/reopen past runs.
- [ ] Terminal statuses are visually distinct.
- [ ] `waiting_for_user` displays pending clarification.
- [ ] Raw step args/results are expandable.
- [ ] Backend unavailable state is handled.
- [ ] `npm run build` passes.
