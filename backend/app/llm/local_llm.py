"""Optional local LLM provider — developer mode only.

Routes through a locally-running OpenAI-compatible server (e.g. llama.cpp,
llama-cpp-python) using the standard ``/v1/chat/completions`` endpoint.

This provider is NOT used in any automated tests and is NOT the default.
Enable it with::

    LLM_BACKEND=local
    ALLOW_LOCAL_LLM=true
    LOCAL_LLM_BASE_URL=http://localhost:8080/v1
    LOCAL_LLM_MODEL=qwen3.5-9b-q6_k

All output is still validated and passed through the same guardrails and
tool runtime as the mock provider.  The local model never executes tools.
"""

import json
import logging
from typing import Any

import httpx

from app.llm.base import FinalResponse, LLMContext, LLMProvider, LLMResponse, ToolCallResponse

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are an agent planner inside a controlled runtime.\n"
    "Return only valid JSON — no markdown, no prose outside JSON.\n"
    "You may return exactly one of:\n"
    "  1. {\"type\": \"tool_call\", \"tool\": \"<name>\", \"args\": {...}, \"cost\": 0.001}\n"
    "  2. {\"type\": \"final\", \"content\": \"<answer>\", \"cost\": 0.001}\n"
    "You cannot execute tools. You can only request a tool call.\n"
    "Only use tools listed in the candidate_tools field of the user message."
)

# Flat cost estimate per local call (no token-based billing).
_LOCAL_CALL_COST: float = 0.0


class LocalLLMProvider(LLMProvider):
    """Calls a local OpenAI-compatible server.

    Args:
        base_url: Base URL of the local server, e.g. ``http://localhost:8080/v1``.
        model:    Model name to pass in the request, e.g. ``qwen3.5-9b-q6_k``.
        timeout:  Per-request HTTP timeout in seconds.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout: float = 30.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout

    async def call(self, context: LLMContext) -> LLMResponse:
        user_message = self._build_user_message(context)
        raw = await self._http_call(user_message)
        return self._parse(raw)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _build_user_message(self, context: LLMContext) -> str:
        parts: list[str] = [f"Goal: {context.goal}"]
        if context.candidate_tools:
            parts.append(f"candidate_tools: {json.dumps(context.candidate_tools)}")
        if context.past_steps:
            steps_payload = [
                {
                    "step": s.step_number,
                    "type": s.step_type,
                    "tool": s.tool_name,
                    "args": s.args,
                    "result": s.result,
                }
                for s in context.past_steps
            ]
            parts.append(f"past_steps: {json.dumps(steps_payload)}")
        parts.append("Respond with exactly one JSON object.")
        return "\n".join(parts)

    async def _http_call(self, user_content: str) -> str:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.0,
            "max_tokens": 512,
        }
        url = f"{self._base_url}/chat/completions"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.post(url, json=payload)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                raise RuntimeError(
                    f"Local LLM HTTP error: {exc}"
                ) from exc
        data = response.json()
        return str(data["choices"][0]["message"]["content"])

    def _parse(self, raw: str) -> LLMResponse:
        """Parse the model's raw text output into an LLMResponse.

        Any malformed or unrecognised output becomes a RuntimeError which the
        state machine catches and converts to an ``INVALID_MODEL_RESPONSE``
        error step.
        """
        raw = raw.strip()

        # Strip accidental markdown fences.
        if raw.startswith("```"):
            lines = raw.splitlines()
            inner = [ln for ln in lines if not ln.startswith("```")]
            raw = "\n".join(inner).strip()

        try:
            obj: dict[str, Any] = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"Local model returned non-JSON: {raw[:200]!r}"
            ) from exc

        response_type = obj.get("type")

        if response_type == "tool_call":
            tool = obj.get("tool")
            args = obj.get("args", {})
            if not isinstance(tool, str) or not tool:
                raise RuntimeError(f"Local model tool_call missing 'tool': {obj}")
            if not isinstance(args, dict):
                raise RuntimeError(f"Local model tool_call 'args' not a dict: {obj}")
            return ToolCallResponse(
                tool_name=tool,
                args=args,
                cost=_LOCAL_CALL_COST,
            )

        if response_type == "final":
            content = obj.get("content", "")
            if not isinstance(content, str):
                raise RuntimeError(f"Local model final 'content' not a string: {obj}")
            return FinalResponse(content=content, cost=_LOCAL_CALL_COST)

        raise RuntimeError(
            f"Local model returned unknown type {response_type!r}: {obj}"
        )
