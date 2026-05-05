============================================================
PROMPTS DIRECTORY — AgentKit Take-Home Assignment
============================================================

This directory contains the full AI-assist prompt history for the project,
as required by the assignment brief (section 08 and 09).

FILES
-----

  annotated-process-summary.txt
    Full development workflow annotated by activity type:
    [ARCH], [REVIEW], [ITERATE], [STEER], [BUILD], [QC], [META].
    Maps every major prompt to the stage it belongs to and the
    human judgment behind it. Start here for the clearest picture
    of the overall process.

  claude-code-prompts.txt
    Complete prompt-by-prompt log of all Claude Code CLI sessions
    (Sessions 1-9, Phases 1-8 plus post-submission improvements).
    Includes: exact or near-exact prompts, Claude output summaries,
    human steering decisions, and files changed per session.

  chatgpt-prompts.txt
    ChatGPT (GPT o3 thinking) conversations used for architecture
    planning and generation of the Claude Code briefing documents
    before implementation began.

  gemini-prompts.txt
    Google Gemini conversations used during the planning phase.
    Covers: architecture alignment check, gap analysis, HITL
    design iteration, and Claude Code skill coaching.

TOOLS USED
----------

  Phase           Tool              Purpose
  -------         ----              -------
  Planning        ChatGPT GPT o3    Architecture design, briefing docs
  Planning        Gemini            [describe use]
  Phases 1-9      Claude Code CLI   Full implementation (Sonnet 4.6)

CUSTOM AGENT CONFIGURATION
---------------------------

  CLAUDE.md — project instructions committed to the repo root.
  Contains: core principles, non-negotiables, required scope,
  implementation process, quality gates and build priority order.

  .claude/settings.local.json — local permission allowlist
  (gitignored as it is machine-specific).

============================================================
