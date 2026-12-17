# Meeting Intake Reference

Accept transcripts, rough notes, screenshots, recording imports or a calendar
gap. Before processing, establish: source type, date and time, title,
participants, whether raw transcript evidence exists, and confidence (high,
medium, low). With low confidence, attended runs ask for the smallest missing
detail that would make the record useful; never demand a full transcript.

## Format

Classify the transcript; the value goes in `tars-transcript-format` on the
journal record and `tars-format` on the transcript record.

| Format | Signals |
|---|---|
| `vtt` | `WEBVTT` header, cue timestamps, optional `<v Speaker>` tags |
| `speaker-json` | structured JSON with per-line speaker and text |
| `speaker-labelled` | `Name:` or `Speaker N:` labels with timestamps |
| `raw_text` | speaker labels, no timestamps or structure |
| `unknown` | no recognisable structure |

Note what the transcript itself provides (date, duration, attendee header,
speaker labels, timestamps). Do not guess what it lacks; the calendar fills it.

## Recording import

When no transcript was pasted and `resolve_capability("meeting-recording")`
resolves, attended runs offer: `Import transcript from "<recording title>"?`
Use whichever tools the resolution returns. An unresolved calendar or recording
provider gets one line under the degradation messaging convention, then the
run continues.

## Calendar match

Always query the calendar, even when the transcript has a date: it is
authoritative for the title, full attendee list (including silent
participants), organizer and exact time.

- Window: the transcript's date plus or minus one day; without a date, the
  past three business days.
- Score each event on title keywords against the transcript's topics or
  header, attendees against speakers, time against timestamps, and duration.

Attended:

- One strong match: confirm it in one line (`This looks like "Q1 Planning",
  2026-03-16 10:00. Correct?`).
- Several: a numbered list with date, time, title and attendees, plus "None of
  these".
- None, or no calendar: ask when the meeting happened.

Unattended: take the nearest event by time and title. With no match, use the
source's own date and stage the meeting identity as a queue question.

From the matched event carry forward the attendee list, start time
(`tars-meeting-datetime`), organizer and calendar title (`tars-calendar-title`,
which also becomes the record title).

## Participants

Merge transcript speakers with calendar attendees into one canonical list.
For each name, in order:

1. `resolve_alias(name=...)`.
2. `search_by_tag(tag="tars/person", query=<name>, limit=5)`; one exact match
   wins.
3. Context: calendar attendees narrow the pool; role references, team and
   topic expertise in the transcript and people notes disambiguate.
4. Attended: batch every name still unresolved into one question (numbered
   candidates for ambiguous names; "full name?" for unknown ones), then
   confirm the final list once, marking who was on the calendar only.
   Unattended: leave them unlinked and list them.

## Knowledge check

Before extracting, look up what the workspace already knows about each
person, focus area, initiative, decision and topic in the meeting:
`context_bundle` for the current state, `entity_timeline` for history,
`fts_search` or `semantic_search` for paraphrased mentions in journal and
transcripts. Every later proposal is classified against this (`NEW`, `UPDATE`,
`REDUNDANT`, `CONTRADICTS`; `skills/core/references/review-gates.md`), so the
report focuses on what is new or changed.

When processing several transcripts, go oldest first and say so ("transcript 2
of 5"): later meetings supersede earlier ones on the same topic.
