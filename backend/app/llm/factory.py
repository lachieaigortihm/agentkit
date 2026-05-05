"""LLM provider factory.

Returns the configured provider. Supports mock (default, deterministic) and
local (optional developer mode, requires ALLOW_LOCAL_LLM=true).
"""

from app.config import settings
from app.llm.base import LLMProvider
from app.llm.mock_llm import MockLLMProvider


def get_llm_provider(backend: str | None = None) -> LLMProvider:
    """Return the active LLM provider.

    Args:
        backend: Override the setting (useful in tests or per-run config).
                 Defaults to ``settings.llm_backend``.
    """
    effective = backend or settings.llm_backend

    if effective == "mock":
        return MockLLMProvider()

    if effective == "local":
        if not settings.allow_local_llm:
            raise ValueError(
                "Local LLM requested but ALLOW_LOCAL_LLM is not enabled. "
                "Set ALLOW_LOCAL_LLM=true to use the optional local provider."
            )
        # Import lazily so httpx is not required during the test suite when
        # local mode is disabled (tests never reach this branch).
        from app.llm.local_llm import LocalLLMProvider  # noqa: PLC0415

        return LocalLLMProvider(
            base_url=settings.local_llm_base_url,
            model=settings.local_llm_model,
            timeout=settings.local_llm_timeout,
        )

    raise ValueError(
        f"Unknown LLM backend {effective!r}. "
        "Valid values: 'mock', 'local' (requires ALLOW_LOCAL_LLM=true)."
    )
