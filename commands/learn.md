---
description: Extract durable memory from conversations or wisdom from learning content
argument-hint: "[paste content or describe what to remember | patterns | calibrate]"
---

# /learn

## Protocol
Skill: `learn`.

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Read `${CLAUDE_PLUGIN_ROOT}/skills/learn/SKILL.md` with the Read tool and follow it.

Modes: memory (default; "remember this" and other durable facts, saved to the workspace's `memory/`), wisdom (articles, podcasts, books, videos), patterns (review user-model and workflow proposals), calibrate (build the user model and working agreement).
