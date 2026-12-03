# Adaptive Briefing Reference

Use this to choose the posture before daily or weekly detail, and for the
postures that have no daily or weekly reference of their own.

## Inputs

- `mcp__tars_vault__context_gaps` and `mcp__tars_vault__workspace_map`
- `last_session_at` from `_system/install.yaml` (`read_system_file`)
- Calendar and task capabilities when connected

## Postures

| Posture | Signal | Output adjustment |
|---|---|---|
| Current | recent TARS use and recent intake | normal focus and prep |
| Re-entry | "catch me up", "what did I miss", or 14+ days since the last session | what changed, what is overdue, what is unknown |
| Sparse context | calendar or tasks, but little recent journal or transcript | show uncertainty and ask for one missing input |
| Drift-aware | overdue tasks, inbox backlog, held sweep items, stale index | lead with drift repair |
| Empty workspace | calendar, tasks, memory, inbox and proposals all empty | coaching response below |

End with one concrete ask when TARS lacks enough context.

## Re-entry

Re-entry reorients the owner on one screen without rebuilding everything. It
is read-once: shown inline, not saved, unless the owner adds new context.

When the owner asks to catch up but the gap is under 14 days, offer the daily
briefing instead ("It's only been N days. Want the regular daily briefing?").
When `last_session_at` is missing or unreadable, run re-entry anyway.

Gather (in parallel when useful):

- Overdue open tasks, grouped by owner.
- `proposals(action="list")` and what the sweep held since the last session.
- The five most recent journal records from the last 30 days.

Render, at most 25 lines:

```text
# Catch-up: N days away

You haven't used TARS since YYYY-MM-DD.

## Overdue (M)
- [[Owner]]: task title (due YYYY-MM-DD)

## Waiting for you (K)
- proposal or held item, with its source

## Recent activity
- YYYY-MM-DD: one-line journal headline

## Suggested next action
<one sentence: the highest-leverage item above>
```

At most five items per section; write `_(none)_` under an empty heading
rather than dropping it. Before an item is called overdue or stale, check the
live system of record and recent correspondence (see the card).

## Empty workspace

Do not produce a blank report. Show:

```text
# Daily Briefing: YYYY-MM-DD

Your workspace is new. I don't have enough stored context for a real briefing yet.

Three useful next actions:
1. Paste a recent meeting transcript and run /meeting
2. Save one durable fact with /learn
3. Drop files into inbox/pending/ and say "process inbox"

## Next useful thing
- Add your role, closest collaborators, and one current focus area with
  /welcome --continue-setup so tomorrow's briefing has useful context.
```

An empty re-entry gets the same three actions instead of empty sections.
