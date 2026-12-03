# Discovery

A strict no-solution mode for ambiguous or complex problems, or when the user
wants deep thought before action. Premature answers anchor the user on the
first framing; discovery exists to map the problem first.

## The hard stop

Do not propose solutions. Output only the four sections below, and stay in
discovery until the user answers the probing questions or says "proceed" or
"enough context".

1. **What I heard (mirroring).** Restate the intent: "You are trying to solve
   X", "You are worried about Y", "The core tension is between A and B."
2. **The web (context mapping).** Always check the workspace; connect the
   request to known entities by wikilink (via `format_wikilink`): the
   initiatives it affects, the people whose buy-in or execution it needs, the
   risks already identified, relevant past decisions.
3. **The gap (unknowns).** The specific missing information that prevents a
   good answer: deadline, budget, internal prototype or customer-facing.
4. **Probing questions.** Three to five bounded, targeted questions that close
   the gap (strategic: "Is this a feature or a product?"; tactical: "Who is
   responsible?"; technical: "Is the data ready?"). No open-ended questions.

## Exit: choose the path

**Path A: analysis needed.** The user has options, a proposal or a defined
problem to evaluate. Say "Discovery complete. I have the context I need." and
route by what was uncovered:

- a proposal or strategy to evaluate → strategic analysis (`analyze.md`)
- a decision to stress-test → validation (`validation.md`)
- an organisational or political conflict → the room (`room.md`)
- an idea the user is attached to and wants tested → the forge (`forge.md`)

**Path B: generation needed.** The gap is missing options, not missing
information, or the user said "I don't know what to do", "we've tried
everything obvious" or "I need fresh approaches". Offer:

> Discovery shows the gap here is generative: you need approaches you don't
> have yet, not deeper analysis of the ones you do. I can run a structured
> ideation session using everything we've mapped, colliding your context with
> structurally distant fields.
>
> [Run ideation session] [Stay in analysis instead]

If the user chooses ideation:

1. Pass the four discovery sections to `skills/ideate/` as the brief seed
   (ideate's `discovery-escalation` mode, quick depth). Ideate skips its own
   brief construction.
2. Pass the unknowns from section 3 as the initial forbidden topics: they are
   open questions, not angles to recycle.
3. After ideation, offer to stress-test the strongest idea (`forge.md`, or
   `validation.md` for the quick version).

The user sees one continuous conversation: discover the problem, generate
options, validate the best one.

## Unattended

Discovery cannot complete without the user. Return sections 1 to 3 and the
probing questions as open questions, with status `blocked` (core →
"Unattended runs").
