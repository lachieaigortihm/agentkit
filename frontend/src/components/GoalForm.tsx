import { useState, type FormEvent, type KeyboardEvent } from "react";
import { createRun, type CreateRunInput } from "../api/client";

const SHOW_LOCAL_LLM_TOGGLE =
  import.meta.env.VITE_ENABLE_LOCAL_LLM_TOGGLE === "true";

interface GoalFormProps {
  onRunCreated: (runId: string) => void;
  disabled?: boolean;
}

export function GoalForm({ onRunCreated, disabled }: GoalFormProps) {
  const [goal, setGoal] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [maxSteps, setMaxSteps] = useState(20);
  const [maxCost, setMaxCost] = useState(0.5);
  const [llmBackend, setLlmBackend] = useState<"mock" | "local">("mock");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const trimmed = goal.trim();
    if (!trimmed || submitting || disabled) return;

    setSubmitting(true);
    setError(null);

    try {
      const input: CreateRunInput = {
        goal: trimmed,
        max_steps: maxSteps,
        max_cost_usd: maxCost,
        llm_backend: llmBackend,
      };
      const { run_id } = await createRun(input);
      setGoal("");
      onRunCreated(run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start run");
    } finally {
      setSubmitting(false);
    }
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    // Submit on Ctrl+Enter or Cmd+Enter
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      void submit(e as unknown as FormEvent);
    }
  }

  return (
    <form className="goal-form" onSubmit={(e) => void submit(e)}>
      <label htmlFor="goal-input" className="goal-label">
        What would you like the agent to do?
      </label>
      <div className="goal-input-row">
        <textarea
          id="goal-input"
          className="goal-textarea"
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="e.g. Summarise the Q3 report and email Alice"
          rows={3}
          disabled={submitting || disabled}
          aria-describedby={error ? "goal-error" : undefined}
        />
      </div>

      {error && (
        <p id="goal-error" className="form-error" role="alert">
          {error}
        </p>
      )}

      <div className="goal-actions">
        <button
          type="submit"
          className="btn btn--primary"
          disabled={!goal.trim() || submitting || disabled}
        >
          {submitting ? "Starting…" : "Run agent"}
        </button>
        <button
          type="button"
          className="btn btn--ghost"
          onClick={() => setShowAdvanced((v) => !v)}
          aria-expanded={showAdvanced}
        >
          {showAdvanced ? "Hide options" : "Advanced"}
        </button>
      </div>

      {showAdvanced && (
        <div className="advanced-panel" role="group" aria-label="Advanced options">
          <label className="adv-label">
            Max steps
            <input
              type="number"
              className="adv-input"
              value={maxSteps}
              min={1}
              max={100}
              onChange={(e) => setMaxSteps(Number(e.target.value))}
            />
          </label>
          <label className="adv-label">
            Budget (USD)
            <input
              type="number"
              className="adv-input"
              value={maxCost}
              min={0.01}
              max={10}
              step={0.01}
              onChange={(e) => setMaxCost(Number(e.target.value))}
            />
          </label>
          {SHOW_LOCAL_LLM_TOGGLE && (
            <label className="adv-label">
              Model mode
              <select
                className="adv-input adv-select"
                value={llmBackend}
                onChange={(e) =>
                  setLlmBackend(e.target.value as "mock" | "local")
                }
              >
                <option value="mock">Mock deterministic</option>
                <option value="local">Local experimental</option>
              </select>
            </label>
          )}
          {SHOW_LOCAL_LLM_TOGGLE && llmBackend === "local" && (
            <p className="adv-hint adv-hint--warn">
              Local mode routes to your local OpenAI-compatible server. Not
              required for review. Ensure the backend has ALLOW_LOCAL_LLM=true.
            </p>
          )}
          <p className="adv-hint">
            Ctrl+Enter to submit. Defaults: 20 steps, $0.50.
          </p>
        </div>
      )}
    </form>
  );
}
