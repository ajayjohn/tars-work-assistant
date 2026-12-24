# Meeting Persistence Reference

All writes go through `mcp__tars_vault__*`. A meeting may create:

- the journal record under `journal/YYYY-MM/` and the transcript record under
  `archive/transcripts/YYYY-MM/` (`transcript.md`)
- memory changes, applied by tier
- tasks and discussion points, staged; clear own tasks are tracked, the rest wait for a yes

## Secret scan

`scan_secrets(content=<transcript or notes>)` before anything is echoed back
or written. Block matches (credentials, keys, government IDs, payment card
numbers, connection strings) are redacted and never persisted; tell the owner
what was removed, never repeat it. Warn matches (dates of birth, compensation,
performance plans, termination, medical detail) are confirm-tier: attended,
ask to include, redact or rephrase; unattended, leave them out and list them.

## Tasks

Every action item is tested for accountability (concrete, single owner,
verifiable; `skills/core/references/review-gates.md`). Due dates are resolved
to `YYYY-MM-DD` as the tasks skill does; no date means backlog.

Attended: one numbered review with kept and filtered candidates, so the owner
can override a filter:

```text
6 candidates, 4 pass the accountability test:
  1. [TRACKING] Review API plan (you, due 2026-03-25)
  2. [YES?] Share migration report (Alex Example, due 2026-03-24): not yours
  ...
  -- Filtered --
  5. "We should think about Q4": no owner, not concrete
  6. "Keep an eye on the timeline": not verifiable
Track 2 too? yes / none / move 5 to keep / drop 1
```

Stage the candidates first, following the tasks skill (`extract.md`), with the
journal record as the source: the helper tracks the clear ones and the review
asks only about the rest. Nothing is created in the task store unless the
owner asks for it there.

Unattended: stage every passing candidate, and every discussion point, with
`proposals(action="stage", run_id, source_item=<transcript file>, items)`. Use
the sweep's `run_id` when the sweep handed the transcript over; otherwise
start one with `sweep_state(action="start", mode="unattended")`. When
`resolve_capability("tasks")` returns `supports_proposed`, also stage each in
the provider's proposed view and pass its id as `external_id`. Never create a
real task unattended.

## Discussion points

List the open ones for each participant (`proposals(action="list",
kind="discussion", person=...)`). Resolve those the meeting covered with
`proposals(action="resolve", ids, decision="discussed")`; say which in the
report. Something the owner should raise with a person next time is a new
`discussion` proposal naming them.

## Memory

Load `skills/core/references/knowledge-model.md` before any memory write. The
meeting is a record and the source of every change.

- Keep only what passes the durability tests in `review-gates.md`, classified
  against the intake knowledge check (`NEW`, `UPDATE`, `REDUNDANT`,
  `CONTRADICTS`). Redundant items are mentioned, not written.
- Silent tier (additive or refreshing facts the owner stated directly): write
  at once with `update_section(file, heading, content,
  source="[[<journal record>]]")`.
- Confirm tier (a claim from someone else that replaces or contradicts a living
  note, anything evaluative about a person, new decisions): attended, one
  numbered review showing current and proposed values; unattended, hold and
  list them. Never `append_note` or "Update YYYY-MM-DD" blocks on living notes.
- Negative sentiment about a person (performance, interpersonal, capability)
  is offered as save with flag, rephrase, or skip. A flagged save wraps the
  text in `<!-- tars-flag:negative YYYY-MM-DD -->...<!-- end-tars-flag -->`
  and sets `tars-has-flagged-content: true` with `update_frontmatter`, so it
  appears in the flagged-content view for later review.
- New people or other entities are created only after approval, with the
  matching template under `memory/` (people, vendors, competitors, products,
  initiatives, org-context, focus-areas).
- Decisions are new decision records under `memory/decisions/`; link a
  replaced decision with `supersede_note` after approval.

## Output summary

End every run with:

- journal and transcript record paths
- tasks: created, staged, filtered, skipped (with counts)
- memory: written, held for confirmation, skipped
- discussion points closed as `discussed`
- names left unresolved
- errors, or "None"

Unattended runs stage every held memory item (`kind="confirm"`), unresolved
name and unmatched meeting (`kind="question"`) in the owner queue, then end
with the status line, assumptions and "N added to your queue" (core →
"Unattended runs").

## The board

When `board(action="status")` says a page is connected, finish with the short
update in `skills/board/references/refresh.md`, so the owner sees the result
there too. Inside a full board refresh skip this: that run updates it.
