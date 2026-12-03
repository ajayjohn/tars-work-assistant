# Transcript fallback

Load when a meeting question needs more than the journal summary holds: an
exact quote ("what exactly did Alex say about the timeline?"), a minor detail
("did anyone mention the budget number?"), tone or pushback, or any detail the
summary omits. Try this before answering "I don't know" to a meeting question.

## Finding the transcript

1. Find the meeting: `search_by_tag(tag="tars/meeting", query="<date, person
   or topic>", limit=5)`.
2. `read_note` the journal entry and take its `tars-transcript` property.
3. `read_note` the transcript, or first narrow with
   `semantic_search(scope="transcripts", query="<speaker or topic>")` and read
   the returned chunks.

Archived transcripts stay searchable even though the rest of `archive/` is
excluded by default.

## Reading it

- Search by speaker name for what one person said, by topic keywords for a
  discussion, by timestamp for a moment the user names.
- For a long transcript (over about 15,000 words), read the relevant section
  rather than the whole file; it keeps the read budget for other sources.
- Quote exactly. Label the quote "verbatim" and give the speaker and the time
  if the transcript has one.

Example:

```markdown
**Sam Example flagged Q3 timeline risk** in the Platform Review on 2026-03-21.

From the transcript of [[2026-03-21 Platform Review]] (verbatim), 14:32:
"If the migration isn't done by June, we're looking at a six-week slip."

Sources: [[2026-03-21 Platform Review]] (summary); its transcript (verbatim).
```

## When there is no transcript

If the journal entry has no `tars-transcript` link or the file is missing,
say "No transcript archived for this meeting; answered from the summary" and
answer from the summary. Never reconstruct or paraphrase speech as if it were
a quote.
