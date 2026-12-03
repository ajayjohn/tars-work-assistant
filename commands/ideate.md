---
description: Ideation session with served techniques, distant-domain collision and one named convergence move (shortcut; most users reach this via /think discover)
argument-hint: "[quick | deep | deepen <slug> | review <slug> | <technique>] [topic or question]"
---

# /ideate

## Protocol
Skill: `ideate`.

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Read `${CLAUDE_PLUGIN_ROOT}/skills/ideate/SKILL.md` with the Read tool and follow it.

Collision modes: quick (idea target from `thinking.idea_targets.quick`), deep (`thinking.idea_targets.deep`), deepen (iterate from loved ideas in a prior session), review (show past ideas for a project).
Signal-based: "quick" → quick mode, "deep" → deep mode, "deepen [slug]" → deepen mode, "review [slug]" → review mode. Default is quick collision. A named technique or category runs that technique from the ideation catalog instead; an open session log on the same topic is offered for resume.
Note: most executives reach ideation naturally through `/think discover` → escalation. This command is a direct shortcut for returning users who know the workflow.
