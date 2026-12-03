# Archive

Archive is active-set management: it keeps the working set small enough to
search and brief from (around 2,000 active files) while preserving every file.
Old is not a reason on its own; a note leaves the active set when nothing
current depends on it.

## Candidates

`archive_candidates(check="all")` runs the dry run and reports active-set
pressure; `check="memory"`, `"workflows"` or `"inbox"` narrows it. Pinned
notes (`tars-pinned: true`) and pinned workflows are filtered out; report the
skipped count in one line.

Protected whatever their age: durable decisions, org context, focus areas,
notes referenced by an open task, and notes with backlinks from notes changed
in the last 90 days. For each surviving candidate call
`archive_note(file, dry_run=true)`; drop any that come back `blocked`, with
the reason.

`inbox/processed/` items older than seven days (by `tars-inbox-processed`)
are always candidates and move to `archive/inbox/YYYY-MM/`.

## Variants

Attended: one numbered list (path, why it is a candidate, last activity),
default "archive all listed". On approval, `archive_note(file, reason)` for
each; the helper tags it `tars/archived`, moves it to
`archive/<kind>/YYYY-MM/`, and logs the batch in `_system/changelog/`.

Unattended (core → "Unattended runs"): list candidates only; archive nothing.

Never delete, never force past a guardrail, never archive without the owner's
approval.
