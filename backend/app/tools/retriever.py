"""BM25-lite tool retriever.

Returns the top-k most relevant ToolDefs for a given goal string without any
heavy dependencies. Name tokens get a 3x boost so "send_email" scores highly
for goals that mention "email".

BM25 parameters are fixed (k1=1.5, b=0.75) and the corpus is the tool list,
so IDF is pre-computed at import time.
"""

import math
import re

from app.tools.schemas import ToolDef

# BM25 hyper-parameters.
_K1: float = 1.5
_B: float = 0.75
_NAME_BOOST: float = 3.0  # multiplier applied to name-token matches


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _build_idf(tools: list[ToolDef]) -> dict[str, float]:
    """Compute IDF for every token across the tool corpus."""
    n = len(tools)
    df: dict[str, int] = {}
    for tool in tools:
        seen: set[str] = set()
        tokens = _tokenize(tool.description) + tool.tokens
        for tok in tokens:
            if tok not in seen:
                df[tok] = df.get(tok, 0) + 1
                seen.add(tok)
    idf: dict[str, float] = {}
    for tok, freq in df.items():
        idf[tok] = math.log((n - freq + 0.5) / (freq + 0.5) + 1)
    return idf


def retrieve_top_k(
    goal: str,
    tools: list[ToolDef],
    *,
    k: int = 5,
) -> list[ToolDef]:
    """Return the top-k ToolDefs ranked by BM25 relevance to *goal*.

    Args:
        goal:  The user's plain-language goal.
        tools: The candidate pool (typically the full registry).
        k:     Maximum results to return.
    """
    if not tools:
        return []

    query_tokens = _tokenize(goal)
    if not query_tokens:
        return tools[:k]

    idf = _build_idf(tools)

    # Average document length (tokens in description + tokens list).
    avg_dl = sum(len(_tokenize(t.description)) + len(t.tokens) for t in tools) / len(tools)

    scores: list[tuple[float, ToolDef]] = []
    for tool in tools:
        name_tokens = set(tool.tokens)
        desc_tokens = _tokenize(tool.description) + tool.tokens
        dl = len(desc_tokens)

        # Build term-frequency map.
        tf_map: dict[str, int] = {}
        for tok in desc_tokens:
            tf_map[tok] = tf_map.get(tok, 0) + 1

        score: float = 0.0
        for qt in query_tokens:
            tf = tf_map.get(qt, 0)
            if tf == 0:
                continue
            boost = _NAME_BOOST if qt in name_tokens else 1.0
            numerator = tf * (_K1 + 1)
            denominator = tf + _K1 * (1 - _B + _B * dl / avg_dl)
            score += boost * idf.get(qt, 0.0) * numerator / denominator

        scores.append((score, tool))

    scores.sort(key=lambda x: x[0], reverse=True)
    return [tool for _, tool in scores[:k] if _ > 0] or tools[:k]


# ── Convenience accessor ──────────────────────────────────────────────────────


def retrieve_tools_for_goal(
    goal: str,
    tools: list[ToolDef],
    *,
    k: int = 5,
) -> list[str]:
    """Return the top-k tool names for *goal*. Thin wrapper used by the state machine."""
    return [t.name for t in retrieve_top_k(goal, tools, k=k)]


