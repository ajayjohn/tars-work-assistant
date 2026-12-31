# Learning and capture

How TARS keeps learning without being asked, and how it turns what it hears
into proposals rather than surprises. Companion to
[KNOWLEDGE-MODEL.md](KNOWLEDGE-MODEL.md) (where facts live and which source
wins) and [SETTINGS.md](SETTINGS.md) (every limit below is a setting).

## Autonomy tiers

Every change TARS wants to make to the workspace is applied by tier:

| Tier | What | How |
|---|---|---|
| Silent | Additive or refreshing facts the owner states directly; `tars-last-confirmed` stamps; records | Written at once; logged in `_system/changelog/`; reversible from `_system/backups/` |
| Confirm | Replacing or contradicting a living fact from an indirect source; decisions; working-preference changes; anything evaluative about a person; guardrail warn matches; merges; deletions | Held for one numbered review |
| Never | Guardrail block matches | Not written |

The working agreement (`_system/working-agreement.md`, from `learn calibrate`)
may move a class of change between silent and confirm. Tasks follow
their own rule: one that is clearly the owner's is tracked without asking, the
rest wait for a yes, and none reaches a tasks provider before one.

## Live capture

During any session TARS keeps a ledger of commitments, asks, decisions,
corrections, status changes, new people and roles, and working preferences.
Facts are applied by tier as they come; commitments and asks are staged,
and clear own ones are tracked. At most one summary line per exchange.

## Sessions TARS did not see live

Hooks write one marker per Claude session on the machine into
`inbox/sessions/<session id>.json`: the session id, the transcript pointer, the
working directory, and whether TARS wrote anything during it. The workspace is
found through the install pointer, so a session started in any folder is
marked, except folders listed in `sessions.excluded_projects` (no marker is
written for those).

The sweep's built-in `sessions` source (`session_digest`) lists unread markers,
skips sessions captured live, reads each remaining conversation once (user and
assistant text only; tool output and system reminders are dropped), applies
what it learned by tier, and appends a section to the day's session-digest
record in `journal/`.

## The sweep

`maintain sweep` is safe to run unattended. Sources are resolved by capability:
`email`, `messages`, `meeting-recording`, `sessions`, and files in
`inbox/pending/`. Each has a watermark in `_system/sweep-state.json`.

- **Metadata first.** Mail is triaged from sender, recipients, subject, snippet
  and headers. Bulk senders, notifications, announcements and copy-only mail
  are never opened. Relevance comes from settings (internal domains, manager,
  one-to-one people) and from correspondents the owner wrote to recently.
- **Hard read budget.** Before opening a body the sweep asks
  `sweep_state(action="spend")`; one read per conversation per run, and per-run
  and per-day limits from `mail.read_budget`. When it says no, reading stops.
- **Light runs.** A light board run reads at most `sweep.light_reads` (5) bodies,
  skips old sessions, and lists recordings only for meetings that ended since the
  last run. What it did not get to is reported as partial and stays new.
- **Declared scope.** A messages provider must list the conversations the sweep
  may read; nothing outside that list is read. A message search always carries
  at least one scoping filter, and an unattended run never calls one without.
  For the owner's chat with themself, set both sender and recipient to the
  owner's own address. Anything still returned from outside the scope is
  dropped unread, and the status line counts it ("dropped as out of scope").
- **No gaps, no rereads.** Each source is listed oldest first from its
  watermark. Every decided item is recorded with
  `sweep_state(action="record")`, so the next run gets it back as `seen` and
  drops it before reading. At finish the watermark is the time of the last
  recorded item: the helper refuses a later one (unless the listing from the
  old watermark returned nothing more) and keeps the old watermark, so a capped
  run never skips older items. Health reports how many items are still ahead
  of the watermark.
- **One sweep per source at a time.** `start` claims its sources: while
  another unfinished run on a shared source is younger than
  `sweep.run_ttl_minutes`, start refuses unless the caller acknowledges it, and
  a run that falls behind another (its newest listed item is older than the
  stored watermark) writes no health for that source (`stale_run`).
- **No watermark yet.** A source read for the first time starts
  `window_days` back (the capture extension's own default, else
  `sweep.default_window_days`); triage reports `no_watermark: true`.
- **Read budget.** Reads are counted per run, per day and per purpose. The
  last `mail.read_budget.reserve` reads of the day are kept for the sweep;
  ad hoc reads cannot take them. An override needs a reason, is logged, and is
  capped by `mail.read_budget.override_max`. Size the budget in tokens as well
  as reads: a long mail thread can be 90,000 to 150,000 characters of HTML
  (25,000 to 40,000 tokens) in one read. A result too large to return is saved
  to a file; `extract_text(path, max_chars)` strips the markup inside the
  helper, in pages.
- **Message search.** Pass `query "*"` when there is no keyword. A sender
  filter returns every chat the sender shares with the owner, so search once
  per allowed sender and keep only in-scope chats with
  `triage(kind="chat", allow=[...])`; dropped items are never read. Results
  carry a summary of about 250 characters, enough to decide most items from
  metadata; read a full message only for a `read` decision. Reading a whole
  chat returns its latest messages with no date filter and costs tens of
  thousands of tokens: use a date-filtered search from the watermark instead.
- **Hand-filled folders.** A folder or label the owner fills by hand takes no
  date watermark, because items arrive after their received date. It is
  checked by ids: recorded ids are dropped, and health reports how many items
  in the folder are not yet recorded.
- **Intake routing.** A short note is extracted for facts and proposals. A long
  item that reads as a transcript goes whole to the meeting workflow, matched
  to the nearest calendar event.
- **Caps.** Proposals are capped per source item and per run
  (`sweep.caps`). The helper enforces the caps and drops duplicates.
- **Health.** Each run records per-source health and, when the tasks provider
  declares `supports_heartbeat`, a heartbeat. No questions asked, no
  promotion: held facts and open questions go to the owner queue.

## Proposals and the owner queue

Everything waiting on the owner is one private queue (`_system/proposals.json`,
never indexed or shared), with four kinds:

- `task`: a commitment or ask, either `tracked` or waiting for a yes. When the tasks provider declares
  `supports_proposed` it is staged in its private proposed view too.
  Promotion needs the owner's reply.
- `discussion`: something to raise with a person; closed when a meeting
  covers it.
- `question`: something only the owner can settle (who owns it, which note,
  an ambiguous name, a branch to prune).
- `confirm`: a held fact. It replaces or contradicts a note, decides
  something, or judges a person, so it waits for a yes.

**Tracked without asking.** With `tasks.tracking` at `auto` (the default) the
helper tracks a task only when the item says it is clearly the owner's, that
no money, people decision or outsider is involved, and carries the exact words
and a source. Anything missing means it waits. New pickups appear once under
"Picked up without asking" in `/pending`; doing nothing keeps them. Say "ask
before tracking" to approve every task again.

**Closing.** `done` and `handled` both close an item. `handled` is for work
settled where TARS cannot see it, such as a call, and says nothing about
whether the item was worth raising. `dismiss` takes a reason (not mine, not
worth it, duplicate, wrong, too late, other), kept with the item so TARS can
learn from it. A closed item returns only when a different message asks again,
and says how it was closed. `reopen` undoes any of these.

**Backups.** Each change to the queue keeps a copy in `_system/backups/state/`:
the latest, and one a day for 14 days. A damaged or missing queue file is
restored from the newest good copy, the unreadable file is kept, and `/pending`
says so once.

Questions and confirmations never go to the tasks provider. Each carries what
prompted it, a source link, what TARS will do with the answer, options, a
recommended default, the owning skill, the run that raised it, and when it was
first and last seen. The same question raised by four sweeps is one entry with
a `seen_count` of 4. They have their own caps (`queue.caps`).

**Unattended runs stage, never list.** Every scheduled or unattended run
stages its open questions and held items through the helper; its reply ends
with one line, "N added to your queue". As a safety net, the sweep's
`sessions` source returns scheduled runs it would otherwise skip as captured,
with the open questions and held items listed in their final message, and
stages any that are missing (repeats only bump the existing entry).

**Earlier runs too.** `/pending` first catches up: it scans scheduled runs
from the last 30 days that were never checked (including runs from before
4.1.0 and runs the sweep already digested), stages what their final message
left open, and marks each run checked, so the scan happens once per run. A run
whose transcript is no longer on the machine cannot be recovered.

**One place to answer.** "What's pending on me" or `/pending` lists every open
item across days: questions, confirmations, task proposals, discussion points,
numbered and oldest first, each with its context and source. The owner
answers in one reply ("1 yes, 2 the second option, 4 skip"). Each answer goes
back to the skill that owns it and through that skill's review gates. The
daily briefing shows the open count and the top three. There is no scheduled
delivery: the queue waits until the owner asks.

**Used when answering.** A lookup about a person, decision or subject checks
the queue with one filtered call; an open question or confirmation about it
is named in the answer as unsettled. Nothing about the queue is loaded on
other turns.

**What TARS cannot see.** Calls and talks in person leave no trace. `context_gaps`
lists the few gaps that matter (a meeting with no notes, a passed date with no
sign of the work, a change with no reason, a matter gone quiet, sources that
disagree, a focus area close to its date), from data already loaded. Each
question says what TARS will assume. Without an answer it closes on its date as
`assumed`, which is never treated as a fact or written to a note. There are at
most `questions.per_day` (3) a day and one per person or subject. After two
ignored in a row, that kind is asked at most once a week, then less; you can turn
a kind off or reset it. "Worth knowing" notes are capped by `insights.per_day`
(2), and each needs evidence from two places and a next step.

**Aging.** After `queue.stale_days` (30) an unanswered item is asked again once
with its default; after as long again it closes as "no answer". A default is
applied on its own only when it is silent-tier; a confirmation never is.

## Focus areas and initiatives

The owner tracks two levels: focus areas (an outcome with a finish line, owned
or delegated, with a requester) and tasks. A `focus-areas` provider owns them
when connected; otherwise they are living notes in `memory/focus-areas/`.
Initiatives are long-running background: read from the `project-tracker` when
connected, otherwise an inferred theme. Initiative notes carry no status or
health, and there are no stale-initiative warnings. TARS never asks the owner
to classify one.

## Freshness

Freshness is computed from last activity, never entered (`freshness`). Ranking
fades with age. Stale items never appear in daily priorities; they come back
once a week in a "still relevant?" batch with any evidence of completion.
Nothing is closed automatically. Thresholds are `staleness.*` settings.

## Briefing: prepare and converse

A scheduled `prepare` run gathers, ranks and writes a draft, asking nothing.
The conversation has three passes, one question each: the assistant's read,
the owner's corrections and additions, the plan. No reply means nothing is
promoted. The weekly variant adds proposal triage, the still-relevant batch
and an understanding check of up to five beliefs (oldest or contradicted by
newer records first).

## Calibration

`learn calibrate` is a short conversation that writes the user model and the
working agreement after the owner reviews them. Every unattended run reads
both first.

## Scheduling

Jobs and times live only in the `schedule` setting. `scheduled_jobs` generates
each job's prompt (with the extension pre-flight and the unattended contract)
and tracks registrations in `_system/schedule-state.json`. Jobs are registered
through the `scheduler` capability; there is no expiry timer to renew.
With a board, two jobs are enough: `board-refresh` several times a work day and
`weekly-maintenance`, which includes the lint check. The plan lists older jobs
that repeat the same work and suggests a schedule; nothing changes without your
yes.

The weekly review lists runs, minutes and tokens per job when Claude's
transcripts are on the computer. Tokens are never estimated.

## Telemetry

Hooks record `session_start`, `session_end`, `session_compact`,
`skill_invoked` and `vault_write` events in `_system/telemetry/`. The test suite
fails when a session or skill event is missing.
