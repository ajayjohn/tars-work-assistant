# Review lenses

Independent reviewers run in parallel on a document, plan or draft. The
outcome is a short, verified, triaged list of what to change, with the
decisions the author must make separated from the fixes, and a visible list
of findings that were rejected and why. Reviewers find; the main agent
judges.

## Setup

1. **Log.** `session_log(action="start", topic=<document>, skill="think",
   kind="review")`. Append each verified finding (`finding`), each decision,
   and each rejection with its reason.
2. **The text.** Get the exact text under review (`read_note`, or the draft
   in the conversation). Every lens reviews the same version.
3. **Lenses.** By default run adversarial, claims, and structure and prose,
   plus the reader lenses from `read_setting(key="thinking.reader_lenses")`
   (for example executive reader, finance, risk, customer). Say which lenses
   will run; the user can add or drop one before launch.

## The lenses

- **Adversarial.** What is missing, not only what is wrong: the unasked
  question, the absent option, the stakeholder not mentioned, the risk not
  priced. Set a minimum number of findings scaled to length (roughly one per
  page, at least three); zero findings means look again, because every
  document has gaps.
- **Claims.** The narrative is the author's testimony, not evidence. List
  each factual claim and trace it to a source in the workspace or connected
  systems; mark it supported, contradicted (with the source), or unsupported.
  The main agent does the searching (`fts_search`, `read_note`, research per
  `skills/core/references/research.md`) and passes the evidence in; see
  below.
- **Structure and prose.** Order, emphasis, length, clarity, weasel words.
  Content is sacrosanct: propose edits that make the same argument better,
  never a different argument, and do not execute them.
- **Reader lenses.** Read as that reader with that reader's incentive: what
  they will ask first, what will lose them, what they need that is absent.

## Running them

Launch one subagent per lens in a single message, each in a fresh context
that never sees another lens's findings, so one reviewer's framing does not
anchor the rest. Each brief contains the full text, the lens definition
above, the reader's incentive for reader lenses, any loaded extension
instructions, and for the claims lens the evidence the main agent gathered
(cited). Reviewers do not grade severity: grading is a judgment about the
whole document that no single lens can make.

```
The main agent makes all provider calls and all workspace writes; you make none.
You see only this text and this lens. Do not grade severity.
Return only this JSON, no preamble:
{"lens": "...", "findings": [{"id": "L1", "location": "section or quote",
 "finding": "...", "why_it_matters": "...", "suggested_change": "..."}]}
```

If a lens fails, triage what returned and name the missing lens.

## Triage (main agent)

1. **Verify** each finding against the text and the sources. A finding that
   misreads the text or contradicts the evidence is **false**.
2. **Grade** the rest: **intolerable** (wrong, misleading, or blocks the
   decision), **tolerable** (weakens the document), **cosmetic**.
3. **Group** findings that share a root cause into one item; three
   complaints about unclear numbers may be one missing assumptions section.
4. **Route** each item: **decision needed** (the author must choose; the
   document cannot be fixed without it), **fix**, or **defer**.

Decisions come before fixes, because a decision can make fixes moot.

## Presentation

- One-sentence verdict on the document.
- Decisions needed, then intolerable and tolerable fixes, each with location,
  finding and proposed change. Adversarial findings keep their voice; do not
  soften them into suggestions.
- The rest (cosmetic) in a short tail.
- **Rejected**: every finding graded false or dropped, with the reason. The
  author should see what was considered and dismissed, not just the
  survivors.

For each item the user chooses **fix**, **discuss**, **defer** or
**ignore**. Apply only what the user chose to fix, as proposed edits to the
current version; never change the document on a finding alone.

## Red team (separate option)

Offer it for high-stakes conclusions. A fresh reviewer gets only the
conclusion (not the argument or the evidence) and a search budget
(`read_setting(key="research.query_budget")` searches per source, run by the
main agent on the reviewer's requests or given as results), and tries to
reach a different conclusion. If it can, the document has not ruled that
alternative out. End its brief with "Return only" and
`{"alternative_conclusion": "...", "evidence": [{"point": "...", "source": "..."}],
"what_the_document_must_address": ["..."]}`.

## Close

`session_log(action="close", log=<log>, outcome="complete", summary=<counts
by grade and route>)`. Follow `handoffs.on_complete` for the next step (for
example back to `create` or `communicate` to apply the fixes).

## Unattended

Under core → "Unattended runs": run the lenses and triage, change nothing,
and return the tiered list with decisions and fixes as open questions.
