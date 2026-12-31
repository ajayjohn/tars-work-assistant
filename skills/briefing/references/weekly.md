# Weekly Briefing Reference

## Gather

Briefs for parallel gathering are in `gather.md`. The week is Monday through
Sunday; last week is the seven days before it.

With a connected board, start from what its morning run already loaded and
prepared: do not list the calendar or tasks a second time. Everything below
still applies to what is missing.

- Calendar for the week: priority meetings and open slots of 60 minutes or
  more. Tasks due, overdue and delegated.
- Focus areas and tasks through `freshness(mode="weekly")` (workspace focus
  areas and tasks by default; add a tasks provider's tasks as `items`): `daily` is this
  week's working set, `still_relevant` is the batch to ask about.
- For each still-relevant item, look for evidence of completion in the live
  system of record, recent correspondence, meeting records and the tasks
  provider, with links, before it goes in the batch.
- The whole owner queue (`proposals(action="pending")`): questions,
  confirmations, task proposals and discussion points, numbered. Proposal
  triage answers them as `skills/core/references/pending.md` describes.
- `understanding_check()`: up to five beliefs to re-confirm.
- Recent decisions and journal records since last Monday; the week's sweep
  health (`sweep_state(action="status")`).

## Cross-reference

- Match attendees of the week's meetings to people notes; read full notes for
  priority meetings.
- Flag meetings that need preparation (a document, numbers, a decision) and
  say what.
- Pair open slots with the highest-priority work.
- List responses owed to people the owner meets this week, and questions to
  ask them.
- Compare last week's planned work with what was done.

## Shape

- **Last week** in three lines: what was done, what carried over and why.
- **This week's focus**: priority meetings with prep, the working set, overdue
  items, recommended focus time.
- **People**: responses owed and questions to ask.
- Then the three weekly batches in the converse passes (see `interactive.md`):
  proposal triage, still relevant?, understanding check (one belief at a time).
- **System status** (live counts, inbox, sweep health) and the one
  `## Next useful thing` slot.

Close nothing automatically: an item leaves the list only on the owner's word.

## Save

```text
mcp__tars_vault__create_note(
  name="YYYY-MM-DD Weekly Briefing",
  path="journal/YYYY-MM/YYYY-MM-DD-weekly-briefing.md",
  template="briefing",
  frontmatter={"tags": ["tars/journal", "tars/briefing"],
               "tars-date": "YYYY-MM-DD", "tars-briefing-type": "weekly",
               "tars-briefing-status": "draft",
               "tars-week-start": "YYYY-MM-DD", "tars-week-end": "YYYY-MM-DD",
               "tars-created": "YYYY-MM-DD"},
  body=<briefing markdown>)
```

Show the highlights to the owner; the full briefing is in the journal.
