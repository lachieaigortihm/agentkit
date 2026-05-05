# Claude Code Skills Index

The Claude Code skills live in `.claude/skills/`.

Because `.claude` starts with a dot, many file managers hide it by default. In Linux, use:

```bash
ls -la
find .claude/skills -maxdepth 2 -type f -name 'SKILL.md' -print
```

Or inspect the zip directly:

```bash
unzip -l agentkit_claude_code_starter_pack_v3_skills.zip | grep '.claude/skills'
```

## Recommended skill usage order

| Stage | Skill | Purpose |
|---|---|---|
| 0 | `api-contract-guardian` | Define or protect the backend/frontend contract before coding. |
| 1 | `backend-core-coder` | Build backend modules in controlled vertical slices. |
| 2 | `backend-phase-builder` | Broader backend phase workflow with tests and quality gates. |
| 3 | `local-llm-provider-builder` | Add optional local Qwen/OpenAI-compatible provider behind config. |
| 4 | `frontend-ui-coder` | Build the Vite React UI against the API contract. |
| 5 | `frontend-mvp-builder` | Validate the frontend meets assignment UI requirements. |
| 6 | `test-hardening` | Strengthen behaviour tests for guards, retries, persistence and HITL. |
| 7 | `code-reviewer` | Review code quality, architecture drift and assignment risk. |
| 8 | `architecture-review` | Review deterministic state-machine architecture. |
| 9 | `commit-checker` | Check final diff, quality gates and commit readiness. |
| 10 | `readme-writer` | Prepare the README, known gaps, AI-assist log and walkthrough. |

## How to invoke in Claude Code

Use the skill directly in the prompt, for example:

```text
Use /backend-core-coder to implement Phase 1 only.
```

```text
Use /frontend-ui-coder to build the required single-page frontend against docs/API_CONTRACT.md.
```

```text
Use /code-reviewer to review the current diff. Do not edit files; produce findings first.
```

## Core rule

Skills support the build process, but they do not change the architecture rule:

> Mock mode is the submitted deterministic path. Optional local Qwen mode is developer-only. The runtime, not the model, owns control flow.
