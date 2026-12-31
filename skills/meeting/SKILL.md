---
name: meeting
description: Turn transcripts or rough notes into reviewed records. Use when the user says "process this meeting", "meeting transcript", "meeting notes", "rough notes from a call", "process this call".
triggers: ["process this meeting", "meeting transcript", "meeting notes", "rough notes from a call", "process this call"]
user-invocable: true
help:
  purpose: |-
    Turn a meeting transcript or rough notes into a journal record, an
    archived transcript, proposed tasks, and memory updates applied by tier.
  use_cases:
    - "Process this meeting transcript"
    - "Here are rough notes from a call"
    - "Summarize this meeting and extract follow-ups"
  scope: meeting,transcript,rough-notes,journal,followthrough
---

# Meeting

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Meeting processing is TARS' highest-value ingest. The outcome is a journal
record a reader can trust months later (who was there, what was decided, what
was left open, what was actually said), the raw transcript preserved beside
it, and follow-through the owner approved. It must work from a perfect
transcript and from a few remembered bullets.

## Intake

| Input | Confidence | Reference |
|---|---|---|
| Raw transcript (pasted, file, recording import) | high | `references/transcript.md` |
| Rough notes or the owner's memory of the call | medium | `references/rough-notes.md` |
| Calendar shows a meeting, no notes or transcript | low | `references/rough-notes.md` |

Every input first goes through `references/intake.md`: date, title,
participants, calendar match, what the workspace already knows. Do not block
because a transcript is missing.

## Attended and unattended

| | Attended (in a session) | Unattended (from the sweep or a schedule) |
|---|---|---|
| Calendar match | confirm a single match; numbered choice for several | nearest event by time and title; no match is a queue question |
| Unresolved names | one batched question | left unlinked and staged as a queue question; never guessed |
| Journal and transcript records | written after the review | written |
| Silent-tier facts | written | written |
| Confirm-tier memory, contradictions | numbered review | held and listed |
| Tasks, discussion points | clear own tasks tracked, numbered review for the rest | staged with `proposals` |
| Ends with | the output summary | the summary plus status, per core → "Unattended runs" |

A run is unattended only on the signals in core → "Unattended runs"; the sweep
hands a transcript over with that signal. Unattended never asks and never
fills a gap with invented detail.

## Gotchas

- **Secret scan before anything is echoed or written** (`scan_secrets`). Block
  matches are redacted and never persisted; warn matches (compensation,
  performance, health, termination) are confirm-tier.
- **Calendar is authoritative** for title, time, organizer and silent
  attendees, even when the transcript has a date. Never write a record
  without a resolved date and time.
- **No generic speaker labels** ("Speaker 1", "Unknown") in any output. Names
  go through `resolve_alias` and links through `format_wikilink`, per core →
  "Wikilink discipline". Never persist an unresolved name.
- **A meeting is a record and an indirect source.** A claim that replaces or
  contradicts a living note is confirm-tier: show both values. Living notes
  change only through `update_section` with the journal record as `source`;
  never `append_note` or dated "Update" blocks (core → "Knowledge model").
- **Never delete the original transcript.** Archive it and link both ways.
- **Nuance pass failure never blocks** the run: skip that section and go on.
- **Close discussion points the meeting covered**:
  `proposals(action="list", kind="discussion", person=<each participant>)`,
  then resolve the covered ones with `decision="discussed"` and say which.
- **A meeting with no notes** is a gap, not an empty meeting: ask at most once,
  as `skills/core/references/context.md` says, and never invent its content.
- **Dates are absolute** (`YYYY-MM-DD`) everywhere, including task due dates.
- **Missing calendar or recording provider**: one line per core →
  "Degradation messaging convention", then continue with the owner's date.
- Report every error in the output summary, even when the run completed.
- **With a connected board**, keep the finished result there: `board(action="result")`
  as `skills/board/references/update.md` says.

## References

- `references/intake.md`: format, calendar match, participants, knowledge check
- `references/transcript.md`: report sections, nuance pass, records
- `references/rough-notes.md`: medium and low confidence inputs
- `references/persistence.md`: tasks, memory, discussion points, summary
- `resources/nuance-pass-prompt.md`: the nuance subagent brief
