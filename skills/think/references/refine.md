# Pressure test (`think refine`)

A checkpoint that improves a piece of work without taking the pen. Any skill
can offer it on its latest output (a `create` outline, a `communicate` draft,
a focus-area plan, a requirements draft, a decision about to be recorded), and
the user can call it on anything recent. This file works on its own: a skill
that cites it needs nothing else from `think`.

The outcome is a better version the user chose, change by change. The user
owns the work; a pressure test proposes and never edits on its own authority,
because silent improvements are changes the user did not make and cannot
defend.

## Setup

- **The work.** Name exactly what is under test (the draft in the
  conversation, or a note read with `read_note`). This is version 1.
- **The log.** Start one: `session_log(action="start", topic=<work>,
  skill=<calling skill or "think">, kind="refine")`. Append each method run,
  what it revealed, and each accept or reject as you go; anything not in the
  log is lost on compaction.
- **Context.** What the workspace already knows makes the test sharp: the
  people, decisions, commitments and numbers the work touches
  (`context_bundle(query=<topic>)`, then targeted `read_note`). A critique that
  could apply to anyone's draft has missed the point.

## The offer

Pick two to four catalog categories that fit the work and its risk (a plan
for the board: risk, adversarial, framing; a customer email:
multi-perspective, framing; a requirements draft: core reasoning, research,
adversarial). Then:

`methods(action="draw", catalog="critique", n=5, categories=[...])`

Present the five as a numbered list, one line each (name and what it will
show for this work), then three more choices:

- **Reshuffle**: draw again with `exclude` set to every name already offered.
- **List all**: the catalog refuses a full dump by design; show
  `methods(action="categories", catalog="critique")`, and when the user picks a
  category, `methods(action="list", catalog="critique", category=<name>)`.
- **Proceed**: stop testing and carry on with the work as it stands.

Recommend one method and say why it fits; the user's choice wins. Owner
favourites arrive in the draw on their own; do not add more.

## One pass

1. `methods(action="get", name=<chosen>)` and run that method on the current
   accepted version, using workspace facts where they exist (cite them).
2. Show **what it revealed**: the findings, plainly, without softening.
3. Show **proposed changes**, numbered, each as old and new text or a precise
   description of the edit, each tied to a finding.
4. Ask once: apply (all or by number), reject, or other direction (the user's
   own fix or a different angle).
5. Apply only what was accepted. The accepted result is the next version; say
   its number. Rejected proposals are logged with the user's reason when
   given, and are not raised again in this session.

Each pass works on the current accepted version, so refinements compound
rather than resetting. After a pass, offer the next draw (reshuffled, so the
user does not see the same five again) or proceed; the default is proceed
once a pass yields nothing the user accepts.

## Rules

- Never change the work unless the user accepts the change. This includes
  "small" fixes to tone or typos noticed along the way: propose them.
- A method that finds nothing should say so and why; do not invent a finding
  to justify the pass.
- Keep findings and proposed changes separate: the user may agree with a
  finding and still want a different fix.
- Facts about people, numbers or commitments cite their source; a claim from
  model knowledge alone is marked unsourced.

## Close

When the user proceeds, close the log:
`session_log(action="close", log=<log>, outcome="complete", summary=<versions
and what changed>)`. Hand the final accepted version back to the calling
skill, which continues its own workflow from there.

## Unattended variant

Under core → "Unattended runs": draw with categories chosen for spread, run
three methods from three different categories, change nothing, and attach the
findings to the output as open questions (each with the method that raised it
and the proposed change). Close the log with outcome `complete` and status
per the unattended contract.
