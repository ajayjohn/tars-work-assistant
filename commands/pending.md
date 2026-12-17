---
description: Everything waiting on you (questions, confirmations, task proposals, discussion points), answered in one reply
argument-hint: "[review]"
---

# /pending

## Protocol
Skill: `core` (owner queue).

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Read `${CLAUDE_PLUGIN_ROOT}/skills/core/references/pending.md` with the Read tool and follow it.

Default: list everything open, numbered, and take the owner's answers in one reply.
`review` (the `owner-review` scheduled job): write the day's pending note and ask nothing.
