# Prepare and converse

A briefing has two halves. **Prepare** runs unattended (scheduled or on
request): gather, rank and draft, ask nothing, persist nothing but the draft
record. **Converse** runs with the owner, in three passes, one question per
pass.

## Prepare

When a board run has prepared the day, the helper renders the draft
(`daily.md`, "When the day is already prepared"): save it and stop. Otherwise
follow `daily.md` or `weekly.md` to gather. Write the draft briefing record
(`tars-briefing-status: draft`) and stop. The draft lists, for the next pass:
the assistant's read, the proposals waiting, and (weekly) the still-relevant
batch and the understanding check.

## Converse

1. **The read.** Show the draft's bottom line and the day or week as you see
   it. Ask one question: what is wrong or missing? Say
   which sources were not read, and what a conclusion rests on when one was
   missing (`skills/core/references/context.md`).
2. **Corrections and additions.** Apply what the owner says by tier (direct
   statements are silent-tier). Then show the proposals (and, weekly, the
   still-relevant batch and one belief at a time from the understanding check)
   as one numbered list (the owner queue from `proposals(action="pending")`,
   so questions and confirmations come first). Ask one question: which to
   answer, track, dismiss, defer, or mark handled? Grammar: `1 yes`,
   `2 the second option`, `track 3,5`, `dismiss 4`, `defer 6`, `7 handled`, `all`,
   `none`, or a correction in words; answers follow
   `skills/core/references/pending.md`.
3. **The plan.** Show the plan that results. Ask one question: lock it in?

Persist only what the owner replied to: `proposals(action="resolve",
decision=..., approved=true)` for promotions, then create each promoted item
in the tasks provider; `update_frontmatter` to stamp `tars-last-confirmed` on a
confirmed belief; `update_section` for a correction. Mark the record `final`.

No reply means nothing is promoted, dismissed or confirmed. Leave the draft as
it is; the next briefing starts from it.

## The board

When `board(action="status")` says a page is connected, finish with the short
update in `skills/board/references/refresh.md`, so the owner sees the result
there too. Inside a full board refresh skip this: that run updates it.
