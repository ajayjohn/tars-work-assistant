# Sweep

Collect what happened since the last run from every connected source, learn
what is durable, and stage what needs the owner's decision. Safe to run
unattended: it asks nothing and promotes nothing.

## Outcome

- Silent-tier facts applied to living notes (`update_section`, with a source).
- Commitments, asks and discussion points staged as proposals, within caps.
- Contradictions and confirm-tier changes listed as held, never written.
- Watermarks and per-source health saved; a status line for the owner.

## Run

Start with `sweep_state(action="start", mode="unattended"|"attended")`. It
returns the `run_id`, watermarks per source, proposal caps, the read budget and
the declared message scopes. Read `_system/user-model.md` and
`_system/working-agreement.md` with `read_system_file` when they exist; they
decide what counts as relevant and which tier applies.

Sources, each resolved by capability and read only past its watermark (see
"Watermarks" below for the order, recording and folder sources). An
unresolved source is recorded as `unresolved` health and named once in the
status line.

| Source | How |
|---|---|
| `email` | List metadata only (sender, recipients, subject, snippet, headers, received time), oldest first from the watermark. `sweep_state(action="triage", run_id, source, kind="message", items, recent_correspondents, owner_addresses)`, passing each item's recipient lists and headers in full as the provider returned them. `skip` is never opened. `metadata` is judged from the metadata alone. `read`: call `sweep_state(action="spend", run_id, source, conversation_id)` first and open the body only when it returns `allowed: true`; when it says no, stop reading bodies for this run. One read per conversation. |
| `messages` | Only conversations in the provider's declared `scope`; triage with `kind="chat"` and `source`. Never read outside the scope, and never call a message search without at least one scoping filter (see "Message scope"). |
| `meeting-recording` | Each new recording goes to the meeting workflow, unattended variant. |
| `sessions` | `session_digest(action="list")`, then `read` each (page with `offset`), extract, and `record` it with what was applied, proposed and held. Every session is read once. |
| inbox files | `inbox/pending/`: `triage kind="intake"`. `transcript` goes whole to the meeting workflow, matched to the nearest calendar event by time and title. `note` is extracted here. |

`recent_correspondents` are the addresses the owner wrote to in the last 30
days (sent-mail metadata), when the email provider can list them.

## Watermarks

A watermark marks how far a source has been decided, so nothing behind it is
skipped and nothing before it is read twice.

1. List oldest first from the watermark. A run that hits a cap then leaves the
   newest items ahead of the watermark for the next run, instead of skipping
   the older ones.
2. Triage with `source` and `run_id`. Items that source already recorded come
   back as `seen`: drop them before reading anything. `skip` decisions are
   recorded at once.
3. After handling each batch, `sweep_state(action="record", run_id, source,
   items=[{id, at}])` for every item decided (read, judged from metadata, or
   extracted), with `at` the item's own time.
4. At finish, pass as the watermark the time of the last item recorded, never
   the run's start time or "now". The helper refuses a watermark later than
   the newest item recorded for that source in this run and keeps the old
   one. When the listing from the old watermark returned nothing more, pass
   the source in `exhausted`; the watermark may then move up to the run's
   start. Pass `ahead={source: n}` for items you know of but did not list
   (a capped page). Health then reports `ahead`, and the status line names it.
5. A folder or label the owner fills by hand is a folder source: items arrive
   after their received date, so it takes no date watermark. List the folder,
   triage with `source` (recorded ids come back as `seen`), record what was
   decided, and at finish pass `folders={source: {total, ids}}` (ids when the
   provider lists them, else the total). Health reports `unrecorded`, the
   items in the folder not yet decided.

## Message scope

A messages provider reads only the conversations in its declared `scope`. A
message search must always carry at least one scoping filter; an unattended
run never calls one without. When the provider's search cannot name a
conversation, narrow by participants: for the owner's chat with themself, set
both sender and recipient to the owner's own address. Anything the search
still returns from outside the scope is triaged as `skip` (outside the
declared scope) and never read or stored; the status line reports the count
(`out_of_scope` in the triage counts) as "dropped as out of scope".

## Extract

From each item keep only what passes the memory tests and the task tests in
`skills/core/references/review-gates.md`:

- A fact stated by the owner, or confirmed by a live system of record, that adds
  to or refreshes a living note: write it (silent tier) with `update_section`.
  In a session transcript the USER lines are the owner speaking.
- A fact from someone else that replaces or contradicts a living note: hold it.
- A commitment the owner made, or an ask of the owner: stage a `task`.
- Something to raise with a person: stage a `discussion` point naming them.

Caps limit proposals only. Facts are applied or held by tier whatever the
caps; a fact is never held because a cap was reached.

Stage with `proposals(action="stage", run_id, source_item=<message or file id>,
items)`. The helper enforces the per-item and per-run caps and drops
duplicates; respect what it rejects. When `resolve_capability("tasks")` returns
`supports_proposed: true`, also stage each item in the provider's private
proposed view and pass its id as `external_id`. Never create a real task here.

Travel and away logistics (bookings, confirmations, check-in, itineraries) are
never staged as tasks or proposals. When an `availability` provider resolves,
it already carries them; otherwise leave them in the source.

## Finish

`sweep_state(action="finish", run_id, watermarks, health, counts, status)`
(plus `exhausted`, `ahead` and `folders` as "Watermarks" describes), with the
time of the last recorded item per source as its watermark. Report any
`watermarks_refused` in the status line. When the tasks
provider declares `supports_heartbeat`, record a heartbeat there.

Unattended (core → "Unattended runs"): end with the status line (complete,
partial or blocked), counts per source, assumptions, and open questions.
Attended: then show held items and proposals as one numbered review
(`skills/core/references/review-gates.md`).
