"""Concrete tool implementations for the 10 AgentKit mock tools.

All tools return deterministic canned data. fetch_weather deliberately fails
twice before succeeding so the retry policy can be exercised in tests.

State that must be reset between tests lives in module-level dicts; call
``reset_tool_state()`` from the test ``autouse`` fixture.
"""

import asyncio

from app.tools.schemas import ToolError, ToolResult

# ── Mutable state (reset per test) ───────────────────────────────────────────

# Maps run_id → call count for the retry scenario.
_fetch_weather_fail_counts: dict[str, int] = {}

# Maps idempotency_key → result for send_email idempotency.
_sent_emails: dict[str, ToolResult] = {}

# Maps tool_name → sleep duration in seconds (for timeout integration tests).
_tool_delays: dict[str, float] = {}


def reset_tool_state() -> None:
    """Clear all mutable inter-call state. Call from the autouse test fixture."""
    _fetch_weather_fail_counts.clear()
    _sent_emails.clear()
    _tool_delays.clear()


def set_tool_delay(name: str, seconds: float) -> None:
    """Make a tool sleep for *seconds* on its next call (for timeout tests)."""
    _tool_delays[name] = seconds


# ── Tool implementations ──────────────────────────────────────────────────────


async def search_docs(args: dict) -> ToolResult:  # type: ignore[type-arg]
    q = str(args.get("q", ""))
    if not q:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="MISSING_ARG",
                message="'q' is required",
                recoverable=False,
            ),
        )
    return ToolResult(
        ok=True,
        data={"matches": [{"id": "doc_q3_report", "title": "Q3 Report", "score": 0.95}]},
        error=None,
    )


async def fetch_doc(args: dict) -> ToolResult:  # type: ignore[type-arg]
    doc_id = str(args.get("doc_id", ""))
    if not doc_id:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="MISSING_ARG",
                message="'doc_id' is required",
                recoverable=False,
            ),
        )
    return ToolResult(
        ok=True,
        data={"doc_id": doc_id, "content": "Q3 revenue grew 12%. Support volume fell 8%."},
        error=None,
    )


async def send_email(args: dict) -> ToolResult:  # type: ignore[type-arg]
    idempotency_key = str(args.get("idempotency_key", ""))
    if not idempotency_key:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="IDEMPOTENCY_KEY_REQUIRED",
                message="send_email requires an 'idempotency_key' to prevent duplicate sends",
                recoverable=False,
            ),
        )

    # Return the cached result on duplicate key — idempotent at the application layer.
    if idempotency_key in _sent_emails:
        cached = _sent_emails[idempotency_key]
        result = ToolResult(
            ok=cached.ok,
            data=cached.data,
            error=cached.error,
            meta={"idempotency": "duplicate", "idempotency_key": idempotency_key},
        )
        return result

    to = str(args.get("to", ""))
    subject = str(args.get("subject", "(no subject)"))
    if not to:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="MISSING_ARG",
                message="'to' is required",
                recoverable=False,
            ),
        )

    result = ToolResult(
        ok=True,
        data={"message_id": f"msg_{idempotency_key[:8]}", "to": to, "subject": subject},
        error=None,
        meta={"idempotency_key": idempotency_key},
    )
    _sent_emails[idempotency_key] = result
    return result


async def create_calendar_event(args: dict) -> ToolResult:  # type: ignore[type-arg]
    title = str(args.get("title", "Untitled"))
    return ToolResult(
        ok=True,
        data={"event_id": "evt_001", "title": title, "created": True},
        error=None,
    )


async def query_sql(args: dict) -> ToolResult:  # type: ignore[type-arg]
    sql = str(args.get("sql", ""))
    if not sql:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="MISSING_ARG",
                message="'sql' is required",
                recoverable=False,
            ),
        )
    # Simulate bad query: keywords that indicate an intentionally broken query.
    if any(kw in sql.lower() for kw in ("drop", "delete", "truncate")):
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="SQL_FORBIDDEN",
                message="Only SELECT queries are permitted",
                recoverable=False,
            ),
        )
    if "bad_table" in sql.lower():
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="SQL_ERROR",
                message="Table 'bad_table' does not exist",
                recoverable=False,
            ),
        )
    return ToolResult(
        ok=True,
        data={"rows": [{"id": 1, "value": "example"}], "row_count": 1},
        error=None,
    )


async def summarise_text(args: dict) -> ToolResult:  # type: ignore[type-arg]
    text = str(args.get("text", ""))
    if not text:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="MISSING_ARG",
                message="'text' is required",
                recoverable=False,
            ),
        )
    return ToolResult(
        ok=True,
        data={"summary": "Revenue up 12%, support volume down 8%."},
        error=None,
    )


async def translate(args: dict) -> ToolResult:  # type: ignore[type-arg]
    text = str(args.get("text", ""))
    target_lang = str(args.get("target_lang", "fr"))
    if not text:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="MISSING_ARG",
                message="'text' is required",
                recoverable=False,
            ),
        )
    return ToolResult(
        ok=True,
        data={"translated": f"[{target_lang.upper()}] {text}", "target_lang": target_lang},
        error=None,
    )


async def fetch_weather(args: dict, *, _run_id: str = "default") -> ToolResult:  # type: ignore[type-arg]
    """Fail the first two calls per run, then succeed.

    The ``_run_id`` kwarg lets the runtime pass a per-run counter key so
    concurrent runs don't share state.
    """
    city = str(args.get("city", "Sydney"))
    count = _fetch_weather_fail_counts.get(_run_id, 0)

    if count < 2:
        _fetch_weather_fail_counts[_run_id] = count + 1
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="WEATHER_SERVICE_UNAVAILABLE",
                message="Weather service temporarily unavailable",
                recoverable=True,
            ),
        )

    # Third call succeeds.
    return ToolResult(
        ok=True,
        data={"city": city, "temp_c": 22, "condition": "Sunny"},
        error=None,
    )


async def lookup_contact(args: dict) -> ToolResult:  # type: ignore[type-arg]
    name = str(args.get("name", ""))
    if not name:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="MISSING_ARG",
                message="'name' is required",
                recoverable=False,
            ),
        )
    # Canned directory.
    directory: dict[str, dict[str, str]] = {
        "alice": {"email": "alice@example.com", "name": "Alice Smith"},
        "bob": {"email": "bob@example.com", "name": "Bob Jones"},
    }
    record = directory.get(name.lower())
    if record is None:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="CONTACT_NOT_FOUND",
                message=f"No contact found for '{name}'",
                recoverable=False,
            ),
        )
    return ToolResult(ok=True, data=record, error=None)


async def web_search(args: dict) -> ToolResult:  # type: ignore[type-arg]
    delay = _tool_delays.get("web_search", 0.0)
    if delay > 0:
        await asyncio.sleep(delay)
    q = str(args.get("q", ""))
    return ToolResult(
        ok=True,
        data={
            "results": [
                {"title": f"Result for: {q}", "snippet": "...", "url": "https://example.com"}
            ]
        },
        error=None,
    )
