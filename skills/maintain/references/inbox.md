# Inbox

Process the files in `inbox/pending/` now: classify each one, hand it to the
skill that owns its content, and move it to `inbox/processed/`. Inbox is
classification and routing, not ingestion; the owning skill applies its own
review gates. The sweep does the same work unattended on its schedule.

## Pre-flight

Before scanning `inbox/pending/`, run the extension pre-flight with
`resolve_extension(skill="maintain", mode="inbox")` and follow every loaded
extension, under maintain's review gates. For every capability a loaded
extension declares, call `resolve_capability` before concluding that no
provider work is needed.

## Inventory and classify

List `search_by_tag(tag="tars/inbox")`, falling back to the folder listing of
`inbox/pending/`. Read enough of each item to classify it (the whole of an
image). For text items, `sweep_state(action="triage", kind="intake", items)`
decides `transcript` versus `note` by length and speaker or timestamp density,
and returns decision `stub` for a content-free session pointer (frontmatter
`tars-source: claude-session`, written by older plugin versions at session
end, often with an empty transcript path). A stub has nothing to route: mark
it processed and move it (below) without asking, attended or not, and report
only the count ("N session stubs moved"). Current versions write no stubs:
the session-end hook leaves a marker in `inbox/sessions/`, and the sweep's
sessions capture source is the only consumer of the transcript pointer, so
inbox never opens a transcript.

| Content | Signals | Route |
|---|---|---|
| Transcript or meeting notes | speaker labels, timestamps, caption or speaker-JSON exports | meeting workflow with the whole file, matched to the nearest calendar event by time and title |
| Screenshot or image | image file types | read it; companion note in `contexts/YYYY-MM/` (`create_note`, `template="companion"`); facts to learn, commitments to tasks |
| Article or link | URL, byline, article structure | learn, wisdom mode |
| Document, deck, report, spreadsheet | office or PDF exports | extract text when readable and file a companion note in `contexts/YYYY-MM/`; otherwise a companion note asking for a text copy, source left in pending |
| Task-like | checkboxes, "TODO", "action item" | tasks, extract mode |
| Facts | declarative statements, "remember", "note" | learn, memory mode |
| Session stub | triage decision `stub` (`tars-source: claude-session`) | mark processed, move, count; no routing (the sessions capture source reads transcripts) |
| Mixed | several of the above | split and route each part |

## Attended

Show the inventory once as a numbered list (file, type, one-line content,
proposed route), then the default: process all as classified. The owner may
exclude items, reclassify, or reorder in the same reply. Route the selected
items, reporting progress between them; each owning skill runs its own
numbered review.

## Unattended

Follow core → "Unattended runs": ask nothing. Route transcripts to the meeting
workflow's unattended variant; extract notes as the sweep does (silent-tier
facts applied, commitments and asks staged with `proposals`, everything else
held). Leave in `inbox/pending/` anything whose classification is uncertain,
that needs a person's choice, or that cannot be read, and list it as an open
question.

## Mark processed

Only after an item was fully handled:

```
mcp__tars_vault__update_frontmatter(file="inbox/pending/<file>", property="tars-inbox-processed", value="YYYY-MM-DD")
mcp__tars_vault__move_note(src="inbox/pending/<file>", dst="inbox/processed/<file>")
```

Archive later moves `inbox/processed/` items to long-term storage. Nothing is
deleted.

## Report

Per item: route taken and outcome (applied, proposed, held, left pending).
Held items and open questions go to the owner queue (`confirm`, `question`).
End with the status line, assumptions and "N added to your queue".
