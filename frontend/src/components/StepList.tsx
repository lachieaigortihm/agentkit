import { useState } from "react";
import type { Step } from "../api/types";

interface StepListProps {
  steps: Step[];
}

interface StepRowProps {
  step: Step;
}

function stepIcon(step: Step): string {
  if (step.step_type === "final") return "✓";
  if (step.step_type === "guardrail") return "⚠";
  if (step.step_type === "error") return "✗";
  if (step.status === "failed") return "✗";
  return "→";
}

function stepRowClass(step: Step): string {
  if (step.step_type === "final") return "step-row step-row--final";
  if (step.step_type === "guardrail" || step.step_type === "error")
    return "step-row step-row--error";
  if (step.status === "failed") return "step-row step-row--failed";
  return "step-row";
}

function StepRow({ step }: StepRowProps) {
  const [expanded, setExpanded] = useState(false);

  const label =
    step.friendly_message ??
    step.technical_label ??
    step.tool_name ??
    step.step_type;

  const hasRaw = step.raw_args !== null || step.raw_result !== null;

  return (
    <li className={stepRowClass(step)}>
      <div className="step-main">
        <span className="step-icon" aria-hidden="true">
          {stepIcon(step)}
        </span>
        <span className="step-label">{label}</span>
        {hasRaw && (
          <button
            type="button"
            className="step-toggle"
            onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
            aria-label={expanded ? "Hide raw details" : "Show raw details"}
          >
            {expanded ? "Hide" : "Details"}
          </button>
        )}
      </div>
      {expanded && hasRaw && (
        <details open className="step-raw">
          <summary className="step-raw-summary">Raw details</summary>
          {step.raw_args !== null && (
            <div className="step-raw-section">
              <span className="step-raw-label">Args</span>
              <pre className="step-raw-code">
                {JSON.stringify(step.raw_args, null, 2)}
              </pre>
            </div>
          )}
          {step.raw_result !== null && (
            <div className="step-raw-section">
              <span className="step-raw-label">Result</span>
              <pre className="step-raw-code">
                {JSON.stringify(step.raw_result, null, 2)}
              </pre>
            </div>
          )}
        </details>
      )}
    </li>
  );
}

export function StepList({ steps }: StepListProps) {
  if (steps.length === 0) {
    return <p className="step-empty">No steps yet…</p>;
  }

  // Show non-final steps in the timeline; final step is shown as FinalAnswer above.
  const timelineSteps = steps.filter((s) => s.step_type !== "final");

  if (timelineSteps.length === 0) return null;

  return (
    <section className="step-list-section" aria-label="Agent steps">
      <h3 className="step-list-heading">Steps</h3>
      <ol className="step-list">
        {timelineSteps.map((step) => (
          <StepRow key={step.step_number} step={step} />
        ))}
      </ol>
    </section>
  );
}
