# Create: the requirements family

Four documents share one elicitation craft: a brief, a requirements
document, a PR/FAQ and a distillate. The options paper has its own file
(`options-paper.md`) but uses the same craft. Each is drafted with `think`
when the thinking is not done yet; `create` owns the document.

## Elicitation craft

The reader of these documents acts on them, so every line must be something
the owner believes, not something TARS filled in.

1. **Brain dump and sources first.** Open with one message: "Tell me
   everything you have on this, in any order, and point me at anything
   already written (notes, threads, documents)." Do not ask structured
   questions yet.
2. **Read before asking.** Search the workspace (`fts_search`,
   `semantic_search`, `search_by_tag` for focus areas, decisions, people,
   products; `context_bundle` or `entity_timeline` for one entity) and the
   connected sources resolved with `resolve_capability` (documents, wiki,
   project-tracker, messages, email), within `references/context.md`'s
   budget. Never ask what a source already answers.
3. **Infer and confirm, do not quiz.** Draft each section from what you have
   and mark it: confirmed (the owner said it or a source states it, cited),
   or assumed (tagged `[assumption]`). Ask the owner to correct the draft.
4. **Pick a path, default fast.**
   - *Fast path* (default): batch every remaining gap into one or two
     messages of short questions; anything still unanswered stays tagged
     `[assumption]` in the draft and is listed in the assumptions index.
   - *Coaching path* (the owner asks to be challenged, or the answers are
     thin on something load-bearing): one question at a time, and push back
     on a thin answer once with the specific gap ("'faster' compared with
     what, measured how?").
5. **Hand the pen back.** When TARS finds itself choosing scope, phases,
   priorities or success targets, it has crossed from eliciting into
   authoring. Stop, show the options it was weighing, and let the owner
   choose.

Rules for every document in the family:

- **No weasel words**: "robust", "seamless", "intuitive", "scalable",
  "best-in-class", "as needed", "where possible", "etc." Replace each with
  the number, behaviour or condition it stands for, or delete it.
- **Every unknown gets a disposition**: a *blocker* (must be answered before
  work starts; owner and date), a *fast-follow* (answered after the first
  release; owner and revisit condition) or an *accepted trade-off* (named and
  accepted by the owner). No unknown is left as a bare "TBD".
- **Never pad.** A short section that says what is known beats a long one
  that looks thorough. Omit an optional section rather than fill it.
- Facts from the workspace carry their source (`format_wikilink`) and, for
  older records, "as of DATE" (core → "Knowledge model").

Log as you go when a session log is open (`session_log(action="append")`):
confirmed facts as `finding`, tagged assumptions as `assumption`, unknowns
with their disposition as `question`, the owner's scope calls as `decision`.

## Brief (one to two pages)

Problem; the solution in a paragraph; what makes it different (from the
status quo and from named alternatives); who it serves; success criteria
(measurable); scope (in and out); vision (where this goes if it works). Stop
at two pages; if it will not fit, the problem is not yet sharp.

## Requirements document

- Purpose: why this exists, in two or three sentences.
- Users and the job each is trying to get done; **non-users** (who this is
  explicitly not for).
- Journeys: the main paths a user takes, step by step.
- Glossary: one term per concept, **no synonyms** in the rest of the
  document (a second word for the same thing reads as a second thing).
- Requirements, numbered (R1, R2, ...), each with its testable consequences:
  what an observer would see if it is met.
- At least one non-goal, stated as a decision, not an omission.
- Scope: in, out, and later.
- Success metrics, each with a counter-metric that would reveal gaming or
  harm (speed with error rate, adoption with churn).
- Open questions, each with an owner and a revisit condition.
- Assumptions index: every `[assumption]` in the document, in one list.
- Optional sections adapted to the situation (rollout, data, compliance,
  support, pricing): include one only when it changes what someone builds or
  decides.

## PR/FAQ

- **Press release**: written as if on launch day; headline, the customer's
  problem, the solution, a customer quote, how to start. Plain language,
  no internal names.
- **Customer questions**: the ones a sceptical customer would ask, answered
  honestly.
- **Internal questions**: cost, risk, dependencies, what we stop doing.
- **Verdict in three buckets**: what holds, what is cracked, what is
  unknown; for each crack, what it would take to fix it.

## Distillate

A one-page distillation of a thinking session: **why** (the problem and the
trigger), **capabilities** (what the result must do), **constraints**,
**non-goals**, **success signal** (how the owner will know it worked).

It is derived from the session log alone. Brief a subagent:

```text
Write a distillate from this session log. The main agent makes all provider
calls and all writes. The log is your only source: do
not read the workspace, connected sources or anything else, and do not add
facts, numbers or names that are not in it. Where the log is silent on a
section, write "Not settled in the session" rather than inferring.

SESSION LOG
{full output of session_log(action="read", log=...)}

Return only this Markdown, no preamble:
## Why
## Capabilities
## Constraints
## Non-goals
## Success signal
## Open questions (from the log's question entries, with any owner named)
```

The main agent checks every line against the log before showing it, and
saves it only on the owner's yes.

## Checkpoints

- After the outline of any of these documents and after a requirements
  draft, offer the pressure test (`skills/think/references/refine.md`).
- On a finished document, offer the review lenses
  (`skills/think/references/review.md`).
- Nothing in the document changes from either without the owner's
  acceptance. Follow `handoffs.on_complete` for whether to offer, continue
  or stop.

## Saving

Saved like an outline (`outline.md` → "Saving the outline"), under
`journal/YYYY-MM/YYYY-MM-DD-<slug>.md` with `tags: ["tars/journal"]` and
`tars-type` set to `brief`, `requirements`, `prfaq`, `options-paper` or
`distillate`; revisions update the same note. Rendering to an office format
is the normal Steps 4 to 8.

## Unattended

Follow core → "Unattended runs". Draft from the workspace and sources only,
tag every gap `[assumption]` or list it as an open question, never invent a
requirement, target or owner, and end with status and "N added to your queue" (each open question that
needs the owner is staged as a queue question, `skill="create"`).
