# Daily Briefing Reference

## When the day is already prepared

With a connected board (`board(action="status")`), the board run writes the day
once and the helper makes the note from it. Do not gather or write it again.

1. In a morning board run, `board(action="prepare")` holds the headline,
   meetings, items, people and sources. On the first work day of the week also
   prepare the week (`weekly.md`).
2. `board(action="briefing")` returns the note's `body`. Save it
   unchanged as "Save" below describes.
3. When it returns no body, that day was not prepared: use the steps below.

Light runs write no briefing. Asked for a briefing later in the day, show the
note, then what changed since. Without a board, start here:

## Gather

Briefs for parallel gathering are in `gather.md`.

- Calendar events for the target date (after 5 PM local time, tomorrow).
- Tasks and open focus areas, ranked by `freshness`: with a tasks provider pass
  its tasks as `items` plus `scope="focus-areas"`; without one, `scope="workspace"`.
  The daily list holds only fresh and aging items, ranked by a weight that fades
  with age. Stale items wait for the weekly batch; never list them today.
- The owner queue: `proposals(action="pending", limit=3)` for the open counts
  per group and the top three items, `counts.picked_up` and any `notices`.
  Tracked tasks (`proposals(action="list", status="tracked")`) are ranked with
  the other tasks; one with a date stays listed until it is closed.
- `context_gaps` (what to ask or say about a gap:
  `skills/core/references/context.md`), the last sweep (`sweep_state(action="status")`), inbox count.
- For each meeting's main attendees and subject: `context_bundle` for current
  state, `entity_timeline` for what changed since the last meeting.

## Cross-reference

- Match every attendee to a people note. Attendees with no note are listed
  under "Unrecognized people" for the owner to act on; do not create notes.
- Link tasks and proposals to meetings by person, focus area or topic.
- Find open blocks of 30 minutes or more and pair them with the top priority.
- Note responses the owner owes to people they meet today.

## Shape

Start with the single most important thing. Then, in order and only when
there is content:

- **Schedule**: time, meeting, key attendees, prep needed; open blocks shown
  as focus time.
- **Priorities**: today's ranked list; overdue items first and marked, with
  the due date. Note which task relates to which meeting.
- **People I'm meeting**: context, open items, responses owed, one thing to
  ask about.
- **Pending on you**: the queue's open count by group (questions,
  confirmations, task proposals, discussion points) and the top three items,
  each with its number, title and recommended default; then: say `/pending`
  or "what's pending" to answer. Put any `notices` first, and add "N tasks
  picked up without asking" when `picked_up` is not 0. Leave the section out
  when all of these are empty.
- **Focus opportunities**: open block, suggested task.
- **Unrecognized people**.
- **System status**: live counts, inbox items pending, last sweep.
- **Next useful thing**: the one coaching slot (see the card).
- **Telemetry rollup (last 7 days)**, Mondays only: the `output` of
  `telemetry_rollup(days=7, format="text")`, indented two spaces. Leave the
  section out when the tool fails or reports no events. Weekly maintenance uses
  the same tool, so the numbers agree.
- Footer: sources queried (meetings, tasks, notes read); older memory used
  above is cited "as of DATE". Source coverage comes from
  `sweep_state(action="status")` (`health`, `last_run.finished_at`, `ahead`):
  a source whose health entry is less than one sweep run old was covered; say
  "covered by the sweep at TIME" or its real health ("error", "12 ahead"), and
  never print "not queried" for it. Only a source with no such entry and no
  read in this briefing is "not queried".

## Save

```text
mcp__tars_vault__create_note(
  name="YYYY-MM-DD Daily Briefing",
  path="journal/YYYY-MM/YYYY-MM-DD-daily-briefing.md",
  template="briefing",
  frontmatter={"tags": ["tars/journal", "tars/briefing"],
               "tars-date": "YYYY-MM-DD", "tars-briefing-type": "daily",
               "tars-briefing-status": "draft", "tars-created": "YYYY-MM-DD"},
  body=<briefing markdown>)
```

`draft` when prepared unattended; the converse pass marks it `final`. The
helper adds the space-form alias, so `[[YYYY-MM-DD Daily Briefing]]` resolves.
Show the full daily briefing to the owner.
