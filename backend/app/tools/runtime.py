"""Tool runtime: dispatches tool calls, wraps exceptions, applies retry policy.

The runtime is the only place where tool functions are invoked. It:
1. Looks up the callable in the dispatch table.
2. Calls it with the provided args.
3. Retries on recoverable errors (up to MAX_RETRIES extra attempts).
4. Wraps unexpected exceptions in a structured ToolResult so the state machine
   always receives a typed result, never a raw exception.
"""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.tools import implementations as impl
from app.tools.registry import TOOL_BY_NAME
from app.tools.retry_policy import MAX_RETRIES, should_retry
from app.tools.schemas import ToolError, ToolResult

logger = logging.getLogger(__name__)

# ── Dispatch table ────────────────────────────────────────────────────────────
# Maps tool name → async callable. fetch_weather needs a run_id kwarg for the
# per-run failure counter; the runtime injects it specially.

_DISPATCH: dict[str, Callable[..., Awaitable[ToolResult]]] = {
    "search_docs": impl.search_docs,
    "fetch_doc": impl.fetch_doc,
    "send_email": impl.send_email,
    "create_calendar_event": impl.create_calendar_event,
    "query_sql": impl.query_sql,
    "summarise_text": impl.summarise_text,
    "translate": impl.translate,
    "fetch_weather": impl.fetch_weather,
    "lookup_contact": impl.lookup_contact,
    "web_search": impl.web_search,
}


async def execute_tool(
    tool_name: str,
    args: dict[str, Any],
    *,
    run_id: str = "default",
) -> ToolResult:
    """Execute a named tool with retry policy applied.

    Args:
        tool_name: Must be a key in the registry.
        args:      Parsed arguments from the LLM.
        run_id:    Forwarded to tools that need per-run state (e.g. fetch_weather).

    Returns:
        The final ToolResult after retries are exhausted or success is achieved.
        Never raises — unexpected exceptions become a ToolResult with ok=False.
    """
    fn = _DISPATCH.get(tool_name)
    if fn is None or tool_name not in TOOL_BY_NAME:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(
                code="UNKNOWN_TOOL",
                message=f"No tool registered with name '{tool_name}'",
                recoverable=False,
            ),
        )

    last_result: ToolResult | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            if tool_name == "fetch_weather":
                result = await fn(args, _run_id=run_id)
            else:
                result = await fn(args)
        except Exception as exc:
            logger.exception(
                "Tool '%s' raised an unexpected exception on attempt %d", tool_name, attempt
            )
            result = ToolResult(
                ok=False,
                data=None,
                error=ToolError(
                    code="TOOL_EXCEPTION",
                    message=str(exc),
                    recoverable=False,
                ),
            )

        if result.ok:
            if attempt > 0:
                logger.info(
                    "Tool '%s' succeeded after %d retry(ies)", tool_name, attempt
                )
            return result

        last_result = result

        if not should_retry(result, attempt):
            break

        logger.warning(
            "Tool '%s' attempt %d failed (recoverable) — retrying. error=%s",
            tool_name,
            attempt,
            result.error.code if result.error else "?",
        )

    # Exhausted attempts or non-recoverable error.
    assert last_result is not None
    if last_result.meta is None:
        last_result = ToolResult(
            ok=last_result.ok,
            data=last_result.data,
            error=last_result.error,
            meta={"retries_attempted": MAX_RETRIES},
        )
    else:
        last_result.meta["retries_attempted"] = MAX_RETRIES

    return last_result
