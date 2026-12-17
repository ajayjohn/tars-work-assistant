# Away and travel

Load this when `resolve_capability(capability="availability")` resolves. It is
optional: an extension that knows when the owner travels or is out (booking
mail, calendar blocks) provides away periods as
`[{kind, start, end, zone?, destination?, confidence?}]` with ISO dates. Read
the periods through that extension's instructions, then call
`away_plan(periods, start, end, items)` with the briefing window and the open
tasks and deadlines in it. Work from its facts; do not recompute them.

## Rules

- **Header.** When `header` is non-empty, put it as the first line of the
  briefing, as written.
- **Times.** Show times in the zone the owner will be in on that day (`days[].zone`),
  and say which zone once. On a `zone_change` day, give both zones for anything
  timed.
- **Meetings.** In-person meetings at home on away days, and 1:1s that clash,
  are listed as suggestions ("move, decline or join remotely?"). Never accept,
  decline or move anything.
- **Due while away.** Each item in `due_while_away` is flagged with its period
  and the suggestion to move, delegate or finish it before leaving. Never
  reschedule a task or deadline without the owner's yes.
- **Before and after.** On the `prepare_by` day, the briefing leads with what
  must be done before leaving. On the `catch_up_on` day it leads with catch-up:
  what changed while away, with the owner queue's count (`/pending`).
- **Capacity.** The weekly plan counts `half` days as half and `none` days as
  unavailable; it never fills an away day with focus work.
- **Tentative periods** (`confidence` other than confirmed) are mentioned once
  as "possibly away" and change nothing else until the owner confirms.

Trip logistics (bookings, check-in, itineraries) are context for these rules,
never tasks or proposals.
