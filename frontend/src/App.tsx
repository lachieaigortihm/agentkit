import { useState } from "react";
import { GoalForm } from "./components/GoalForm";
import { RunDetail } from "./components/RunDetail";
import { ScenarioPanel } from "./components/ScenarioPanel";
import { Sidebar } from "./components/Sidebar";
import { useRunList } from "./hooks/useRunList";

export default function App() {
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const { runs, error: sidebarError, refresh } = useRunList();

  function handleRunCreated(runId: string) {
    setSelectedRunId(runId);
    // Refresh sidebar after a short delay so the new run appears.
    setTimeout(refresh, 1000);
  }

  return (
    <div className="app-shell">
      {/* ── Header ──────────────────────────────────────────────── */}
      <header className="app-header">
        <span className="app-logo">AgentKit</span>
        <span className="app-tagline">Deterministic agent runtime</span>
      </header>

      {/* ── Body ────────────────────────────────────────────────── */}
      <div className="app-body">
        {/* Sidebar: past runs */}
        <Sidebar
          runs={runs}
          selectedRunId={selectedRunId}
          onSelectRun={setSelectedRunId}
          error={sidebarError}
        />

        {/* Main panel */}
        <main className="main-panel">
          {/* Goal form — always visible at top */}
          <GoalForm
            onRunCreated={handleRunCreated}
            disabled={false}
          />

          {/* Divider + run content */}
          {selectedRunId ? (
            <div className="run-container">
              <RunDetail runId={selectedRunId} />
            </div>
          ) : (
            <div className="empty-state" role="status">
              <p className="empty-state-icon" aria-hidden="true">◎</p>
              <p className="empty-state-title">No run selected</p>
              <p className="empty-state-body">
                Enter a goal above to start a new run, or launch one of the
                demos below.
              </p>
              <ScenarioPanel onRunCreated={handleRunCreated} />
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
