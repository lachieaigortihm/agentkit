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

export type StepType =
  | "triage"
  | "llm_response"
  | "tool_call"
  | "tool_result"
  | "clarification_request"
  | "final"
  | "guardrail"
  | "error";

export type StepStatus =
  | "pending"
  | "running"
  | "succeeded"
  | "failed"
  | "skipped"
  | "retrying";

export interface Step {
  step_number: number;
  step_type: StepType;
  status: StepStatus;
  tool_name: string | null;
  technical_label: string | null;
  friendly_message: string | null;
  cost: number;
  raw_args: Record<string, unknown> | null;
  raw_result: Record<string, unknown> | null;
  created_at: string;
}

export interface RunSummary {
  id: string;
  goal: string;
  status: RunStatus;
  reason: RunReason;
  outcome_label: string;
  human_status_message: string;
  llm_backend: string;
  total_cost: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface RunDetail extends RunSummary {
  final_answer: string | null;
  pending_clarification: null;
  steps: Step[];
}

export interface RunListResponse {
  items: RunSummary[];
  next_cursor: string | null;
}

export interface CreateRunResponse {
  run_id: string;
}

// Active statuses require polling; terminal statuses do not.
export const ACTIVE_STATUSES = new Set<RunStatus>([
  "created",
  "triaging",
  "planned",
  "running",
]);

export const TERMINAL_STATUSES = new Set<RunStatus>([
  "succeeded",
  "step_cap",
  "cost_cap",
  "stuck",
  "timeout",
  "error",
  "cancelled",
]);

export function isActive(status: RunStatus): boolean {
  return ACTIVE_STATUSES.has(status);
}

export function isTerminal(status: RunStatus): boolean {
  return TERMINAL_STATUSES.has(status);
}

export function isSuccess(status: RunStatus): boolean {
  return status === "succeeded";
}

export function isFailure(status: RunStatus): boolean {
  return (
    status === "step_cap" ||
    status === "cost_cap" ||
    status === "stuck" ||
    status === "timeout" ||
    status === "error"
  );
}
