import { useCallback, useEffect, useRef, useState } from "react";
import { listRuns } from "../api/client";
import type { RunSummary } from "../api/types";

const SIDEBAR_POLL_MS = 5000;

export function useRunList(): {
  runs: RunSummary[];
  error: string | null;
  refresh: () => void;
} {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const mountedRef = useRef(true);

  const load = useCallback(async () => {
    try {
      const resp = await listRuns();
      if (!mountedRef.current) return;
      setRuns(resp.items);
      setError(null);
    } catch (err) {
      if (!mountedRef.current) return;
      setError(err instanceof Error ? err.message : "Failed to load runs");
    }
    timerRef.current = setTimeout(() => void load(), SIDEBAR_POLL_MS);
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    void load();
    return () => {
      mountedRef.current = false;
      if (timerRef.current !== null) clearTimeout(timerRef.current);
    };
  }, [load]);

  const refresh = useCallback(() => {
    if (timerRef.current !== null) clearTimeout(timerRef.current);
    void load();
  }, [load]);

  return { runs, error, refresh };
}
