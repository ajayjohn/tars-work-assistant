# The room

A multi-voice discussion the user steers, for decisions where incentives
conflict: prioritisation, politics, "what would finance say", "how will Alex
react". The outcome is that the user has heard the strongest version of each
position, including the ones they would rather not hear, before deciding.
The room is not a verdict machine: the user decides, the voices argue.

## Setup

1. **Log.** `session_log(action="start", topic=<question>, skill="think",
   kind="room")`. Append as you go: each voice's key claim, cracks found,
   direction changes, every user decision. Anything not in the log is gone
   after compaction, and the synthesis is written from the log.
2. **Context.** `context_bundle(query=<topic>)`, then targeted `read_note` on
   the focus areas, decisions and people involved. Voices argue from this
   workspace's facts, not generic advice.
3. **Cast.** Propose three to five voices with a one-line reason each; the
   user can swap any before the first round.
   - Generic roles and the user's own personas: `read_setting(key="thinking.personas")`.
     If it is empty, pick roles the question needs (finance, technology,
     customer, competitor, risk, operations, sceptic).
   - Simulated stakeholders: real people with a living note (below).
4. **Persona bar.** Every voice gets an incentive and a behaviour, not a
   title: "will not approve anything without an eighteen-month payback, and
   says so first", not "CFO". A title produces generic objections; an
   incentive produces the objection that actually blocks the decision.

## Simulated stakeholders

Use when the user asks how a specific person would respond, or when a named
decision-maker is central and has a people note.

- Build only from evidence: the living note (`resolve_alias`, then
  `read_note`), records that mention them (`entity_timeline(query=<name>,
  kind="person")`), and their recorded words (`fts_search(query=<name and
  topic>)`). Newer records outrank older ones; a superseded decision is
  history.
- Every claim the voice makes about the person's position cites its source:
  note or record and date. Where the record is silent, the voice says "no
  record of their view on this" instead of guessing. Thin evidence means a
  thin voice; say so when casting.
- Label the voice every time it speaks: "Alex Example (simulated)". The user
  is hearing a model of a person built from notes, not the person.
- Check `_system/guardrails.yaml` (`read_system_file`) before building the
  voice; content matching a block pattern is never used, and nothing
  evaluative about the person is invented.
- Never write to their note, and never persist anything the simulation said
  as their view: not to memory, not to a decision record, not to the log as a
  fact about them (log it as "simulated position"). A simulated position
  that hardens into "Alex thinks X" would be a fabricated record of a real
  person.

## Rounds

- A few voices per round (two or three), chosen because their incentives
  collide on the current point. Not every voice speaks every round.
- Voices disagree when incentives conflict and stay in conflict. Do not
  reconcile them, call a vote, or summarise mid-session: a facilitator who
  smooths the room hides the disagreement the user came to hear.
- If the room agrees quickly, stop and name the hidden assumption everyone is
  sharing, then let one voice attack it. Fast consensus usually means the
  cast is too similar or the question too vague.
- Each voice states its claim, the evidence (cited), and what would change
  its mind.

**The user steers.** They can address one voice, summon a new one, dismiss
one, or say attack (a voice goes after the user's position), defend (a voice
argues for it), or switch sides (a voice argues the opposite of what it just
said). Follow the instruction; do not ask whether they are sure.

## Parallel voices

When voices would plausibly reach different conclusions (opposed incentives,
different evidence), give each its own context so they do not converge by
reading each other. Launch one subagent per voice in a single message. Each
brief contains the question, the round's point, the context excerpts that
voice would know (cited), its persona (incentive and behaviour), and for a
simulated stakeholder the cited evidence and the labelling rule, plus any
loaded extension instructions. End each brief with:

```
The main agent makes all provider calls and all workspace writes; you make none.
Argue only as this voice. Do not anticipate or reconcile with other voices.
Return only this JSON, no preamble:
{"voice": "...", "simulated": true|false, "claim": "...",
 "evidence": [{"point": "...", "source": "note or record, date | unsourced"}],
 "objection_to_current_position": "...", "would_change_my_mind": "..."}
```

The main agent presents the returns as the round, each in its own voice,
without merging them.

## Ending

The session ends when the user says so; never offer to wrap up because the
room has "covered it". Then, and only then, synthesis:

- where the voices still disagree, and on what evidence the disagreement
  turns;
- the strongest argument against the option the user is leaning toward;
- what the user has decided, in their words, if they have;
- open questions with who could answer them.

Close the log: `session_log(action="close", log=<log>, outcome="complete" |
"clearer" | "abandoned", summary=...)`.

Then offer a decision record (confirm tier: it waits for the owner's yes;
before writing it, offer the pressure test in `refine.md`).
Generate it with a subagent given only the log, so the record reflects what
was actually said and decided, not the main agent's memory of it. The main
agent writes it with `create_note` (template `decision`); simulated positions
appear, if at all, labelled as simulated. Next steps with owners are task
proposals (`proposals(action="stage")`). Follow `handoffs.on_complete` for the
next step: typically `communicate` to tell the stakeholders.

## Unattended

A room needs the user to steer. Unattended (core → "Unattended runs"), run
one round of parallel voices on the stated question, present the positions
side by side without synthesis, stage the questions the user would need to steer on as queue questions
(`skill="think"`), and end with status `partial` and "N added to your queue".
