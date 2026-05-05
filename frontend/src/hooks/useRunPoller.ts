import { useCallback, useEffect, useRef, useState } from "react";
import { getRun } from "../api/client";
import { isActive, type RunDetail } from "../api/types";

interface PollState {
  run: RunDetail | null;
  error: string | null;
  loading: boolean;
}

const POLL_INTERVAL_MS = 1500;

export function useRunPoller(runId: string | null): PollState {
  const [state, setState] = useState<PollState>({
    run: null,
    error: null,
    loading: false,
  });

  // Keep a ref to cancel in-flight timers when runId changes or component unmounts.
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const cancelledRef = useRef(false);

  const clearTimer = useCallback(() => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  useEffect(() => {
    if (!runId) {
      setState({ run: null, error: null, loading: false });
      return;
    }

    cancelledRef.current = false;
    setState({ run: null, error: null, loading: true });

    async function poll(): Promise<void> {
      if (cancelledRef.current) return;
      try {
        const run = await getRun(runId!);
        if (cancelledRef.current) return;
        setState({ run, error: null, loading: false });
        if (isActive(run.status)) {
          timerRef.current = setTimeout(() => void poll(), POLL_INTERVAL_MS);
        }
      } catch (err) {
        if (cancelledRef.current) return;
        setState((prev) => ({
          ...prev,
          loading: false,
          error: err instanceof Error ? err.message : "Failed to load run",
        }));
      }
    }

    void poll();

    return () => {
      cancelledRef.current = true;
      clearTimer();
    };
  }, [runId, clearTimer]);

  return state;
}
