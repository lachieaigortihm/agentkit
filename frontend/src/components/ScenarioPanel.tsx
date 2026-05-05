import { useState } from "react";
import { createRun } from "../api/client";

interface Scenario {
  id: string;
  title: string;
  goal: string;
  description: string;
  badge: "success" | "guard" | "retry";
  steps: string;
}

const SCENARIOS: Scenario[] = [
  {
    id: "q3-email",
    title: "Q3 report → email Alice",
    goal: "summarise the q3 report and email alice",
    description: "Search docs, fetch the report, summarise it, look up Alice's contact, send email.",
    badge: "success",
    steps: "5 steps",
  },
  {
    id: "pricing",
    title: "Pricing docs summary",
    goal: "summarise the pricing docs",
    description: "Search for pricing documentation, fetch it, and produce a structured summary.",
    badge: "success",
    steps: "3 steps",
  },
  {
    id: "meeting",
    title: "Book meeting with Bob",
    goal: "book a meeting with bob about q3 results",
    description: "Look up Bob's contact, create a calendar event, and send him a confirmation email.",
    badge: "success",
    steps: "3 steps",
  },
  {
    id: "translate",
    title: "Translate onboarding guide",
    goal: "translate the onboarding guide to french",
    description: "Search for the onboarding guide, fetch it, and translate the full text to French.",
    badge: "success",
    steps: "3 steps",
  },
  {
    id: "weather",
    title: "Weather check — Sydney",
    goal: "what is the weather in sydney",
    description: "Fetches Sydney weather. The weather service is flaky — watch the runtime retry automatically.",
    badge: "retry",
    steps: "1 step + auto-retry",
  },
  {
    id: "stuck",
    title: "Stuck detector demo",
    goal: "stuck loop test",
    description: "The agent repeats the same tool call. The stuck detector fires after 3 identical calls.",
    badge: "guard",
    steps: "3 steps → guard",
  },
];

const BADGE_LABELS: Record<Scenario["badge"], string> = {
  success: "success",
  retry:   "retry",
  guard:   "guard fires",
};

interface ScenarioPanelProps {
  onRunCreated: (runId: string) => void;
}

export function ScenarioPanel({ onRunCreated }: ScenarioPanelProps) {
  const [launching, setLaunching] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function launch(scenario: Scenario) {
    if (launching) return;
    setLaunching(scenario.id);
    setError(null);
    try {
      const { run_id } = await createRun({ goal: scenario.goal });
      onRunCreated(run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start run");
    } finally {
      setLaunching(null);
    }
  }

  return (
    <div className="scenario-panel">
      <p className="scenario-heading">Try a demo</p>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <div className="scenario-grid">
        {SCENARIOS.map((s) => (
          <button
            key={s.id}
            type="button"
            className={`scenario-card${launching === s.id ? " scenario-card--loading" : ""}`}
            onClick={() => void launch(s)}
            disabled={launching !== null}
            aria-label={`Launch demo: ${s.title}`}
          >
            <div className="scenario-card-top">
              <span className="scenario-title">{s.title}</span>
              <span className={`scenario-badge scenario-badge--${s.badge}`}>
                {BADGE_LABELS[s.badge]}
              </span>
            </div>
            <p className="scenario-desc">{s.description}</p>
            <div className="scenario-card-foot">
              <span className="scenario-steps">{s.steps}</span>
              <span className="scenario-launch">
                {launching === s.id ? "Launching…" : "Launch →"}
              </span>
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}
