# Sweep

Collect what happened since the last run from every connected source, learn
what is durable, and stage what needs the owner's decision. Safe to run
unattended: it asks nothing and promotes nothing. In a light board run
(`mode: "light"`) follow `sweep-light.md` instead of this file.

## Outcome

- Silent-tier facts applied to living notes (`update_section`, with a source).
- Commitments, asks and discussion points staged as proposals, within caps.
- Contradictions and confirm-tier changes staged in the owner queue
  (`kind="confirm"`), never written; open questions staged as
  `kind="question"` (`skills/core/references/pending.md`).
- Watermarks and per-source health saved; a status line for the owner.

## Run

Start with `sweep_state(action="start", mode="unattended"|"attended",
sources=[...])`. It returns the `run_id`, watermarks per source, proposal caps,
the read budget, `default_window_days` and the declared message scopes. A run
claims the sweep: when another run started within `sweep.run_ttl_minutes`
(default 60) has not finished, start returns `started: false` with
`active_runs`. Unattended, stop and report "another sweep is running";
attended, tell the owner and pass `acknowledge_active=true` only when they say
to run anyway. `sweep_state(action="status")` lists unfinished runs and their
ages. Read `_system/user-model.md` and
`_system/working-agreement.md` with `read_system_file` when they exist; they
decide what counts as relevant and which tier applies.

Sources, each resolved by capability and read only past its watermark (see
"Watermarks" below for the order, recording and folder sources). An
unresolved source is recorded as `unresolved` health and named once in the
status line.

| Source | How |
|---|---|
| `email` | List metadata only (sender, recipients, subject, snippet, headers, received time), oldest first from the watermark. `sweep_state(action="triage", run_id, source, kind="message", items, recent_correspondents, owner_addresses)`, passing each item's recipient lists and headers in full as the provider returned them. `skip` is never opened. `metadata` is judged from the metadata alone. `read`: call `sweep_state(action="spend", run_id, source, conversation_id, purpose="sweep")` first and open the body only when it returns `allowed: true`; when it says no, stop reading bodies for this run. One read per conversation. |
| `messages` | Only conversations in the provider's declared `scope`; triage with `kind="chat"` and `source`. Never read outside the scope, and never call a message search without at least one scoping filter (see "Message scope"). |
| `meeting-recording` | Each new recording goes to the meeting workflow, unattended variant. |
| `sessions` | `session_digest(action="list")`, then `read` each (page with `offset`), extract, and `record` it with what was applied, proposed and held. Every session is read once. An entry with `check: "unstaged"` is a scheduled run TARS already captured: do not read it; stage each of its `candidates` (open questions and held items from its final message) as a `question` or `confirm` with `run_id` = its session id (repeats only bump the existing entry), then `record` it. |
| inbox files | `inbox/pending/`: `triage kind="intake"`. `transcript` goes whole to the meeting workflow, matched to the nearest calendar event by time and title. `note` is extracted here. |

`recent_correspondents` are the addresses the owner wrote to in the last 30
days (sent-mail metadata), when the email provider can list them.

A source with no watermark yet (triage returns `no_watermark: true`) is read
from `default_window_days` ago (the `sweep.default_window_days` setting, 7 by
default; a capture extension may declare its own `window_days`), never from
the beginning of the mailbox.

## Read budget

The budget is counted in reads, and each read should stay token-sized: list
metadata, then read one conversation at a time, never a whole mailbox or chat
history in one call. The sweep calls `spend(run_id, source, conversation_id,
purpose="sweep")`. Other readers (an answer, a briefing) pass their own
`purpose` and need no `run_id`; they cannot take the last
`mail.read_budget.reserve` reads of the day, which stay for the sweep.
Size the daily budget in tokens as well as reads: a long mail thread can be
90,000 to 150,000 characters of HTML (25,000 to 40,000 tokens) in one read.
When the owner asks for a read past the budget, `spend` with
`override=true` and a `reason` in their words; overrides are capped by
`mail.read_budget.override_max` a day and logged. Never override unattended.
`status` shows `reads_today_by` run, source and purpose, `left_today`, and
`settings_raised`: budget settings raised above their default and not
restored. Name a raised setting in the status line until it is restored.

A provider result too large to return is saved to a file; read it with
`extract_text(path, max_chars)` (markup stripped, paged with `offset`), keeping
`max_chars` small (20,000 characters is about 5,000 tokens).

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

Search patterns that hold across message providers:

- A search with no text query: pass `query "*"` with the scoping filters; some
  providers refuse an empty query.
- A sender filter returns every chat that sender shares with the owner, not
  one chat. Search once per in-scope sender, then keep only the in-scope chats
  client-side: `triage(kind="chat", allow=[chat ids in scope])` skips the rest
  as `not_allowed` (counted in the triage counts).
- Search results carry a summary of about 250 characters. Decide most items
  from that metadata (sender, chat, time, summary). A full read is warranted
  only for a `read` decision: a message addressed to the owner that asks for
  something, or one whose summary is cut off mid-commitment.
- To catch up on one chat, prefer a date-filtered search (from the watermark)
  over reading the whole chat history.

## Extract

From each item keep only what passes the memory tests and the task tests in
`skills/core/references/review-gates.md`:

- A fact stated by the owner, or confirmed by a live system of record, that adds
  to or refreshes a living note: write it (silent tier) with `update_section`.
  In a session transcript the USER lines are the owner speaking.
- A fact from someone else that replaces or contradicts a living note: stage
  it as `kind="confirm"` (`target` the note, `context` both values with
  sources and dates, `skill="learn"`).
- Anything only the owner can settle (who owns it, which note it belongs to,
  an ambiguous name): stage `kind="question"` with `options` and a
  `recommended` default.
- A commitment the owner made, or an ask of the owner: stage a `task` with
  its exact words (`evidence`), `due` or `window`, `yours` and `involves`
  (`skills/core/references/pending.md`, "Tracking tasks without asking"). The
  helper tracks it or leaves it waiting for a yes.
- Something a person promised the owner: a `task` with `owed_by: "them"` and
  that `person`.
- Something to raise with a person: stage a `discussion` point naming them.

Task caps (`sweep.caps`) limit task and discussion proposals only. Facts are
applied or held by tier whatever those caps; a fact is never held because a
cap was reached. Questions and confirmations have their own caps
(`queue.caps`); when the helper rejects one as over the cap, name the count
in the status line.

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
time of the last recorded item per source as its watermark. Health per source
is a status string (`ok`, `error`, `unresolved`, `skipped`) or an object
`{status, ahead, note}`. With `advance_exhausted=true`, each source in
`exhausted` moves to the newest item recorded for it in this run, so you need
not compute those watermarks. Top-level `reads` is the number of allowed
spends and `reads_by_source` comes from the read ledger; do not pass `reads`
in `counts` (colliding keys come back in `counts_rejected`). When another run
got further on a source, finish reports `stale_run: true` with
`stale_sources` and leaves that source's health alone; say so in the status
line. Report any `watermarks_refused` in the status line. When the tasks
provider declares `supports_heartbeat`, record a heartbeat there.

Unattended (core → "Unattended runs"): end with the status line (complete,
partial or blocked), counts per source, how many tasks were picked up without
asking (`tracked`), assumptions, and the last line "N added to your queue"
(what waits for the owner; tracked tasks do not). Held items and open questions are in the queue, never
only in the reply. Attended: then show `proposals(action="pending")` as one
numbered review and take the answers as `skills/core/references/pending.md`
describes.

## The board

When `board(action="status")` says a page is connected, finish with the short
update in `skills/board/references/refresh.md`, so the owner sees the result
there too. Inside a full board refresh skip this: that run updates it.
