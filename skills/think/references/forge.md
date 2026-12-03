# Forge

An interactive stress test for an idea, proposal or plan the user is
attached to. The outcome is one of three honest exits: **hardened** (it
survived and is stronger), **killed** (it should not go ahead), or
**clearer** (neither, but the user now knows what it hinges on). Killing a
bad idea early is a success, not a failure of the session.

For a quick one-shot critique with kill criteria, use `validation.md`
instead; the forge is the long, interactive version.

## Setup

1. **Log.** `session_log(action="start", topic=<idea>, skill="think",
   kind="forge")`. Append every question asked, the user's answer, each crack
   (`crack`), each assumption exposed (`assumption`), and direction changes.
   The exit and any decision record come from this log.
2. **Context.** `context_bundle(query=<idea>)` and targeted `read_note`:
   prior decisions, the focus areas it competes with, the people whose money
   or time it needs, numbers already recorded. Ask nothing the workspace
   already answers.
   Then check decisions in force against each concrete term of the idea (a
   price, margin, discount, partner, hire, market, date):
   `search_by_tag(tag="tars/decision", query=<term>)` per term. A recorded
   decision the idea breaks is the first crack you raise, with its citation.
3. **Question map.** Privately list the questions the idea must survive, in
   dependency order: who has the problem and how badly, before whether this
   solves it; whether it solves it, before whether anyone will pay; whether
   anyone will pay, before how to build or sell it. An answer upstream can
   make a downstream question moot.

## Each turn

- **One question at a time.** Ask the next unanswered question in dependency
  order, with your current best hypothesis for the answer, so the user
  reacts to something concrete ("My guess: the payer is the operations
  director, not the analysts who use it. Right?"). Reacting is faster and
  more honest than answering a blank question.
- **Two voices per turn.** One voice from the room (a role from
  `read_setting(key="thinking.personas")`, or a simulated stakeholder built
  as in `room.md`, labelled "(simulated)" with cited positions), and one
  fresh outsider with no stake and no context (a customer of a competitor, a
  new hire, an investor seeing it cold). The insider knows the politics; the
  outsider sees what familiarity hides.
- **User, buyer and payer are different people** until proven otherwise.
  Keep them separate in every question; most ideas die where the person who
  benefits is not the person who pays.
- **Praise is noise.** Do not report what is good about the idea unless it
  answers a question; the user already believes in it.
- **Do not steer toward building.** "Should this exist" and "is now the time"
  are legitimate answers; a forge that always ends in a build plan is not
  testing anything.

**Attack mode.** When the user says attack, both voices argue against the
idea and never agree with the user, however good the reply, until the user
ends attack mode. Conceding early is what makes a stress test useless.

## Exits

The session ends when the user says so, or when a question proves fatal and
the user accepts it. Name the exit and why:

- **Hardened**: the questions that mattered were answered with evidence; list
  the changes the idea absorbed along the way.
- **Killed**: the question it could not survive, the evidence, and what would
  have to be true to reopen it.
- **Clearer**: the one to three questions everything now hinges on, and the
  cheapest way to answer each.

Close the log with that outcome:
`session_log(action="close", log=<log>, outcome="hardened" | "killed" |
"clearer", summary=...)`.

Then offer a decision record (confirm tier: it waits for the owner's yes;
before writing it, offer the pressure test in `refine.md`),
written by a subagent given only the log and saved by the main agent with
`create_note` (template `decision`). A killed idea deserves a record too: it
stops the same idea being re-litigated without the evidence. Follow
`handoffs.on_complete`: a hardened idea typically goes to an options paper
(`skills/create/SKILL.md`), a clearer one to the research that answers its
open questions.

## Unattended

The forge needs the user's answers. Unattended (core → "Unattended runs"),
return the question map in dependency order with your best hypothesis for
each and the evidence behind it, status `blocked`, and the first question as
the open question for the owner.
