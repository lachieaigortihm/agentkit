# AgentKit Claude Code Starter Pack

This starter pack contains Claude Code project instructions, architecture documents, API contract, build plan, skills, settings and review helpers for the AgentKit take-home assignment.

## Files included

```text
CLAUDE.md
AGENTKIT_CLAUDE_CODE_BRIEF.md
CLAUDE_CODE_BACKEND_ARCHITECTURE.md
README_STARTER.md

docs/
  API_CONTRACT.md
  BUILD_PLAN.md
  DECISIONS.md
  AI_ASSIST_LOG.md
  FRONTEND_IMPLEMENTATION.md
  CLAUDE_CODE_PROMPTS.md

.claude/
  settings.json
  skills/
    backend-phase-builder/SKILL.md
    api-contract-guardian/SKILL.md
    architecture-review/SKILL.md
    test-hardening/SKILL.md
    frontend-mvp-builder/SKILL.md
    readme-writer/SKILL.md
    local-llm-provider-builder/SKILL.md
  agents/
    assignment-compliance-reviewer.md
```

## How to use

1. Copy these files into the root of the project repo.
2. Start Claude Code CLI from that root.
3. Begin with the first prompt in `docs/CLAUDE_CODE_PROMPTS.md`.
4. Build phase-by-phase from `docs/BUILD_PLAN.md`.
5. Keep `docs/API_CONTRACT.md` aligned with backend and frontend code.
6. Keep `docs/AI_ASSIST_LOG.md` updated as you work.

## Recommended first Claude Code prompt

```text
Read CLAUDE.md, AGENTKIT_CLAUDE_CODE_BRIEF.md, CLAUDE_CODE_BACKEND_ARCHITECTURE.md, docs/API_CONTRACT.md and docs/BUILD_PLAN.md.

Do not write code yet.

Produce:
1. A concise implementation plan.
2. Proposed backend and frontend file structure.
3. Any contradictions or ambiguity in the spec.
4. The smallest MVP slice that satisfies the required backend scope.
5. The tests you will create for the first slice.
```

## Important

Do not ask Claude Code to build the whole project in one giant prompt. Use the phase plan and skills.


## Optional local LLM developer mode

The default and submitted path remains the deterministic mock LLM.

This pack now includes optional local LLM developer-mode guidance for testing against a local OpenAI-compatible server, such as a Qwen GGUF model served locally. This is useful for experimentation after the deterministic mock runtime is working, but it should not replace the mock path in tests or the main reviewer walkthrough.

Relevant files:

```text
docs/LOCAL_LLM_DEVELOPER_MODE.md
.claude/skills/local-llm-provider-builder/SKILL.md
```

Recommended positioning:

```text
Mock mode proves the assignment requirements.
Local mode tests whether the same runtime safely handles real model messiness.
```
