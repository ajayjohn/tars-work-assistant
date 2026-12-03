---
description: Vault hygiene — broken links, orphans, schema and key drift, unconfirmed notes, contradictions, framework state drift
argument-hint: "[--focus links | orphans | schema | knowledge | stale | contradictions | framework] [--actions [wikilinks | patterns | curator]]"
---

# /lint

## Protocol
Skill: `lint`.

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Read `${CLAUDE_PLUGIN_ROOT}/skills/lint/SKILL.md` with the Read tool and follow it.

The third TARS operation alongside `ingest` and `query`. Applies safe repairs at once and offers every other deterministic fix in one numbered review (unattended runs hold them instead). Runs on a schedule when the `schedule` setting has a `lint` job.
