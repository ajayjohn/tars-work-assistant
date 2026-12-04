# Weekly Maintenance

The `weekly-maintenance` scheduled job (`/tars:maintain weekly`) or an
explicit request. It produces one review queue for the owner and applies
nothing. Usually unattended: follow core → "Unattended runs". Proposal
triage, the "still relevant?" batch and the understanding check belong to the
weekly briefing, not here.

## Sections

Gather each section; a section with nothing to report keeps its heading with
"None", so the file shape stays predictable for lint.

1. **Telemetry rollup.** `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/telemetry-rollup.py
   --vault <workspace> --days 7 --format text` (read-only).
2. **Harness review.** Group `_system/backlog/issues/` by issue type and
   originating skill; anything seen three or more times in 14 days is "skill X
   is failing repeatedly". Add routing misses, stale aliases, skill cards over
   budget, contradictions between docs and implementation, and workspace state
   persisted but never retrieved. Surface only; never edit a skill.
3. **Lint actions.** The held items of the lint records written in the window
   (`journal/YYYY-MM/YYYY-MM-DD-lint.md`), or the lint skill's `--actions`
   queue when there is none, rendered as a section.
4. **Context gaps.** `context_gaps` (see `sync.md`).
5. **Archive candidates.** As `archive.md`, unattended variant: listed, not
   applied.
6. **User-model and workflow proposals.** The learn skill's pattern review
   (`skills/learn/references/patterns.md`), returned as data.
7. **Persona drift.** Only when a persona is set in `_system/install.yaml`, at
   least 30 days of telemetry exist, and `last_run.persona_drift_check` in
   `_system/housekeeping-state.yaml` is 14 or more days old (cooling-off, so the
   owner is not asked every week). Compare the 30-day skill mix
   (`telemetry-rollup.py --days 30 --format json`, `skills_loaded`) with what each
   persona in `templates/personas/` emphasises. Propose one
   `persona:<current>→<proposed>` item only when another persona fits by a
   clear margin (40% or more), with the top three skills as evidence. Record
   the check date whether or not anything is proposed, with
   `housekeeping_state(action="record", section="last_run", values={persona_drift_check: "today"})`. A switch happens only
   on the owner's approval.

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

## Telemetry rollup
## Harness review
## Lint actions
## Context gaps
## Archive candidates
## User-model and workflow proposals
## Persona drift

## How to act
Reply with item numbers to approve, "skip", or "review each". Approved items
run through the owning skill (lint, archive, learn; a persona switch updates
`persona` in `_system/install.yaml`) and are logged in
`_system/changelog/`.
```

Number items continuously across sections. End the run with the status line,
the review file path, assumptions and open questions. Attended, show the same
queue inline as one numbered review instead of waiting for the next session.
