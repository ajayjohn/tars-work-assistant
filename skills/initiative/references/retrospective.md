# Initiative: retrospective

Run when a focus area closes (its status moves to `closed`, the owner says it
is done or dropped) or when the owner asks for a retro. The owner leaves with
what actually happened, each finding traced to a source, a decision per
finding, and lessons that change how the next focus area starts. A
retrospective that only lists what went well and badly changes nothing; the
disposition and the upstream lesson are the point.

## Sequence

1. **Log.** `session_log(action="start", topic=<focus area>, skill="initiative",
   kind="retrospective")`. Log each finding, disposition and lesson as it is
   agreed: whatever is not in the log is gone after compaction, and `learn`
   reads the closed log afterwards.
2. **Previous actions.** Find the previous retrospective: the latest for this
   focus area, otherwise the latest of any
   (`search_by_tag(tag="tars/journal", query="retrospective")`, newest
   first). For each of its "fix now" and "defer" actions, check whether it
   landed: a done task, a changed note, a decision, or a visible change in how
   this focus area ran. Report landed, not landed, or no evidence, each with
   its source. An action that did not land is itself a finding.
3. **Evidence.** Read the focus-area note against its original outcome and
   finish line, `entity_timeline` for its records, decisions in force and
   superseded, course corrections and their logs, done and dropped tasks,
   and correspondence within the research budget
   (`skills/core/references/research.md`). Compare what was planned with
   what happened: dates, scope, people, decisions reversed.
4. **Findings.** What went well, what did not, and what surprised. Every
   finding carries a source (link and date). A finding the owner states
   without a source is recorded as the owner's account, labelled so. A
   finding with no source and no owner is dropped, not softened.
5. **Disposition and lesson, per finding.** Propose a disposition and let the
   owner decide:
   - *fix now*: an action with an owner, staged with `proposals(action="stage")`;
   - *defer*: an action with a revisit condition, staged the same way;
   - *accept*: a cost knowingly carried, with the reason.
   Then the upstream lesson: what to do differently earlier (in planning,
   scoping, stakeholder mapping, the decision that set it up), so the next
   focus area avoids it. "Communicate more" is not a lesson; "name the payer
   before the plan is approved" is.
6. **Save.** Write the retrospective as a journal record (a record, so it is
   silent-tier once the owner has agreed the dispositions):

   ```text
   mcp__tars_vault__create_note(
     path="journal/YYYY-MM/YYYY-MM-DD-<focus-area-slug>-retrospective.md",
     name="YYYY-MM-DD <Focus area> retrospective",
     frontmatter={"tags": ["tars/journal"], "tars-date": "YYYY-MM-DD",
       "tars-title": "<Focus area> retrospective",
       "tars-type": "retrospective", "tars-created": "YYYY-MM-DD"},
     body=<report>
   )
   ```
7. **Lessons to `learn`.** Hand the agreed lessons to `learn` (memory mode),
   which applies the autonomy tiers: a lesson the owner stated directly is
   silent; one that changes a working preference, or that TARS inferred, is
   confirm-tier; anything evaluative about a person is confirm-tier with the
   flag options. Close the log with `outcome="complete"`.

## Report

```markdown
## Retrospective: [Focus area], YYYY-MM-DD

**Outcome against finish line:** [met / partly met / missed / dropped], [one sentence with source]

### Previous retrospective's actions
| Action | Landed? | Evidence |
|---|---|---|

### Findings
| # | Finding | Source | Disposition | Action / reason | Upstream lesson |
|---|---|---|---|---|---|

### Lessons for the next focus area
- [Lesson]: [where in the process it applies]
```

Then offer the decision record for any finding the owner turns into a
decision, after offering the pressure test
(`skills/think/references/refine.md`); the record is written only on a yes,
as in `correct-course.md`.

## Unattended

Follow core → "Unattended runs". Gather the evidence, check the previous
actions and draft the findings with sources and proposed dispositions marked
"proposed". Save nothing, stage no actions and pass nothing to `learn`: the
dispositions are the owner's call. Stage each proposed disposition as a queue
question (`skill="initiative"`) and end `partial`.
