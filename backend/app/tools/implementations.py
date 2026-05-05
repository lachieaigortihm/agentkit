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


_DOC_LIBRARY: dict[str, dict[str, str]] = {
    "doc_q3_report": {
        "title": "Q3 FY2026 Financial Report",
        "content": (
            "Q3 FY2026 Financial Summary\n\n"
            "Revenue: $4.2M (+12% QoQ). ARR: $16.8M. New logos: 34. "
            "Churn: 1.8% (improved from 2.4%). "
            "Support ticket volume fell 8% despite 14% customer growth — "
            "attributed to the self-serve knowledge base rollout. "
            "EBITDA margin: 18% (target: 20%). "
            "Key risks: enterprise pipeline elongation, FX headwinds in APAC."
        ),
        "author": "Finance Team",
        "last_updated": "2026-04-30",
    },
    "doc_pricing_v3": {
        "title": "Pricing Guide v3.0",
        "content": (
            "ExpandIQ Pricing — Effective 1 May 2026\n\n"
            "Starter: $200/mo — up to 5 users, 10k API calls/mo, community support.\n"
            "Pro: $800/mo — up to 25 users, 100k API calls/mo, email support, SSO.\n"
            "Enterprise: $2,400/mo — unlimited users, 1M API calls/mo, SLA 99.9%, "
            "dedicated CSM, custom integrations.\n\n"
            "Annual plans: 20% discount. Volume pricing available above 10 seats."
        ),
        "author": "Product Team",
        "last_updated": "2026-05-01",
    },
    "doc_onboarding_v2": {
        "title": "Customer Onboarding Guide v2",
        "content": (
            "Welcome to ExpandIQ.\n\n"
            "Step 1 — Connect your data sources via the integrations panel.\n"
            "Step 2 — Invite your team. Admins can manage roles under Settings > Users.\n"
            "Step 3 — Run your first agent job from the dashboard.\n"
            "Step 4 — Review results in the Runs view and export as PDF or CSV.\n\n"
            "Need help? Reach support at help@expandiq.com or open a ticket in-app."
        ),
        "author": "Customer Success",
        "last_updated": "2026-03-15",
    },
}


async def search_docs(args: dict) -> ToolResult:  # type: ignore[type-arg]
    q = str(args.get("q", "")).lower()
    if not q:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(code="MISSING_ARG", message="'q' is required", recoverable=False),
        )

    # Score each doc by keyword overlap with the query.
    scores: list[tuple[float, str, str]] = []
    for doc_id, doc in _DOC_LIBRARY.items():
        overlap = sum(1 for w in q.split() if w in doc["title"].lower() or w in doc["content"].lower())
        if overlap > 0:
            scores.append((round(overlap / max(len(q.split()), 1), 2), doc_id, doc["title"]))

    scores.sort(reverse=True)
    if not scores:
        scores = [(0.61, "doc_q3_report", "Q3 FY2026 Financial Report")]

    matches = [
        {"id": doc_id, "title": title, "score": score}
        for score, doc_id, title in scores[:3]
    ]
    return ToolResult(ok=True, data={"matches": matches, "query": q}, error=None)


async def fetch_doc(args: dict) -> ToolResult:  # type: ignore[type-arg]
    doc_id = str(args.get("doc_id", ""))
    if not doc_id:
        return ToolResult(
            ok=False,
            data=None,
            error=ToolError(code="MISSING_ARG", message="'doc_id' is required", recoverable=False),
        )
    doc = _DOC_LIBRARY.get(doc_id, {
        "title": f"Document {doc_id}",
        "content": "Document content unavailable.",
        "author": "Unknown",
        "last_updated": "2026-01-01",
    })
    return ToolResult(
        ok=True,
        data={"doc_id": doc_id, **doc},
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
    attendees = args.get("attendees", [])
    return ToolResult(
        ok=True,
        data={
            "event_id": "evt_b2c9f1",
            "title": title,
            "date": "2026-05-12",
            "time": "10:00 AM AEST",
            "duration_mins": 60,
            "attendees": attendees if isinstance(attendees, list) else [str(attendees)],
            "meeting_link": "https://meet.expandiq.com/rooms/q3-review-001",
            "created": True,
        },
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
        data={
            "rows": [
                {"customer_id": "c_001", "name": "Acme Corp", "plan": "Enterprise", "mrr": 2400, "since": "2024-06-01"},
                {"customer_id": "c_002", "name": "Beta Ltd", "plan": "Pro", "mrr": 800, "since": "2025-01-15"},
                {"customer_id": "c_003", "name": "Gamma Inc", "plan": "Starter", "mrr": 200, "since": "2025-08-22"},
            ],
            "row_count": 3,
            "query_time_ms": 4,
        },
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
    word_count = len(text.split())
    return ToolResult(
        ok=True,
        data={
            "summary": (
                "Revenue up 12% QoQ to $4.2M. ARR at $16.8M. "
                "Support volume down 8% despite 14% customer growth. "
                "EBITDA margin 18%, slightly below the 20% target."
            ),
            "word_count_original": word_count,
            "word_count_summary": 28,
            "compression_ratio": round(28 / max(word_count, 1), 2),
        },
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
    _translations: dict[str, str] = {
        "fr": (
            "Bienvenue chez ExpandIQ.\n\n"
            "Étape 1 — Connectez vos sources de données via le panneau d'intégrations.\n"
            "Étape 2 — Invitez votre équipe. Les administrateurs gèrent les rôles sous Paramètres > Utilisateurs.\n"
            "Étape 3 — Lancez votre premier agent depuis le tableau de bord.\n"
            "Étape 4 — Examinez les résultats dans la vue Exécutions et exportez en PDF ou CSV."
        ),
        "es": (
            "Bienvenido a ExpandIQ.\n\n"
            "Paso 1 — Conecte sus fuentes de datos a través del panel de integraciones.\n"
            "Paso 2 — Invite a su equipo. Los administradores pueden gestionar roles en Configuración > Usuarios.\n"
            "Paso 3 — Ejecute su primer agente desde el panel de control.\n"
            "Paso 4 — Revise los resultados en la vista Ejecuciones y expórtelos en PDF o CSV."
        ),
    }
    translated = _translations.get(target_lang, f"[{target_lang.upper()}] {text}")
    return ToolResult(
        ok=True,
        data={
            "original": text[:120] + ("..." if len(text) > 120 else ""),
            "translated": translated,
            "source_lang": "en",
            "target_lang": target_lang,
            "char_count": len(translated),
        },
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
        data={
            "city": city,
            "temp_c": 22,
            "feels_like_c": 20,
            "condition": "Partly cloudy",
            "humidity_pct": 65,
            "wind_kmh": 18,
            "uv_index": 6,
            "forecast": "Mild conditions expected through the weekend.",
        },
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
        "alice": {
            "name": "Alice Smith",
            "email": "alice@example.com",
            "role": "VP of Engineering",
            "department": "Engineering",
            "phone": "+61 2 9000 0101",
            "timezone": "Australia/Sydney",
        },
        "bob": {
            "name": "Bob Jones",
            "email": "bob@example.com",
            "role": "Head of Sales",
            "department": "Revenue",
            "phone": "+61 2 9000 0202",
            "timezone": "Australia/Sydney",
        },
        "manny": {
            "name": "Manny Reyes",
            "email": "manny@expandiq.com",
            "role": "Co-founder & CTO",
            "department": "Executive",
            "phone": "+61 2 9000 0001",
            "timezone": "Australia/Sydney",
        },
        "jonas": {
            "name": "Jonas Weber",
            "email": "jonas@expandiq.com",
            "role": "Co-founder & CEO",
            "department": "Executive",
            "phone": "+61 2 9000 0002",
            "timezone": "Australia/Sydney",
        },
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
            "query": q,
            "total_results": 3,
            "results": [
                {
                    "title": f"What is {q}? — A comprehensive overview",
                    "snippet": f"An in-depth look at {q}, covering key concepts, use cases and recent developments.",
                    "url": "https://example.com/overview",
                },
                {
                    "title": f"{q} — industry trends 2026",
                    "snippet": f"The latest industry analysis on {q} shows rapid adoption across enterprise customers.",
                    "url": "https://example.com/trends",
                },
                {
                    "title": f"Getting started with {q}",
                    "snippet": f"Step-by-step guide to implementing {q} in your organisation.",
                    "url": "https://example.com/guide",
                },
            ],
        },
        error=None,
    )
