---
description: Your day board, one private page with your day, people, work and what TARS is doing
argument-hint: "[setup | refresh | update | disconnect, optional]"
---

# /board

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

## Protocol

Read `${CLAUDE_PLUGIN_ROOT}/skills/board/SKILL.md` with the Read tool and follow it.

Slash commands are optional. The same flow can be invoked with: "open my board", "set up my board", "refresh my board", "rebuild my board" or "apply my board taps".
