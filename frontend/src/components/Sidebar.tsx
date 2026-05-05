import { isActive, isSuccess, type RunSummary } from "../api/types";

interface SidebarProps {
  runs: RunSummary[];
  selectedRunId: string | null;
  onSelectRun: (runId: string) => void;
  error: string | null;
}

function runEntryClass(run: RunSummary, selected: boolean): string {
  const base = "sidebar-run";
  const state = isSuccess(run.status)
    ? "sidebar-run--success"
    : isActive(run.status)
      ? "sidebar-run--active"
      : "sidebar-run--error";
  return selected ? `${base} ${state} sidebar-run--selected` : `${base} ${state}`;
}

function truncate(text: string, max: number): string {
  return text.length > max ? text.slice(0, max - 1) + "…" : text;
}

export function Sidebar({
  runs,
  selectedRunId,
  onSelectRun,
  error,
}: SidebarProps) {
  return (
    <aside className="sidebar" aria-label="Past runs">
      <h2 className="sidebar-heading">Past runs</h2>

      {error && (
        <p className="sidebar-error" role="alert">
          {error}
        </p>
      )}

      {!error && runs.length === 0 && (
        <p className="sidebar-empty">No runs yet. Start one on the right.</p>
      )}

      <ul className="sidebar-list" role="list">
        {runs.map((run) => (
          <li key={run.id}>
            <button
              type="button"
              className={runEntryClass(run, run.id === selectedRunId)}
              onClick={() => onSelectRun(run.id)}
              aria-current={run.id === selectedRunId ? "true" : undefined}
            >
              <span className="sidebar-run-label">{run.outcome_label}</span>
              <span className="sidebar-run-goal">{truncate(run.goal, 60)}</span>
            </button>
          </li>
        ))}
      </ul>
    </aside>
  );
}
