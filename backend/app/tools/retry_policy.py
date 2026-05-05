"""Retry policy for the tool runtime.

Rules:
- A recoverable error (``error.recoverable == True``) may be retried up to
  ``MAX_RETRIES`` times.
- A semantic / permanent error (``error.recoverable == False``) must never be
  retried — retrying would not fix it and could cause side-effects.
- A successful result is never retried.
"""

from app.tools.schemas import ToolResult

MAX_RETRIES: int = 2  # maximum number of additional attempts after the first


def should_retry(result: ToolResult, attempt: int) -> bool:
    """Return True if the runtime should make another attempt.

    Args:
        result:  The ToolResult from the most recent attempt.
        attempt: The 0-based index of the attempt that just completed
                 (0 = first try, 1 = first retry, …).
    """
    if result.ok:
        return False
    if result.error is None:
        return False
    if not result.error.recoverable:
        return False
    return attempt < MAX_RETRIES
