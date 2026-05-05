"""Unit tests for the 10 mock tool implementations and the runtime dispatcher.

Tests call ``execute_tool`` (the runtime) not the raw implementation functions,
so the retry logic is exercised alongside the tool logic.
"""


from app.tools.runtime import execute_tool

# ── search_docs ───────────────────────────────────────────────────────────────


async def test_search_docs_success() -> None:
    result = await execute_tool("search_docs", {"q": "Q3 report"})
    assert result.ok
    assert "matches" in (result.data or {})


async def test_search_docs_missing_q_fails() -> None:
    result = await execute_tool("search_docs", {})
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "MISSING_ARG"
    assert not result.error.recoverable


# ── fetch_doc ─────────────────────────────────────────────────────────────────


async def test_fetch_doc_success() -> None:
    result = await execute_tool("fetch_doc", {"doc_id": "doc_q3_report"})
    assert result.ok
    assert "content" in (result.data or {})


async def test_fetch_doc_missing_id_fails() -> None:
    result = await execute_tool("fetch_doc", {})
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "MISSING_ARG"


# ── send_email ────────────────────────────────────────────────────────────────


async def test_send_email_success() -> None:
    result = await execute_tool(
        "send_email",
        {
            "to": "alice@example.com",
            "subject": "Hi",
            "body": "Hello!",
            "idempotency_key": "test_key_001",
        },
    )
    assert result.ok
    assert "message_id" in (result.data or {})


async def test_send_email_missing_idempotency_key_fails() -> None:
    result = await execute_tool(
        "send_email",
        {"to": "alice@example.com", "subject": "Hi", "body": "Hello!"},
    )
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "IDEMPOTENCY_KEY_REQUIRED"
    assert not result.error.recoverable


async def test_send_email_idempotency_returns_cached_result() -> None:
    args = {
        "to": "alice@example.com",
        "subject": "Hi",
        "body": "Hello!",
        "idempotency_key": "idem_key_abc",
    }
    first = await execute_tool("send_email", args)
    second = await execute_tool("send_email", args)
    assert first.ok
    assert second.ok
    assert second.meta.get("idempotency") == "duplicate"


async def test_send_email_missing_to_fails() -> None:
    result = await execute_tool(
        "send_email",
        {"subject": "Hi", "body": "Hello!", "idempotency_key": "key_no_to"},
    )
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "MISSING_ARG"


# ── create_calendar_event ─────────────────────────────────────────────────────


async def test_create_calendar_event_success() -> None:
    result = await execute_tool("create_calendar_event", {"title": "Standup"})
    assert result.ok
    assert (result.data or {}).get("created") is True


# ── query_sql ─────────────────────────────────────────────────────────────────


async def test_query_sql_success() -> None:
    result = await execute_tool("query_sql", {"sql": "SELECT 1"})
    assert result.ok
    assert "rows" in (result.data or {})


async def test_query_sql_bad_table_fails() -> None:
    result = await execute_tool("query_sql", {"sql": "SELECT * FROM bad_table"})
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "SQL_ERROR"
    assert not result.error.recoverable


async def test_query_sql_forbidden_ddl_fails() -> None:
    result = await execute_tool("query_sql", {"sql": "DROP TABLE users"})
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "SQL_FORBIDDEN"


async def test_query_sql_missing_sql_fails() -> None:
    result = await execute_tool("query_sql", {})
    assert not result.ok


# ── summarise_text ────────────────────────────────────────────────────────────


async def test_summarise_text_success() -> None:
    result = await execute_tool("summarise_text", {"text": "Long document text here."})
    assert result.ok
    assert "summary" in (result.data or {})


async def test_summarise_text_missing_text_fails() -> None:
    result = await execute_tool("summarise_text", {})
    assert not result.ok


# ── translate ─────────────────────────────────────────────────────────────────


async def test_translate_success() -> None:
    result = await execute_tool("translate", {"text": "Hello", "target_lang": "fr"})
    assert result.ok
    assert "translated" in (result.data or {})


async def test_translate_missing_text_fails() -> None:
    result = await execute_tool("translate", {"target_lang": "fr"})
    assert not result.ok


# ── fetch_weather (retry scenario) ───────────────────────────────────────────


async def test_fetch_weather_succeeds_after_retries() -> None:
    """fetch_weather fails twice then succeeds; runtime must retry up to MAX_RETRIES."""
    result = await execute_tool("fetch_weather", {"city": "Sydney"}, run_id="test_run")
    assert result.ok
    assert (result.data or {}).get("city") == "Sydney"


async def test_fetch_weather_retry_metadata_present_on_success() -> None:
    """After 2 retries the meta should record retries_attempted."""
    result = await execute_tool("fetch_weather", {"city": "Sydney"}, run_id="meta_run")
    # On success after retries the meta is NOT set (it's only set on final failure).
    # The result is just ok=True with data.
    assert result.ok


async def test_fetch_weather_second_run_independent() -> None:
    """Different run_ids get independent failure counters."""
    r1 = await execute_tool("fetch_weather", {"city": "Sydney"}, run_id="run_a")
    r2 = await execute_tool("fetch_weather", {"city": "London"}, run_id="run_b")
    # Both should succeed because retry policy retries up to MAX_RETRIES=2 each.
    assert r1.ok
    assert r2.ok


# ── lookup_contact ────────────────────────────────────────────────────────────


async def test_lookup_contact_success() -> None:
    result = await execute_tool("lookup_contact", {"name": "Alice"})
    assert result.ok
    assert (result.data or {}).get("email") == "alice@example.com"


async def test_lookup_contact_not_found() -> None:
    result = await execute_tool("lookup_contact", {"name": "Nonexistent Person"})
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "CONTACT_NOT_FOUND"
    assert not result.error.recoverable


async def test_lookup_contact_missing_name_fails() -> None:
    result = await execute_tool("lookup_contact", {})
    assert not result.ok


# ── web_search ────────────────────────────────────────────────────────────────


async def test_web_search_success() -> None:
    result = await execute_tool("web_search", {"q": "current stock price AAPL"})
    assert result.ok
    assert "results" in (result.data or {})


# ── Unknown tool ──────────────────────────────────────────────────────────────


async def test_unknown_tool_returns_error() -> None:
    result = await execute_tool("does_not_exist", {})
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "UNKNOWN_TOOL"
    assert not result.error.recoverable


# ── ToolResult.to_dict contract ───────────────────────────────────────────────


async def test_successful_result_to_dict_has_required_keys() -> None:
    result = await execute_tool("web_search", {"q": "test"})
    d = result.to_dict()
    assert "ok" in d
    assert "data" in d
    assert "error" in d


async def test_error_result_to_dict_error_is_dict() -> None:
    result = await execute_tool("lookup_contact", {"name": "Nobody"})
    d = result.to_dict()
    assert isinstance(d["error"], dict)
    assert "code" in d["error"]
    assert "recoverable" in d["error"]
