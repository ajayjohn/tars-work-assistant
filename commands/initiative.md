---
description: Plan a focus area, check where it stands, or generate performance reports
argument-hint: "[focus area name or 'performance report']"
---

# /initiative

## Protocol
Skill: `initiative`.

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Read `${CLAUDE_PLUGIN_ROOT}/skills/initiative/SKILL.md` with the Read tool and follow it.

Modes: planning (default for new), status (for existing), correct course (a plan no longer holds), retrospective (a focus area closes), performance (for KPI reports).
