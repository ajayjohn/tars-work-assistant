# Session logs

A thinking session (refine, room, forge, review, ideation, requirements,
options, correct-course, retrospective, analysis) keeps an append-only log in
`journal/YYYY-MM/YYYY-MM-DD-<slug>-log.md`. Once it is closed, the log is the
record of what was decided and learned there; this mode turns it into durable
memory under the same review gates as any other input. Load
`skills/core/references/knowledge-model.md` and `memory.md` first: the
durability tests, classification and tiers are theirs, not repeated here.

## Which logs

Read with `session_log(action="read", log)`. Only closed logs: an open log is a
session still in progress, so offer to resume it instead (the skill that
started it owns that). When asked to "learn from my recent sessions", find
closed logs with `fts_search` in `journal/` and work newest first.

The outcome sets the scope:

- `hardened`, `clearer`, `complete`: every entry type below is a candidate.
- `killed`: the kill and its reason are the candidate (a decision not to
  pursue); the ideas that died with it are not.
- `abandoned`: only `decision` entries the owner made explicitly; the rest was
  never finished and is not evidence.

## What becomes a candidate

| Entry type | Candidate | Tier |
|---|---|---|
| `decision` | a decision record (`memory/decisions/`), or `tars-status: rejected` for a kill | confirm, always |
| `finding` with a source | a fact for the living note it concerns | silent if additive and attributed to the owner in the log; otherwise confirm |
| `finding` or `note` that is a lesson (retrospectives) | a working preference or a fact about how work goes | confirm when it changes how the owner works |
| `question` with an owner | a task proposal (`proposals(action="stage")`) | proposal |
| `idea`, `assumption`, `crack`, `direction`, `technique` | none by default | |

Assumptions and cracks inform the decision record's context and consequences;
they are not facts. An idea becomes durable only when a later decision adopts
it.

Before a decision record is written, the pressure test is offered
(`skills/think/references/refine.md`) unless the log shows it already ran on
that decision in the session.

## Rules specific to logs

- A log is an indirect source written on a date: set `source` on every
  `update_section` to the log's path, and treat replacing a living fact as
  confirm-tier. Where a newer living note or a live system disagrees with the
  log, the newer source wins and the log is cited "as of DATE".
- Lines spoken by a simulated voice (labelled "(simulated)", from the room or
  a forge) are never a person's view: nothing from them goes to that person's
  note or to memory as something they said or believe.
- A candidate already in memory is `REDUNDANT`; re-reading a log adds
  nothing twice.
- Run everything through one numbered review (attended). Unattended, write
  only silent-tier items and stage the rest in the owner queue as
  `confirm` or `question` items (core → "Unattended runs").

Reply with the memory table from `memory.md`, plus one line naming the log
and its outcome.
