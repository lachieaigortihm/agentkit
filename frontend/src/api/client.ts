import type {
  CreateRunResponse,
  RunDetail,
  RunListResponse,
} from "./types";

// ── Error helpers ─────────────────────────────────────────────────────────────

/** Structured error surfaced to UI components. */
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number | null,
    public readonly code: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * Extract the most useful human message from any error response shape.
 *
 * Handles:
 *  - Our contract shape:     { error: { code, message } }
 *  - FastAPI 422:            { detail: [{ msg, loc, type }] }
 *  - FastAPI plain string:   { detail: "..." }
 *  - Anything else:          falls back to the HTTP status line
 */
function extractErrorMessage(body: unknown, status: number): string {
  if (typeof body !== "object" || body === null) return `HTTP ${status}`;

  // Our contract: { error: { message } }
  const asContract = body as { error?: { message?: string; code?: string } };
  if (asContract.error?.message) return asContract.error.message;

  // FastAPI validation error: { detail: [{msg, loc}] }
  const asFastApi = body as {
    detail?: string | Array<{ msg?: string; loc?: unknown[] }>;
  };
  if (Array.isArray(asFastApi.detail)) {
    const first = asFastApi.detail[0];
    if (first?.msg) return `Validation error: ${first.msg}`;
    return "Validation error — check your input.";
  }
  if (typeof asFastApi.detail === "string") return asFastApi.detail;

  return `HTTP ${status}`;
}

function extractErrorCode(body: unknown): string {
  if (typeof body !== "object" || body === null) return "HTTP_ERROR";
  const asContract = body as { error?: { code?: string } };
  return asContract.error?.code ?? "HTTP_ERROR";
}

// ── Core fetch wrapper ────────────────────────────────────────────────────────

async function fetchJSON<T>(url: string, options?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    // Network-level failure (server down, no internet, CORS preflight rejected).
    throw new ApiError(
      "Could not connect to the server. Is the backend running?",
      null,
      "NETWORK_ERROR"
    );
  }

  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      // Response body is not JSON — use the status line.
    }
    throw new ApiError(
      extractErrorMessage(body, res.status),
      res.status,
      extractErrorCode(body)
    );
  }

  return res.json() as Promise<T>;
}

// ── Public API functions ──────────────────────────────────────────────────────

export interface CreateRunInput {
  goal: string;
  max_steps?: number;
  max_cost_usd?: number;
  llm_backend?: "mock" | "local";
}

export async function createRun(
  input: CreateRunInput
): Promise<CreateRunResponse> {
  return fetchJSON<CreateRunResponse>("/runs", {
    method: "POST",
    body: JSON.stringify({
      goal: input.goal,
      max_steps: input.max_steps ?? 20,
      max_cost_usd: input.max_cost_usd ?? 0.5,
      llm_backend: input.llm_backend ?? "mock",
    }),
  });
}

export async function getRun(runId: string): Promise<RunDetail> {
  return fetchJSON<RunDetail>(`/runs/${runId}`);
}

export async function listRuns(limit = 30): Promise<RunListResponse> {
  return fetchJSON<RunListResponse>(`/runs?limit=${limit}`);
}
