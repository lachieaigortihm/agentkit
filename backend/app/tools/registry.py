"""Tool registry: the 10 canonical mock tools for AgentKit.

Each ToolDef describes name, purpose, retrieval tokens, and safety flags.
The runtime and retriever consume this list — add new tools here first.
"""

from app.tools.schemas import ToolDef

TOOLS: list[ToolDef] = [
    ToolDef(
        name="search_docs",
        description="Full-text search across the internal document store. Returns doc IDs.",
        tokens=["search", "docs", "document", "find", "lookup", "query", "report"],
        idempotent=True,
        parallel_safe=True,
    ),
    ToolDef(
        name="fetch_doc",
        description="Retrieve the full content of a document by its ID.",
        tokens=["fetch", "doc", "document", "get", "retrieve", "content", "read"],
        idempotent=True,
        parallel_safe=True,
    ),
    ToolDef(
        name="send_email",
        description=(
            "Send an email to a recipient. Requires an idempotency_key to prevent duplicate sends."
        ),
        tokens=["send", "email", "mail", "message", "notify", "contact", "alice"],
        idempotent=False,
        parallel_safe=False,
    ),
    ToolDef(
        name="create_calendar_event",
        description="Create a calendar event for one or more attendees.",
        tokens=["create", "calendar", "event", "schedule", "meeting", "booking", "invite"],
        idempotent=False,
        parallel_safe=False,
    ),
    ToolDef(
        name="query_sql",
        description="Run a read-only SQL SELECT query against the analytics database.",
        tokens=["query", "sql", "database", "db", "analytics", "data", "select", "rows"],
        idempotent=True,
        parallel_safe=True,
    ),
    ToolDef(
        name="summarise_text",
        description="Summarise a block of text. Returns a concise bullet-point summary.",
        tokens=["summarise", "summarize", "summary", "text", "condense", "brief", "report"],
        idempotent=True,
        parallel_safe=True,
    ),
    ToolDef(
        name="translate",
        description="Translate text from one language to another.",
        tokens=["translate", "translation", "language", "french", "spanish", "german", "locale"],
        idempotent=True,
        parallel_safe=True,
    ),
    ToolDef(
        name="fetch_weather",
        description="Fetch current weather conditions for a given city.",
        tokens=["weather", "temperature", "forecast", "climate", "city", "conditions", "fetch"],
        idempotent=True,
        parallel_safe=True,
    ),
    ToolDef(
        name="lookup_contact",
        description="Look up a person's contact details by name.",
        tokens=["lookup", "contact", "person", "email", "name", "address", "find", "alice"],
        idempotent=True,
        parallel_safe=True,
    ),
    ToolDef(
        name="web_search",
        description="Search the public web for recent information.",
        tokens=["web", "search", "internet", "google", "online", "price", "stock", "current"],
        idempotent=True,
        parallel_safe=True,
    ),
]

# Fast name → ToolDef lookup used by the runtime.
TOOL_BY_NAME: dict[str, ToolDef] = {t.name: t for t in TOOLS}
