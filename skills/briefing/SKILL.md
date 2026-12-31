---
name: briefing
description: Daily and weekly briefings from prepared drafts. Use when the user says "daily briefing", "what should I focus on", "what's my day look like", "weekly briefing", "plan my week", "catch me up", "what did I miss", "prepare my briefing".
triggers: ["daily briefing", "what should I focus on", "what's my day look like", "weekly briefing", "plan my week", "catch me up", "what did I miss", "prepare my briefing"]
user-invocable: true
help:
  purpose: |-
    Prepare the user for the day or week, or reorient them after time away,
    by combining schedule, tasks, focus areas, proposals, memory, inbox and
    sweep signals into one short briefing the owner corrects and confirms.
  use_cases:
    - "What should I focus on today?"
    - "Brief me for the week."
    - "Catch me up."
    - "What did I miss?"
  scope: briefing,calendar,tasks,planning,catch-up,drift
---

# Briefing

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

A briefing tells the owner, in one screen, what matters today or this week
and why, grounded only in what the workspace and connected systems show. The
owner reads it, corrects it, and leaves with a plan they agreed to.

## Prepare and converse

Every briefing is prepared, then conversed (`references/interactive.md`).

- **Prepare** is the unattended variant: gather, rank, write the draft record
  (`tars-briefing-status: draft`), ask nothing, follow core → "Unattended
  runs". A scheduled `prepare` run stops after the draft.
- **Converse** is the attended variant: three passes with the owner, one
  question each (the read, corrections and proposals, the plan). Nothing is
  promoted, dismissed or confirmed without a reply.

"Brief me" in a session runs both halves, starting from today's draft when
one exists. Weekly adds proposal triage, the "still relevant?" batch and the
understanding check.

## Posture

Infer the posture from the request and workspace state; no user-facing
flags. Read `context_gaps` and `workspace_map` first.

| Posture | Signal | Reference |
|---|---|---|
| Daily (default) | today, focus, morning, ambiguous requests | `references/daily.md` |
| Weekly | the request mentions the week or planning | `references/weekly.md` |
| Re-entry | "catch me up", "what did I miss", or last session 14+ days ago | `references/adaptive.md` |
| Sparse context | calendar or tasks exist, recent journal and intake are thin | `references/adaptive.md` |
| Drift-aware | overdue tasks, inbox backlog, held sweep items, stale index | `references/adaptive.md` |

Blend postures when needed; keep the output short. After 5 PM local time
(`timezone` setting), a daily briefing is for tomorrow. When
`resolve_capability(capability="availability")` resolves, the owner's away
periods shape every posture: follow `references/away.md`.

Subagents are for independent read-heavy gathering only; their briefs are in
`references/gather.md`. The main agent synthesises, asks, and saves.

## Gotchas

- **Status needs evidence.** Before a briefing reports anything as stale or
  asks the owner about its status, check the live system of record and recent
  correspondence first, per `skills/core/references/research.md`.
- **Sources disagree**: follow core → "Knowledge model". Live systems and the
  living note win; older records are cited "as of DATE", never as current fact.
- **Freshness is computed** (`freshness`), never guessed from dates in notes.
  Only fresh and aging items reach a daily list; stale ones wait for the
  weekly "still relevant?" batch. Nothing is closed automatically: an item
  leaves only on the owner's word.
- **Initiatives are background.** No initiative status, health, or staleness
  warnings, and never ask the owner to classify one. Focus areas and tasks are
  what the briefing ranks.
- **Counts are live.** Report workspace counts from `workspace_map` or
  `${CLAUDE_PLUGIN_ROOT}/scripts/sync.py --hydration`, never from
  `_system/maturity.yaml` (it drifts) and never as "Level N" labels.
- **Missing integrations are uncertainty, not failure.** One plain line per
  missing source, per core → "Degradation messaging convention"; keep going
  with workspace data. Never fabricate meetings, tasks, or people context.
- **Wikilinks** in the briefing body come from `format_wikilink`, per core →
  "Wikilink discipline"; hand-formed links are rejected.
- **What TARS cannot see**: ask, word and assume as
  `skills/core/references/context.md` says. No reply seen is not "no reply".
- **Dates** are absolute (`YYYY-MM-DD`) before any calendar query and in the
  output.
- **Scheduling** belongs to the `schedule` setting and `scheduled_jobs`. A
  briefing never checks, renews or re-registers scheduled jobs.

## Output

- Start with the bottom line, then the detail the posture calls for.
- Save daily and weekly briefings to `journal/` (paths and frontmatter in the
  posture reference). Re-entry orientation is shown inline and not saved.
- The `## Next useful thing` section is the only coaching slot: at most one
  high-leverage, low-effort ask, shown when context is sparse or stale. Respect
  the coaching settings in `_system/maturity.yaml` (`read_system_file`); omit
  the slot when coaching is off. While deferred setup is neither completed nor
  dismissed, the first eligible suggestion is "Continue setup with
  `/welcome --continue-setup` or say 'continue TARS setup'", at most once a
  day, and only when nothing more urgent (such as a missing calendar on a
  meeting-heavy day) needs the slot.
- No generic setup nags, no command catalogs.
- **With a connected board**, keep the finished result there: `board(action="result")`
  as `skills/board/references/update.md` says.

## References

- `references/interactive.md`: the prepare and converse halves
- `references/gather.md`: subagent briefs for calendar, tasks and memory
- `references/daily.md`: daily gather, shape and save
- `references/weekly.md`: weekly gather, batches, shape and save
- `references/adaptive.md`: re-entry, sparse context, drift, empty workspace
