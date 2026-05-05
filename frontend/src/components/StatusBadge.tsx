import type { RunStatus } from "../api/types";

interface StatusBadgeProps {
  status: RunStatus;
  label: string;
}

function statusClass(status: RunStatus): string {
  switch (status) {
    case "succeeded":
      return "badge badge--success";
    case "running":
    case "created":
    case "triaging":
    case "planned":
      return "badge badge--active";
    case "waiting_for_user":
      return "badge badge--waiting";
    case "error":
    case "stuck":
    case "timeout":
    case "step_cap":
    case "cost_cap":
    case "cancelled":
      return "badge badge--error";
    default:
      return "badge";
  }
}

export function StatusBadge({ status, label }: StatusBadgeProps) {
  return <span className={statusClass(status)}>{label}</span>;
}
