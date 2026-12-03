# Transcript Processing Reference

Run after intake (`intake.md`) and the secret scan. Produces the journal
record and the archived transcript; tasks and memory follow in
`persistence.md`.

## Report

Write every section; an empty one says "None identified."

- **Topics**: discussion points. Infer the meeting type but do not state it.
- **Updates**: status from anyone other than the owner; specific names,
  projects, dates, deliverables.
- **Concerns**: who, issue, deadline; explicit and clearly implied risks.
- **Decisions**: what, who made the call, rationale if stated; firm decisions
  apart from tentative agreements.
- **Action items**: for me, for others, unassigned; `**Owner**: task (due)`.
- **Unresolved items**: open questions, topics without a conclusion, explicit
  deferrals.
- **Key quotes**: weighty statements (commitments, concerns, direction) with
  speaker and approximate timestamp.

## Nuance pass

Summaries drop nuance, dissent, exact phrasing and numbers; this pass is the
safety net. Run it after the report and before the journal write, whenever
raw transcript text exists and is 500 words or more. Brief a subagent with
`resources/nuance-pass-prompt.md` and the full raw transcript (before any
chunking); a fast model is sufficient.

Render the JSON under the report as `## Notable phrases & perspectives`, with
a sub-heading per non-empty array (Notable phrases, Contrarian views, Specific
quotes worth preserving, Unusual technical terms, Strong emotional statements,
Numbers & dates missed). Each line names the speaker and quotes verbatim:

```text
- **Alex Example** (~12:14): "we've been papering over this for six months"
```

All arrays empty: keep the heading with "No nuance flagged." Parse error,
non-JSON or subagent failure: omit the section and continue. Nothing in this
section is persisted to memory; it is a searchable reading of the room, and
the memory gates apply only if the owner later promotes an item.

## Journal record

Title: the calendar title, else the transcript header, else a context-inferred
title. Slug: lowercase, hyphenated, filler words removed ("MCP Planning
Session" becomes `mcp-planning`).

```text
mcp__tars_vault__create_note(
  name="YYYY-MM-DD Meeting Title",
  path="journal/YYYY-MM/YYYY-MM-DD-meeting-slug.md",
  template="meeting-journal",
  frontmatter={"tags": ["tars/journal", "tars/meeting"],
    "tars-date": "YYYY-MM-DD", "tars-meeting-datetime": "YYYY-MM-DDTHH:MM:SS",
    "tars-participants": [<links>], "tars-organizer": <link>,
    "tars-topics": [<slugs>], "tars-initiatives": [<links>],
    "tars-source": "transcript", "tars-calendar-title": "<calendar title>",
    "tars-transcript": "[[YYYY-MM-DD-meeting-slug-transcript]]",
    "tars-transcript-format": "<format>", "tars-created": "YYYY-MM-DD"},
  body=<report, then nuance section, then associated captures>)
```

Links come from `format_wikilink`. The helper adds the space-form alias, so
`[[YYYY-MM-DD Meeting Title]]` resolves, and chunks bodies over 40 KB.

## Transcript record

```text
mcp__tars_vault__create_note(
  name="YYYY-MM-DD-meeting-slug-transcript",
  path="archive/transcripts/YYYY-MM/YYYY-MM-DD-meeting-slug-transcript.md",
  template="transcript",
  frontmatter={"tags": ["tars/transcript"],
    "tars-journal-entry": "[[YYYY-MM-DD Meeting Title]]",
    "tars-date": "YYYY-MM-DD", "tars-meeting-datetime": "YYYY-MM-DDTHH:MM:SS",
    "tars-participants": [<links>], "tars-format": "<format>",
    "tars-created": "YYYY-MM-DD"})
mcp__tars_vault__append_note(
  file="archive/transcripts/YYYY-MM/YYYY-MM-DD-meeting-slug-transcript.md",
  content=<full raw transcript, after redaction of block matches>)
```

Appending to a new record is fine; the 40 KB chunking keeps any length. The
journal's `tars-transcript` and the transcript's `tars-journal-entry` link the
two records both ways.
