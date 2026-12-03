---
description: Inbox processing, calendar/task sync, archive sweep, and scheduled housekeeping for the TARS workspace
argument-hint: "[sweep | inbox | gaps | sync | archive | weekly | worktrees | consolidate | migrate-memory | --comprehensive]"
---

# /maintain

## Protocol
Skill: `maintain`.

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Read `${CLAUDE_PLUGIN_ROOT}/skills/maintain/SKILL.md` with the Read tool and follow it.

Modes: sweep (collect new mail, messages, recordings, sessions and inbox files; unattended-safe), inbox (process `inbox/pending/` now, with one review), gaps, sync, archive, weekly (the weekly review queue), worktrees, consolidate (merge notes about one subject), migrate-memory (fold dated update blocks into the fixed templates), or the default "run maintenance" (archive, then calendar gaps and task drift, then the inbox count). Hygiene checks (broken links, orphans, schema violations) belong to `/lint`.
