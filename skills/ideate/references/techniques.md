# Running a catalog technique (diverge phase)

Covers every ideation technique except collision, which has its own procedure
(`domains.md`, `generation.md`, `scoring.md`, `review.md`, `capture.md`).
Converging is a separate phase: `converge.md`.

## Choosing

The catalog is served by `mcp__tars_vault__methods`; never paste or recite it.

| Need | Call |
|---|---|
| An offer | `methods(action="draw", catalog="ideation", n=5, categories=[2 to 4 that fit])` |
| Reshuffle | the same draw with `exclude=[names already offered]` |
| Browse a category | `methods(action="list", catalog="ideation", category=...)` (at most 15 rows) |
| By need | `list` with `tag=` or `query=` |
| Run one | `methods(action="get", name=...)` for the full technique |

Pick categories from the problem, not at random:

| Situation | Categories that fit |
|---|---|
| Few ideas, no structure yet | structured, perspective-shifting |
| Stuck on one framing | perspective-shifting, constraint, collision |
| Ideas are safe or incremental | speculative, playful, collision |
| Root cause unclear | deep |
| Real limits (budget, time, regulation) dominate | constraint, structured |

Present the draw as one line each (name, what it produces), mark the one you
recommend and why it fits this problem, and say you will start with it. A
favourite from settings comes marked by the tool; prefer it when it fits. Then
proceed unless the user picks another. How to run is the user's choice; never
offer candidate ideas as a menu.

## Running

- Read the technique with `get` and follow its output pattern; do not
  improvise a different technique under its name.
- Feed it the confirmed brief: the objective, constraints, facts from the
  workspace with their sources, and the forbidden angles. Grounding is what
  separates a TARS session from a generic one, so use specific names, numbers
  and recorded decisions as raw material.
- Count toward the target for the depth (`thinking.idea_targets`). Say the
  count as you go ("14 of 30"). Reaching it is the default end of divergence;
  the user can stop early or ask for more.
- Switch technique when a run stops yielding new angles, not on a schedule.
  Log the switch (`technique`) with the reason.
- Log every idea as it appears (`idea`), credited to whoever had it ("user:",
  "TARS:"), so the ratio is visible and the log survives compaction.

## By stance

- **Facilitator**: pose the technique's prompts one at a time and record the
  user's answers as ideas. Add constraints or provocations, never ideas. If
  the user stalls, change the prompt, not the owner of the ideas.
- **Partner**: alternate. Offer one or two ideas, then a prompt that hands the
  pen back. When TARS's ideas outnumber the user's in the log, stop offering
  and ask.
- **Do it for me**: run the technique to the target in one pass, show the
  ideas grouped by the technique's output pattern, then offer to continue
  together or move to converging.

## Diverge discipline

- No evaluation words while generating: no "realistic", "risky", "best",
  scores or objections, from either side. If the user starts judging, note
  the judgement as an `assumption` or `question` in the log and keep going,
  or ask whether they are ready to narrow.
- Quantity first: the first third of a list is usually the obvious ideas.
  Push past them before converging.
- Keep each idea to one or two sentences in the user's vocabulary; a pile of
  paragraphs cannot be clustered or ranked.
- Duplicates are fine during divergence; merge them while converging.

## Unattended

Ideation does not run unattended (card → Unattended). A scheduled run builds
the brief, holds it as the open question, and ends `blocked`.
