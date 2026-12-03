# Converging and handing off

Converging starts only when the user is ready to narrow (or, in do-it-for-me,
when the target is reached). Pick ONE move that fits the decision, name it in
one sentence with why it fits, and run it. One move per narrowing: stacking
moves hides which judgement did the cutting. The collision technique
converges with its own scored rubric and curation filters (`scoring.md`), not
with these moves.

## The six moves

| Move | Fits when | How |
|---|---|---|
| Affinity clustering | many raw ideas, overlap, no shape yet | group by underlying mechanism (not by surface topic), name each cluster as a claim, pick the strongest representative per cluster |
| Impact against effort | the constraint is capacity or time | place each idea on a two-by-two; ground impact and effort in workspace facts (focus areas, commitments, recorded costs) and say which estimates are guesses |
| New-useful-feasible scoring | the goal is novelty that can still ship | score each 1 to 5 on new, useful, feasible; show the three scores, not only the total, so a low feasible with high new is visible |
| Forced ranking | a short list must become an order | rank pairwise or top-down with no ties; state the criterion before ranking |
| Plus-minus-interesting | ideas are unfamiliar and dismissal is too easy | for each: what is good, what is bad, what is interesting regardless; keep "interesting" as a source of variants |
| Must-should-could-won't | the ideas are scope options for one effort | sort into the four buckets; "won't" is explicit and recorded, not silent |

In dialogue stances the user makes the calls; TARS applies the move, shows
its working, and challenges a call only with evidence from the workspace. In
do-it-for-me, TARS makes the calls and shows the reasoning so the user can
overturn any of them.

Log the move as a `technique` entry and the outcome as a `decision` entry.

## Converge to three

The default output of a session is three ideas: enough for a real choice,
few enough to pressure-test each. For each, show the idea in one sentence,
why it survived the move, and the assumption it depends on most (log that as
`assumption`). Fewer than three is fine when the move honestly leaves fewer;
never pad to three.

## Hand-off

At the end of converging, follow `handoffs.on_complete`
(`read_setting(key="handoffs.on_complete")`): `offer` names the next step in
one line and continues on a yes; `continue` proceeds; `stop` names the step
and ends. The chain, from where ideation sits:

1. Pressure test each of the three: `skills/think/references/refine.md`.
   It proposes changes and applies none until the user accepts.
2. Options paper from the survivors: `skills/create/references/options-paper.md`.
   Brief the writing subagent with the session log as its only source.
3. The room in `think`, to hear the people the choice affects.
4. Decision record (confirm tier: written only on the owner's yes), after
   offering the pressure test on the chosen option.
5. `communicate` to tell the people who need to know.

Treat an existing output (an options paper, a decision record) as evidence a
step started, not that it finished; ask before skipping it.

## Closing

Close the log with `session_log(action="close", log=..., outcome=...,
summary=...)`: `complete` with a shortlist, `clearer` when the session's value
was a reframed problem, `abandoned` when the user stopped. The summary is one
or two sentences naming the shortlist or the reframing. `learn` reads closed
logs later; do not write memory from here.

A **distillate** of the session (why, capabilities, constraints, non-goals,
success signal) is a `create` path (`skills/create/references/requirements.md`)
and is generated from the log alone.
