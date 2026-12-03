---
description: Strategic analysis, stress tests, pressure tests, the room, forge, reviews, or discovery
argument-hint: "[topic or question to analyze]"
---

# /think

## Protocol
Skill: `think`.

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Read `${CLAUDE_PLUGIN_ROOT}/skills/think/SKILL.md` with the Read tool and follow it.

Modes: strategic analysis (default), validation, forge, refine (pressure test), room, review, deep, discovery.
Signal-based: "analyze" → strategic, "stress test" → validation, "forge" → forge, "pressure test"/"refine" → refine, "council"/"room" → room, "review this" → review, "deep dive" → deep, "discovery" → no-solution mode.
