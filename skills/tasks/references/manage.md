# Tasks: manage mode

Show the owner what is on their plate, ranked so the next useful thing is on
top, and change tasks only on the owner's word. The accountability test,
duplicate check, proposals and attended/unattended split are in the card.

## Load

- Open tasks: from the tasks provider when resolved; otherwise
  `search_by_tag(tag="tars/task", frontmatter={"tars-status": "open"}, limit=100)`.
- Ranking: `freshness(mode="daily", scope="tasks")` for workspace task notes;
  for provider tasks pass `items=[{id, title, last_activity}]`, where last
  activity is the newest of the task's modified date, its latest comment or
  status change, and any linked record. The result's `daily` list is the
  working set; stale and expired tasks are held for the weekly batch (only
  the `held_for_weekly` count is shown).
- Tracked tasks: `proposals(action="list", kind="task", status="tracked")`.
  They belong in the groups below like any other task; an entry whose
  `external_id` is already in the provider's list is one task, not two.
- Tasks waiting for a yes: `proposals(action="list", kind="task")`.

Group by `tars-category` (active, delegated, backlog); within a group order
by freshness weight, then due date, then priority. A task with
`tars-blocked-by` keeps its category, shows `[blocked on: <refs>]`, and sits
below unblocked peers in the same band.

## Present

```markdown
## On your plate (2026-03-21)

### Overdue (1)
| # | Task | Owner | Due | Priority | Source |
|---|------|-------|-----|----------|--------|
| 1 | Review hiring plan | You | 2026-03-18 | High | [[2026-03-15 Team Sync]] |

### Active (2) | Delegated (1) | Backlog (3)
<same columns; backlog has no due date>

### Proposed, waiting for you (2)
| # | Proposal | For | Due | From |
| 7 | Send Alex the renewal draft | You | 2026-03-27 | sweep, email 2026-03-20 |

4 older tasks are held for the weekly "still relevant?" review.
```

Overdue means only that the due date has passed. While
listing, flag likely duplicates (similar title, same owner) and offer
"keep #2 / keep #7 / keep both"; never merge on your own.

## Act on the owner's choices

**Complete** ("mark 1 done", "complete 1, 3"): confirm each by name, then set
`tars-status: done`, `tars-completed: <today>` and `tars-completed-by: <owner
wikilink>` in one `update_frontmatter(file, updates={...})`, or complete it
in the provider.

**Reprioritise** ("move 5 to active", "make 3 high", "set due next Friday"):
one `update_frontmatter` with the changed `tars-priority`, `tars-due`
(absolute), `tars-category`, and `tars-modified: <today>`. Bulk forms
("move 5, 6 to backlog") apply the same change to each listed task.

**Queue items** ("track 7", "promote 7", "dismiss 8", "defer 9", "3 handled"):
resolve tracked and waiting ones with `proposals(action="resolve", ids,
decision=...)` (words and reasons: `skills/core/references/pending.md`), and
close a tracked one with `done`, not the task-note steps above; `promote` passes
`approved=true` and is followed by the duplicate check and creation as in
`extract.md` ("Create"), or by promoting the provider's proposed item when it
declares `supports_proposed`. A promoted proposal must still pass the
accountability test; ask for the missing piece if it does not.

**Archive** ("archive 4"): `archive_note(file, reason)`. The helper refuses
when the note still has recent backlinks or active-task references; show
that reason instead of forcing. Delete only on an explicit instruction.

## Still relevant? (weekly, or on "clean up tasks")

The weekly briefing normally runs this batch. When the user asks directly,
run `freshness(mode="weekly", scope="tasks")` (or pass provider items) and
take the `still_relevant` list. For each item look for evidence of
completion in recent records, correspondence and the provider, with links.
Present one numbered list:

```
Still relevant?
  1. Research competitors (backlog, last activity 2025-12-10)
     Evidence: none found
  2. Follow up with vendor (delegated to Sam Example, due 2026-02-14)
     Evidence: Sam replied "sent" on 2026-02-20 [link]
Reply: keep 1 / done 2 / archive 1 / re-delegate 2 to <name> / skip
```

`keep` re-stamps `tars-modified` so the task returns to the daily list;
`done` and `archive` follow the actions above. No reply changes nothing:
stale tasks are never closed, archived or re-prioritised automatically.

## Report

After changes, one short summary: completed, reprioritised, promoted,
archived (each with dates), then counts of active, delegated, backlog,
overdue, held for weekly, tracked, and waiting for a yes.
