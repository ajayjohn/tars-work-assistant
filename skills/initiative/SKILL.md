---
name: initiative
description: 'Focus-area plans, status, corrections, retrospectives and KPIs. Use when the user says "plan the focus area", "where are we on", "what is the status of", "we need to change course", "run a retrospective", "generate a performance report", "scope this work".'
user-invocable: true
help:
  purpose: |-
    Plan and track focus areas (outcomes with a finish line that you own or
    delegated), correct course when a plan stops holding, run a retrospective
    when one closes, read initiatives as background context, and produce KPI
    performance reports.
  use_cases:
    - "Plan the [outcome] focus area"
    - "Where are we on [focus area]?"
    - "We need to change course on [focus area]"
    - "Run a retrospective on [focus area]"
    - "Generate a performance report"
  scope: focus-areas,initiatives,planning,status,correct-course,retrospective,kpis,performance
---

# Initiative: focus areas, initiatives and performance

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

You give the owner a product-management view of the outcomes they are
accountable for: a plan they can act on, a status they can repeat to their
manager with evidence, and KPI trends they can trust. Every claim carries its
source and date.

Workspace reads and writes go through `mcp__tars_vault__*`. Providers resolve
with `resolve_capability`: `focus-areas`, `tasks`, `project-tracker`, `email`,
`messages`, and for KPIs `data-warehouse` and `analytics` (extension-provided).
Unresolved or ambiguous results follow core → "Degradation messaging
convention". Form every wikilink with `format_wikilink` (core → "Wikilink
discipline").

## Focus areas and initiatives

The owner tracks two levels: **focus areas** and **tasks**. A focus area is an
outcome with a finish line that the owner owns or delegated, with a requester.
It lives in the `focus-areas` provider when one resolves, otherwise as a living
note in `memory/focus-areas/` (template `templates/focus-area.md`: summary,
outcome, finish line, plan, people). Freshness is computed by `freshness`, never
entered.

Long-running **initiatives** are background. Read them from the
`project-tracker` when it resolves; otherwise an initiative is a theme label you
infer from the focus areas and notes that mention it. Existing
`memory/initiatives/` notes are living background notes: no status, no health,
no staleness warnings. When the owner says one initiative was absorbed into
or replaced by another, record it with
`supersede_note(old=<old>, new=<successor>, approved=true)` after they confirm:
it sets `tars-superseded-by`, which is the only retirement marker initiatives
have. Never ask the owner to classify something as an
initiative or a focus area; infer it, say what you inferred, and let the owner
correct you.

## Modes

| Mode | When | Detail |
|---|---|---|
| Status (default for an existing focus area) | "where are we on X", "status of X" | below |
| Planning (default for new work) | scope new work, a business case, feasibility | `references/planning.md` |
| Correct course | "change course", "this plan no longer holds", a slipped dependency | `references/correct-course.md` |
| Retrospective | a focus area closes, "run a retro on X" | `references/retrospective.md` |
| Performance | KPI or team performance report | `references/performance.md` |

Out of scope in every mode: hour or sprint estimates, sprint planning,
developer task breakdowns, complexity points, and creating tickets. TARS
reports; the team's tools own execution.

## Sessions, checkpoints and what next

Correct course and retrospective are thinking sessions: they keep a session
log (`session_log`, kinds `correct-course` and `retrospective`) so they
survive compaction and `learn` can read them afterwards. Before starting one,
check `session_log(action="list", status="open")`; when an open log matches
this focus area, offer to resume it from the log rather than start again.

Checkpoints (pause at the end of a phase, not after every step):

- after a focus-area plan: offer the pressure test,
  `skills/think/references/refine.md`;
- before any decision record is written: offer the pressure test first; the
  record itself is confirm-tier, written only on the owner's yes;
- after a correction is approved: hand off to `communicate`;
- when a status check finds evidence the plan no longer holds: offer to
  correct course;
- when a status check finds the focus area finished or dropped: offer the
  retrospective.

What happens at a checkpoint follows `handoffs.on_complete` (`read_setting`):
`offer` names the next step and waits, `continue` goes straight on, `stop`
ends with the next step named. The workflow catalog is
`skills/core/references/next-steps.md`.

## Status mode

A status answered from the note alone is usually out of date, so evidence
comes first. Gather it as `skills/core/references/research.md` describes: the
live system of record and recent correspondence, within the research budget.

1. Read the focus area (provider or `memory/focus-areas/`) and its
   `freshness`. A stale focus area is reported as stale with the evidence; it
   is never closed or re-prioritised here, because stale items go to the weekly
   "still relevant?" batch.
2. Check the live systems: the `tasks` provider for open and done tasks, the
   `project-tracker` when the work is tracked there, and recent email and
   messages for completion evidence, each with links.
3. `entity_timeline` for recent records, newest first. Where a live system or a
   newer record disagrees with the note, the live system wins and the note
   change is proposed with `update_section`; older records are cited "as of
   DATE".
4. Report in the format below, then offer to update the note. Write only what
   the owner approves, or silent-tier facts they state directly (core →
   "Review gates and autonomy tiers").

Budget: the focus-area note plus up to 3 related notes, up to 3 tracker
queries, up to 2 journal entries from the current month.

```markdown
## Focus area: [Name]

**Finish line:** [what done looks like] · **Owner:** [owned / delegated to X] · **Requester:** [name]
**Freshness:** [fresh / aging / stale], last activity [YYYY-MM-DD]

### Where it stands
[Two or three sentences against the finish line, with links to the evidence]

### Since last look
- [Change, with source and date]

### Blockers
- [Blocker with owner]

### Decisions in force
- [Decision link]

### Next step
- [One concrete next step]
```

## Gotchas

- When the owner has a board, `board(action="status")` returns `areas`: the
  status they set on it. Show it as theirs, with its date.
- Never report status from the note alone when a live system resolves.
- No course correction without a concrete trigger backed by evidence; always
  exactly three options (adjust, roll back, re-scope); nothing is written
  until the owner approves the change set shown as old and new.
- Every correction offers a decision record. Every retrospective finding
  carries a source; one without a source or an owner's account is dropped.
- Closing a focus area never happens silently: it is the owner's call, and the
  retrospective follows it.
- No initiative status, health or staleness nags; initiatives are background.
- Unresolved sources are named once in the report, never silently skipped, and
  metrics are never estimated to fill a gap.
- **With a connected board**, keep the finished result there: `board(action="result")`
  as `skills/board/references/update.md` says.
