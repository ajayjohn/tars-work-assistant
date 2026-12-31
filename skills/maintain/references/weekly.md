# Weekly Maintenance

The `weekly-maintenance` scheduled job (`/tars:maintain weekly`) or an
explicit request. It produces one review queue for the owner and applies
nothing. Usually unattended: follow core → "Unattended runs". Proposal
triage, the "still relevant?" batch and the understanding check belong to the
weekly briefing, not here.

Lint runs first, inside this job: follow the lint skill's unattended variant.
It skips itself when it already ran in the last 12 hours. A separate `lint`
job is no longer needed.

## Three groups

Every finding falls into exactly one group:

- **Run now** (silently, log only): read-only checks, content-free intake
  stubs, the deterministic repairs lint marks as the repair tier, run-record
  writes, and restoring settings the plugin itself raised (`settings_raised`
  in `sweep_state` status). The owning workflow does them; the review reports
  them as one summary line, never numbered.
- **Queue for the owner** (`[queue]`): anything that archives, merges,
  deletes, sends, changes an external system, or edits memory beyond the
  silent tier. Archive candidates carry a recommended default, so the owner
  can answer "yes" once.
- **Wait for a named event** (`[waiting]`): items that depend on a later run
  or a change. Name the event ("after the next morning sweep"), never
  "waiting on you".

The review shows only the second and third groups.

## Sections

Gather each section; a section with nothing to report keeps its heading with
"None", so the file shape stays predictable for lint.

1. **Telemetry rollup.** `telemetry_rollup(days=7, format="text")` (read-only,
   inside the helper, no shell needed). `scheduled runs` lists runs, minutes and
   tokens per job. When it is missing, say "no run records on this computer";
   never estimate tokens.
2. **Harness review.** Group `_system/backlog/issues/` by issue type and
   originating skill; anything seen three or more times in 14 days is "skill X
   is failing repeatedly". Add routing misses, stale aliases, skill cards over
   budget, contradictions between docs and implementation, and workspace state
   persisted but never retrieved. Ignore lint findings recorded by an older
   plugin version than the one installed (compare `last_health_check.plugin_version`
   from `housekeeping_state` with `runtime_info`): the scanner may have changed
   since; rerun lint instead of reporting them. Surface only; never edit a skill.
3. **Lint actions.** The held items of the lint records written in the window
   (`journal/YYYY-MM/YYYY-MM-DD-lint.md`), or the lint skill's `--actions`
   queue when there is none, rendered as a section. For stored secrets, use
   `scan_secrets(path=".", class="credential")` and report only credential hits
   (file, line, name; never the text). Flagged-content hits (sensitive topics)
   are not secrets: leave them to lint's flagged-content review.
4. **Task ledger.** Reconcile, then look for duplicates, in this order:
   read the open items from the tasks provider (the main agent makes the
   provider call), then `proposals(action="reconcile", provider_items=[...],
   provider_items_complete=true)` when the listing is complete (otherwise pass
   `lookups` for the ids you checked). Pass `done: true` for finished tasks:
   they close here too. Vanished ids are marked orphaned, never
   deleted; report the counts and list unknown provider items. Then
   `proposals(action="duplicates")`: report only its pairs, both sides of which
   still exist.
   Then **what light updates missed**: compare the whole open list (queue,
   task notes, the tasks provider) with the sources for the last seven days.
   List mail, messages, calendar and recordings by metadata only, and look for
   items no run recorded (`triage` with `source` returns the known ones as
   `seen`), open items a source shows as finished, and dates that differ. Report
   each with its source, stage what needs the owner, and name any source that
   could not be listed in full. "Nothing was missed" only when all were.
5. **Context gaps.** `context_gaps` (see `sync.md`). For `typed_gaps` follow
   `skills/core/references/context.md`. Add one line from
   `proposals(action="asks")`: questions asked, answered and ignored this week,
   and which kinds are now asked less.
6. **Archive candidates.** As `archive.md`, unattended variant: listed with a
   recommended default, not applied.
7. **User-model and workflow proposals.** The learn skill's pattern review
   (`skills/learn/references/patterns.md`), returned as data.
8. **Persona drift.** Only when a persona is set in `_system/install.yaml`, at
   least 30 days of telemetry exist, and `last_run.persona_drift_check` in
   `_system/housekeeping-state.yaml` is 14 or more days old (cooling-off, so the
   owner is not asked every week). Compare the 30-day skill mix
   (`telemetry_rollup(days=30)`, `output.skills_loaded`) with what each
   persona in `templates/personas/` emphasises. Propose one
   `persona:<current>→<proposed>` item only when another persona fits by a
   clear margin (40% or more), with the top three skills as evidence. Record
   the check date whether or not anything is proposed, with
   `housekeeping_state(action="record", section="last_run", values={persona_drift_check: "today"})`. A switch happens only
   on the owner's approval.

9. **Schedule.** `scheduled_jobs(action="plan")`. When `suggested.offer` is
   there, stage it once with `proposals(action="stage", items=[offer])`; the
   queue refuses it after the owner has answered. Never change the schedule here.

## Output

Write the queue with `write_note_from_content` to
`journal/YYYY-MM/YYYY-MM-DD-weekly-review.md`. It never goes to
`inbox/pending/`: the sweep reads that folder as intake.

```markdown
---
tags: [tars/journal, tars/weekly-review]
tars-created: YYYY-MM-DD
tars-window-start: YYYY-MM-DD
tars-window-end: YYYY-MM-DD
---

# Weekly review, YYYY-MM-DD

Done silently this week: <one line, e.g. "3 stubs moved, health counts refreshed">.

## Telemetry rollup
## Harness review
## Lint actions
## Task ledger
## Context gaps
## Archive candidates
## User-model and workflow proposals
## Persona drift
## Schedule

## How to act
Reply with item numbers to approve, "approve all" (takes each recommended
default), "skip", or "review each". Approved items run through the owning
skill (lint, archive, learn; a persona switch updates `persona` in
`_system/install.yaml`) and are logged in `_system/changelog/`.
```

Number only actionable items, continuously across sections, and mark each
with its group: `1. [queue] Archive 4 stale notes (recommended: approve)` or
`2. [waiting] Calendar gaps: until meeting recording is connected`. Facts,
counts and "None" lines are not numbered.

Then record the run:
`housekeeping_state(action="record", section="last_run", values={weekly_review: "today", weekly_review_items: <numbered count>, weekly_review_path: "<path>"})`.
End the run with the status line, the review file path, assumptions and "N
added to your queue" (open questions are staged, never only listed). Attended, show the same queue inline as one numbered review instead
of waiting for the next session.
