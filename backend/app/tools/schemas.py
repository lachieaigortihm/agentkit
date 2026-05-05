"""Shared types for the tool system."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolError:
    code: str
    message: str
    recoverable: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "recoverable": self.recoverable,
        }


@dataclass
class ToolResult:
    ok: bool
    data: dict[str, Any] | None
    error: ToolError | None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "ok": self.ok,
            "data": self.data,
            "error": self.error.to_dict() if self.error else None,
        }
        if self.meta:
            d["meta"] = self.meta
        return d


@dataclass
class ToolDef:
    """Descriptor for a single registered tool."""

    name: str
    description: str
    # Tokens used for BM25 retrieval (auto-populated from name if empty).
    tokens: list[str] = field(default_factory=list)
    idempotent: bool = True
    parallel_safe: bool = True

    def __post_init__(self) -> None:
        if not self.tokens:
            # Default: split name on underscores so "send_email" → ["send", "email"].
            self.tokens = self.name.split("_")
