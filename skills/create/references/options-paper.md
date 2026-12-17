# Create: the options paper

An options paper lets a decision-maker choose between two or three real
approaches, see why TARS recommends one, and recompute the answer under their
own priorities. It is built from the workspace, not from general knowledge:
the people, decisions, commitments, constraints and numbers already recorded
are its evidence. Elicitation follows `requirements.md` → "Elicitation
craft"; from a two-line problem statement, read first and ask only what the
sources cannot answer.

## Gathering

- Problem and decision owner from the request; the decision's deadline if any.
- Workspace facts: `search_by_tag` for `tars/decision`, `tars/focus-area`,
  `tars/initiative`, `tars/product` and `tars/person` with the topic's
  keywords; `fts_search` and `semantic_search` for prose; `context_bundle` or
  `entity_timeline` for the central entity. Prior decisions on the same topic
  constrain the options; cite them.
- Connected sources via `resolve_capability` (documents, wiki,
  project-tracker, messages) within `context.md`'s budget; an unresolved one
  gets the one-line degradation message.
- When an ideation or thinking session preceded this, the options come from
  its log. Brief the drafting subagent with the session log as its only
  source (as for the distillate in `requirements.md`), then add workspace
  citations in the main context.

Every fact in the paper carries its source (a wikilink from
`format_wikilink`, or the connected system and item) and an "as of DATE" for
an older record. A claim with no source is either marked `[assumption]` or
cut.

## Contents

1. **Decision and recommendation** (BLUF): what is being decided, by whom,
   by when; the pick in one sentence.
2. **Context**: the facts that shape the choice, each cited.
3. **Approaches**: two or three, each genuinely viable (no straw options to
   make the pick look good). For each: what it is, what it costs (money,
   people, time), what it enables, what it rules out.
4. **Hard gates**: pass or fail conditions any option must meet (regulatory,
   budget ceiling, a committed date, a recorded decision). An option that
   fails a gate is out regardless of its score; show which gate it failed.
5. **Weighted preferences matrix**: the criteria that are matters of
   priority, kept separate from the gates.
6. **Runner-up**: named, with the specific conditions under which it wins
   (a weight change, a fact turning out differently, a date slipping).
7. **The strongest argument against the pick**: stated as its best advocate
   would, not softened, with what would have to be true for it to be right.
8. **Keeping it reversible**: the cheapest way to keep the decision
   reversible (a pilot, a break clause, a staged commitment, a decision date
   to revisit) and what it costs.
9. **Unknowns**: each a blocker, fast-follow or accepted trade-off
   (`requirements.md`), with owner.
10. **Sources**: everything cited.

## The matrix

The reader must be able to re-weight it and recompute every total by hand,
so show the parts, not only the result:

```markdown
| Criterion (weight) | Option A | Option B | Option C |
|---|---|---|---|
| Time to first value (0.30) | 4 | 2 | 3 |
| Total cost over 3 years (0.25) | 2 | 4 | 3 |
| Fit with [[Decision Name]] (0.25) | 5 | 3 | 1 |
| Team capacity (0.20) | 3 | 3 | 4 |
| **Weighted total** | **3.55** | **2.95** | **2.70** |
```

- Weights sum to 1.00 and are stated in the header row; scores are 1 to 5
  with a one-line rationale per score beneath the table (cited where a fact
  drives it).
- Totals are the sum of weight times score; check the arithmetic before
  showing it.
- Say whose weights these are (the owner's stated priorities, or TARS's
  assumption, tagged). Offer: "Change any weight and I will recompute."
- Name the sensitivity: the smallest weight change that would flip the pick
  to the runner-up.

## Checkpoints

- After the approaches and matrix are drafted, offer the pressure test
  (`skills/think/references/refine.md`); on the finished paper, offer the
  review lenses (`skills/think/references/review.md`). Neither changes the
  paper without the owner's acceptance.
- Then follow `handoffs.on_complete` toward the room in `think` and a
  decision record.

## Decision record

Always offer to write one once the owner chooses, and offer the pressure test
(`skills/think/references/refine.md`) on the choice first. It is confirm tier (core →
"Review gates and autonomy tiers"): only on the owner's explicit yes,
`create_note` with template `decision` (tags `tars/decision`), summary, date,
decided-by, the chosen option, the runner-up and its winning conditions, the
reversibility measure, and a link to the options paper. Never record a
decision the owner has not made.

## Saving

As `requirements.md` → "Saving", with `tars-type: options-paper`.

## Unattended

Follow core → "Unattended runs": draft the paper, tag TARS-chosen weights as
assumptions, write no decision record, stage each open choice as a queue question
(`skill="create"`), and end with status and "N added to your queue".
