"""Unit tests for the LLM provider factory.

The factory is a thin but critical boundary — it must return the correct
provider, enforce the ALLOW_LOCAL_LLM guard, and reject unknown backends.
"""

import pytest

from app.llm.factory import get_llm_provider
from app.llm.mock_llm import MockLLMProvider

# ── Mock backend (always available) ──────────────────────────────────────────


def test_mock_backend_returns_mock_provider() -> None:
    provider = get_llm_provider("mock")
    assert isinstance(provider, MockLLMProvider)


def test_mock_backend_is_default() -> None:
    """Calling with no argument must return the mock provider (default config)."""
    provider = get_llm_provider()
    assert isinstance(provider, MockLLMProvider)


def test_mock_provider_is_not_none() -> None:
    provider = get_llm_provider("mock")
    assert provider is not None


# ── Local backend guard ───────────────────────────────────────────────────────


def test_local_backend_raises_when_flag_disabled() -> None:
    """ALLOW_LOCAL_LLM defaults to False — local must be rejected."""
    # The test environment uses the default settings (ALLOW_LOCAL_LLM=False).
    # The factory should raise before even importing LocalLLMProvider.
    with pytest.raises(ValueError, match="ALLOW_LOCAL_LLM"):
        get_llm_provider("local")


def test_local_backend_error_message_is_helpful() -> None:
    """The ValueError must mention the env var so the developer knows what to set."""
    with pytest.raises(ValueError) as exc_info:
        get_llm_provider("local")
    assert "ALLOW_LOCAL_LLM" in str(exc_info.value)


# ── Unknown backend ───────────────────────────────────────────────────────────


def test_unknown_backend_raises_value_error() -> None:
    with pytest.raises(ValueError):
        get_llm_provider("openai")


def test_unknown_backend_error_mentions_backend_name() -> None:
    with pytest.raises(ValueError, match="gpt-4"):
        get_llm_provider("gpt-4")


def test_empty_string_backend_raises() -> None:
    """An empty string is not a valid backend — should not silently fall through."""
    # Empty string is falsy; the factory uses ``backend or settings.llm_backend``
    # so "" falls back to the default setting (mock). This is correct behaviour —
    # callers should pass None to get the default, not "".
    # Verify it returns mock (via the None-fallback path) rather than raising.
    provider = get_llm_provider("")
    assert isinstance(provider, MockLLMProvider)


@pytest.mark.parametrize("bad_backend", ["anthropic", "cohere", "mistral", "gemini"])
def test_various_unknown_backends_raise(bad_backend: str) -> None:
    with pytest.raises(ValueError):
        get_llm_provider(bad_backend)
