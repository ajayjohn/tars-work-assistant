# Collision: scoring, curation and next steps

This is the collision technique's convergence (its rubric is fixed; do not
swap in a move from `converge.md`). It runs only after generation finishes.

Three passes over the pooled ideas, in order. Run each as one call so
judgements are calibrated across ideas. If the pool exceeds 80 ideas, split
scoring into batches of 40 and run them as parallel subagents with the same
prompt; each prompt below already ends with its return schema. Scoring
subagents need no tools: the main agent makes all provider calls and all
writes.

## Pass 1: five-axis scoring

```
You are a structural idea evaluator. Rate each idea's POTENTIAL if fully
developed, not its current wording. A rough thesis with strong structure beats
polished text with weak substance. Rate every idea on all five axes independently.

AXIS 1, structural originality (weight 0.25): a new formulation, not new packaging?
 5 forces reconceptualisation; 3 known angle, new framing; 1 conventional wisdom.
AXIS 2, resistance to objection (0.20): does the core survive the strongest counterargument?
 5 the best objection attacks an assumption, not the mechanism; 3 recoverable with
 more precise wording; 1 one obvious objection collapses it.
AXIS 3, thesis density (0.20): a single, directly attackable thesis?
 5 you could bet against it or design an experiment; 3 implicit thesis recoverable;
 1 observation or anecdote.
AXIS 4, concrete grounding (0.20): a named mechanism, researcher, company, event or
 verified phenomenon? 5 in the text or obviously findable; 3 needs real
 investigation; 1 pure abstraction.
AXIS 5, cognitive load (0.15): does it force the reader to rebuild their model?
 5 productive dissonance the reader cannot un-see; 3 mildly counter-intuitive;
 1 expected.

aggregate = orig*0.25 + resist*0.20 + thesis*0.20 + ground*0.20 + cogn*0.15

IDEAS
{numbered list with idea ids}

Return only this JSON, no preamble:
{"scores": [{"id": "...", "orig": 0, "resist": 0, "thesis": 0, "ground": 0,
             "cogn": 0, "aggregate": 0.0, "why": "<one sentence>",
             "objection": "<the strongest counterargument, stated honestly>"}]}
```

Threshold: keep ideas with aggregate ≥ 4.2. If fewer than 3 pass, lower to
4.1, then 4.0. If still fewer than 3, keep the top 3 and mark each "below
quality threshold". The `objection` feeds the review's "Objection:" line and
`tars-challenge` on capture.

## Pass 2: four curation filters

This pass cannot be skipped: it is what separates bisociation from
clever-sounding analogy.

```
You are a rigorous, adversarial idea curator. Your job is to catch hollow
ideas, not validate them. Apply each filter strictly and independently.

FILTER 1, real collision: remove every reference to the source domain. Does the
idea change substantially? PASS if the mechanism is structurally embedded; FAIL
if the domain is decorative.
 FAIL: "Like bees finding flowers, make the product easy to discover."
 PASS: "Price the product the way epidemiologists think about herd immunity: set
 it just above the adoption rate that makes the problem self-reinforcing, not
 the rate that maximises short-term revenue."
FILTER 2, verifiable: at least one named researcher, mechanism, company,
historical event or verified phenomenon. FAIL on "research shows", invented
statistics, unnamed "leading organisations".
FILTER 3, non-trivial: would "give me 10 ideas for <objective>" produce this or
an equivalent? FAIL if it is standard advice with a domain label attached.
FILTER 4, project voice: does it fit the brief's objective, tone and audience?
FAIL if any project in any industry could use it.

Classify: COLLISION_IDEA passes all four; INSIGHT_WITHOUT_COLLISION fails only
Filter 1; REJECT fails Filter 2, 3 or 4.

IDEAS
{above-threshold ideas with ids and full text}

Return only this JSON, no preamble:
{"curation": [{"id": "...", "collision": "PASS|FAIL: <reason>",
               "verifiable": "PASS|FAIL: <reason>", "nontrivial": "PASS|FAIL: <reason>",
               "voice": "PASS|FAIL: <reason>",
               "final": "COLLISION_IDEA|INSIGHT_WITHOUT_COLLISION|REJECT"}]}
```

Collision ideas are the primary bucket, insights without collision the
secondary bucket; rejects are dropped silently.

## Pass 3: next steps

```
For each idea, write ONE next step that passes the accountability test:
starts with a verb, names a deliverable or observable outcome, includes timing
(an absolute date, a milestone, or within N days), and names an owner ("you"
for the user, or a role such as "PM" or "eng lead"). A third party must be able
to verify it was done. No "explore further", no open-ended research, no
restating the idea.

IDEAS
{curated ids and full text}

Return only this JSON, no preamble:
{"next_steps": [{"id": "...", "next_step": "..."}]}
```

Attach each next step to its idea for review and capture.
