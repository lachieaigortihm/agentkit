# AI-Assist Log

## Purpose

The assignment asks for transparency if AI coding tools are used.

Use this document to record how Claude Code, Cursor, Copilot, ChatGPT or other tools were used.

## Tools used

| Tool | Model/version | Purpose |
|---|---|---|
| Claude Code CLI | TBD | Implementation assistance |
| ChatGPT | GPT-5.5 Thinking | Architecture planning and Claude Code build documents |

## Custom project instructions

Include or reference:

- `CLAUDE.md`
- `.claude/settings.json`
- `.claude/skills/*/SKILL.md`
- any custom agents under `.claude/agents/`

## Prompt log

Add entries as work progresses.

### Entry template

```md
## YYYY-MM-DD HH:MM — Phase name

### Prompt

Paste the exact prompt or a close summary.

### Claude output summary

Summarise what Claude produced.

### Human review / steering

What did I accept, reject, correct or ask Claude to change?

### Files changed

- file path
- file path

### Tests/checks run

```bash
pytest
ruff check .
mypy app
```

### Notes

Anything important for the reviewer.
```

## Example entry

```md
## 2026-05-04 10:30 — Phase 1 backend API skeleton

### Prompt

Proceed with Phase 1 backend only. Implement FastAPI app, SQLite persistence, Run/Step models, repository and required run API endpoints according to docs/API_CONTRACT.md.

### Claude output summary

Created backend project structure, SQLAlchemy models, repository layer and run routes.

### Human review / steering

Asked Claude to simplify the repository and avoid adding Docker. Verified API response shape against docs/API_CONTRACT.md.

### Files changed

- backend/app/main.py
- backend/app/db/models.py
- backend/app/db/repository.py
- backend/app/api/routes_runs.py
- backend/app/api/serializers.py

### Tests/checks run

```bash
pytest
ruff check .
mypy app
```

### Notes

Initial type check required adding explicit return types to repository methods.
```

## Ownership statement

Before submission, complete this section.

```text
I used AI coding assistance for scaffolding, implementation drafts and test scaffolding. I reviewed and edited the generated code before committing. I am responsible for the final submitted code and known gaps listed in the README.
```
