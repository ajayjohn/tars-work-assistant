# Initiative: correct course

Something has changed and a focus area's plan no longer holds. The owner leaves
with three real options, a recommendation they can defend, the exact changes it
implies, and the people who need to hear about it. Nothing changes in the
workspace until the owner approves the change set.

## Sequence

1. **Trigger.** Name the concrete event that forces the change: a missed
   milestone, a decision reversed elsewhere, a dependency that slipped, a
   budget cut, new evidence from a customer. It needs evidence with a date and
   a link (gather it as status mode does, through
   `skills/core/references/research.md`). "It feels off track" is not a
   trigger: say so, show what the evidence does say, and ask what happened.
   Without a trigger there are no options, because options built on a vague
   cause fix the wrong thing.
2. **Log.** `session_log(action="start", topic=<focus area>, skill="initiative",
   kind="correct-course")`, then log the trigger as a `finding`. Log as you go
   (findings, assumptions, the options, the owner's choices as `decision`):
   whatever is not in the log is gone after compaction.
3. **Impact.** Trace the trigger outward, each item with its source:
   - this focus area: outcome, finish line, plan, decisions in force;
   - other focus areas that share people, dependencies, an initiative or a
     decision (`search_by_tag(tag="tars/focus-area", query=...)`, or the
     `focus-areas` provider);
   - commitments: open tasks and staged proposals, promised dates found in
     correspondence, decisions that assumed the old plan;
   - stakeholders: the requester, the people in "People and roles", and the
     stakeholders of affected decisions.
   Say "none found" per heading when that is the result, so the owner can tell
   "no impact" from "not checked".
4. **Three options, exactly.** Adjust (keep the finish line, change the plan),
   roll back (return to an earlier decision or state), re-scope (change the
   outcome or finish line). For each: effort (light, medium, heavy, major, as
   in planning), risk (what could go wrong and how likely), viability (viable,
   viable if a named condition holds, or not viable and why). Keep an option
   that is not viable on the table with its reason; the owner may know
   something that changes it. No fourth option and no blends: if the owner
   wants a mix, that is a direction for the next pass.
5. **Recommendation.** One option, why, and what would make the runner-up the
   better choice.
6. **Change set.** Every change the recommendation implies, as old and new:
   focus-area sections, decisions to supersede, tasks to move or drop (as
   proposals), dates owed to people.
7. **Checkpoint.** Before anything is approved or a decision recorded, offer
   the pressure test on the recommendation and change set:
   `skills/think/references/refine.md`. A pressure test that changes the
   recommendation produces a new change set.
8. **Approval.** Ask for explicit approval of the change set: all, a numbered
   subset, or none. Silence, "sounds good" about the analysis, or approval of
   an earlier version is not approval of this one.
9. **Apply what was approved.** Focus-area sections with `update_section` and
   `source` set to the trigger's link; task changes with
   `proposals(action="stage")`; then offer the decision record (below).
10. **Hand off.** List who needs to hear what, per stakeholder, and hand off to
    `communicate` as `handoffs.on_complete` says (core → "Help routing").
    Close the log: `session_log(action="close", log, outcome="complete")`,
    or `abandoned` when the owner drops it.

## Decision record

Every correction offers one, after the pressure test was offered. It is
confirm-tier: written only on the owner's yes.

```text
mcp__tars_vault__create_note(
  path="memory/decisions/YYYY-MM-DD-<slug>.md",
  name="<decision in a few words>",
  template="decision",
  frontmatter={"tags": ["tars/decision"], "tars-summary": "<one line>",
    "tars-status": "decided", "tars-date": "YYYY-MM-DD",
    "tars-decided-by": "<owner link>", "tars-stakeholders": [<links>],
    "tars-affects": [<focus area link>], "tars-created": "YYYY-MM-DD"},
  body=<Decision, Context (the trigger), Options considered (all three),
        Rationale, Consequences (the impact), Follow-up actions>
)
```

When it replaces an earlier decision, call `supersede_note(old, new,
approved=true)` after the owner approves. Form every link with
`format_wikilink`.

## Output

```markdown
## Course correction: [Focus area]

**Trigger:** [event], [source link], [YYYY-MM-DD]

### Impact
| Area | What changes | Source |
|---|---|---|
| This focus area | ... | ... |
| Other focus areas | ... or "none found" | ... |
| Commitments | ... | ... |
| Stakeholders | ... | ... |

### Options
| | Adjust | Roll back | Re-scope |
|---|---|---|---|
| What it means | | | |
| Effort | | | |
| Risk | | | |
| Viability | | | |

### Recommendation
[Option], because [reason]. The runner-up wins if [condition].

### Changes (nothing written until you approve)
| # | Where | Old | New |
|---|---|---|---|
| 1 | [note, section] | [current text] | [proposed text] |

### Who needs to hear it
- [Person]: [what changes for them]
```

## Unattended

Follow core → "Unattended runs". Gather the trigger evidence and impact, lay
out the three options and the recommendation, and write nothing: the change
set, the decision record and the messages are staged as one queue question
(`kind="question"`, the recommendation as `recommended`, `skill="initiative"`),
and the status is `blocked` on the owner's approval. With no evidenced
trigger, end `blocked` and stage that as the question.
