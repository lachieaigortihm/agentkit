import { useRunPoller } from "../hooks/useRunPoller";
import { isActive, isFailure, isSuccess } from "../api/types";
import { StatusBadge } from "./StatusBadge";
import { StepList } from "./StepList";

interface RunDetailProps {
  runId: string;
}

export function RunDetail({ runId }: RunDetailProps) {
  const { run, error, loading } = useRunPoller(runId);

  if (loading && !run) {
    return (
      <div className="run-detail-loading" role="status" aria-live="polite">
        <span className="spinner" aria-hidden="true" />
        Loading run…
      </div>
    );
  }

  if (error && !run) {
    return (
      <div className="run-detail-error" role="alert">
        <p className="error-title">Could not load run</p>
        <p className="error-body">{error}</p>
      </div>
    );
  }

  if (!run) return null;

  const active = isActive(run.status);
  const succeeded = isSuccess(run.status);
  const failed = isFailure(run.status);

  return (
    <article className="run-detail" aria-label="Run detail">
      {/* Goal */}
      <header className="run-detail-header">
        <p className="run-goal">"{run.goal}"</p>
        <div className="run-meta">
          <StatusBadge status={run.status} label={run.outcome_label} />
          {active && (
            <span className="run-live-indicator" aria-label="Live updates active">
              <span className="pulse-dot" aria-hidden="true" />
              Live
            </span>
          )}
        </div>
      </header>

      {/* Human status message */}
      <p className="run-status-msg">{run.human_status_message}</p>

      {/* Final answer — most prominent element */}
      {succeeded && run.final_answer && (
        <section className="final-answer" aria-label="Final answer">
          <h2 className="final-answer-heading">Answer</h2>
          <p className="final-answer-body">{run.final_answer}</p>
        </section>
      )}

      {/* Error / cap explanation */}
      {failed && (
        <section className="run-outcome-error" role="alert" aria-label="Run outcome">
          <h2 className="run-outcome-heading">Why did it stop?</h2>
          <p className="run-outcome-body">{run.human_status_message}</p>
          {run.reason && (
            <p className="run-outcome-reason">
              Reason code: <code>{run.reason}</code>
            </p>
          )}
        </section>
      )}

      {/* Step timeline */}
      <StepList steps={run.steps} />

      {/* Cost footer */}
      {run.total_cost > 0 && (
        <footer className="run-cost">
          Total cost: ${run.total_cost.toFixed(4)}
        </footer>
      )}
    </article>
  );
}
