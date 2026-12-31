# TARS Settings

Every per-user value lives in `_system/settings.yaml` in your workspace, or in
a local extension's `settings.defaults.yaml`. Skills, hooks, and the helper
never hard-code names, domains, time zones, schedules, or budgets.

`/welcome` writes an initial `_system/settings.yaml` with your time zone and
the keys below commented out. Edit the file directly; TARS reads it on every
call.

## Precedence

For each key, the first source that sets it wins:

1. `_system/settings.yaml` in the workspace
2. `settings.defaults.yaml` in an enabled extension
3. the default in the table below

Skills read settings with `mcp__tars_vault__read_setting`. Pass a full key
(`mail.read_budget.per_run`) or a prefix (`thinking`); omit `key` to read
everything. Each value comes back with its `source` (`workspace`,
`extension:<id>`, or `default`). Unknown keys and values of the wrong type
produce warnings; a value of the wrong type falls back to the default.

To change a setting, use `mcp__tars_vault__write_setting(key, value)` (only
when the owner asked). It checks the key and type, edits that one key in place
so comments and other keys stay as written, creates the file from the day-one
template when it is missing, backs up the old file and logs the change.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `timezone` | string | system time zone | IANA time zone for dates and schedules |
| `user.name` | string | empty | How TARS addresses you |
| `user.role` | string | empty | Your role, used to frame briefings and drafts |
| `org.internal_domains` | list | empty | Email domains treated as internal (a priority signal, never a filter) |
| `org.manager` | string | empty | Your manager's people-note title |
| `people.one_on_one` | list | empty | People you meet one-to-one, or a pointer to where that list lives |
| `people.direct_reports` | list | empty | People who report to you (people-note titles); their messages count as worth reading |
| `messages.scope` | list | empty | Chats TARS may read, added to the ones an enabled extension lists. With none in either place, TARS reads no chats |
| `mail.read_budget.per_run` | int | 15 | Message bodies read per sweep run |
| `mail.read_budget.per_day` | int | 40 | Message bodies read per day |
| `mail.read_budget.reserve` | int | 0 | Reads at the end of each day kept for the sweep; ad hoc reads (not `purpose=sweep`) cannot take them |
| `mail.read_budget.override_max` | int | 0 | Extra reads a day an override (with a reason, logged) may take past the limits; 0 disables overrides |
| `sweep.run_ttl_minutes` | int | 60 | How long an unfinished sweep run still claims its sources |
| `sweep.default_window_days` | int | 7 | How far back a source with no watermark is read on its first run |
| `capture.start_date` | string | install date | Date before which calendar and capture gaps do not count |
| `sweep.caps.per_item` | int | 3 | Proposals staged from one source item |
| `sweep.caps.per_run` | int | 15 | Proposals staged per sweep run |
| `tasks.tracking` | `auto` or `ask` | `auto` | `auto`: tasks that are clearly yours are tracked without asking, and anything unclear or involving money, people decisions or outsiders waits for your yes. `ask`: every task waits. Either way nothing reaches a tasks provider without a yes |
| `queue.stale_days` | int | 30 | Days an open question or confirmation waits before it is asked again once; after as many days again it closes as "no answer". 0 turns aging off |
| `queue.caps.per_run` | int | 10 | New questions and confirmations one run may add to the owner queue (separate from `sweep.caps`) |
| `queue.caps.open` | int | 50 | Open questions and confirmations the queue holds in all; 0 means no limit |
| `questions.per_day` | int | 3 | Questions a day about things TARS cannot see, such as a call or a meeting without notes; 0 asks none |
| `insights.per_day` | int | 2 | "Worth knowing" notes a day; 0 shows none |
| `questions.ask_at` | string | `16:00` | Time of day, in your time zone, from which the end-of-day questions are shown |
| `questions.outside` | string | empty | Where things happen that never get written down (calls, site visits), in your own words |
| `sweep.light_reads` | int | 5 | Message bodies read in one light board run, within the sweep budget |
| `board.review_limit` | int | 7 | Items in **Needs you** on the board; the rest waits below it |
| `board.auto_runs_per_day` | int | 6 | Runs a schedule or the page may start in a day; your own Refresh is never limited |
| `sessions.excluded_projects` | list | empty | Working directories whose sessions are never digested |
| `staleness.fresh_days` | int | 30 | Items active within this many days are fresh |
| `staleness.aging_days` | int | 60 | Upper bound for aging |
| `staleness.stale_days` | int | 90 | Upper bound for stale; older is expired |
| `schedule` | map | empty | Scheduled jobs and their times; empty means none |
| `thinking.default_stance` | `facilitator`, `partner`, `do-it-for-me` | `partner` | Default stance for think and ideate |
| `thinking.favorite_methods` | list | empty | Methods to offer first |
| `thinking.additional_methods` | list | empty | Your own methods (name, category, description) |
| `thinking.personas` | list | empty | Room voices: generic roles or your own personas |
| `thinking.reader_lenses` | list | empty | Reader lenses for document review |
| `thinking.idea_targets` | map | `quick: 10`, `deep: 30` | Idea-count targets per depth, for each diverge run (the collision engine counts per combo) |
| `research.query_budget` | int | 3 | Searches per evidence source (mail, chat, documents, wiki, tracker, directory) for one question |
| `research.freshness_windows` | map | `status: 14`, `metrics: 30`, `org: 90` | Days a fact of each kind stays fresh |
| `memory.host_auto_memory` | `off`, `on` | `off` | Claude Code's own auto-memory inside the workspace. `off` writes `autoMemoryEnabled: false` to the workspace's `.claude/settings.json`, so "remember this" goes to TARS memory |
| `availability.work_days` | list | `[mon, tue, wed, thu, fri]` | Days the owner normally works; away planning and weekly capacity use it |
| `handoffs.on_complete` | `offer`, `continue`, `stop` | `offer` | What a skill does at a checkpoint when the next step is known |

### Why these defaults

- **Host auto-memory off.** With Claude Code's own auto-memory on, requests
  like "remember this" were saved to the host's memory files instead of the
  workspace in acceptance runs; turning it off in the workspace routed them to
  TARS every time. Set `on` only if you want both.
- **Mail budgets.** Public estimates put an average knowledge worker at about
  117–121 received emails a day, of which roughly 10–20% need a reply or an
  action. The sweep triages on metadata and reads one body per candidate
  conversation, so a typical day needs 12–24 reads. With two sweeps a day, 15
  per run and 40 per day leave headroom for a heavy day without letting a
  runaway sweep spend tokens.
- **Proposal caps.** One email rarely carries more than three distinct asks;
  longer items are routed to the meeting workflow. 15 per run matches the mail
  budget plus chat and meeting sources.
- **Research budget.** A lookup is usually one search plus one or two
  refinements; three per source answers a status question with links while a
  broad question fanned out over six sources stays under twenty searches.
- **Tracking.** Asking before every task made the queue longer than the work,
  so clear items are tracked and listed once under "Picked up without asking".
  Tracking is private and can be undone, so a wrong pickup costs one reply.
- **Owner queue.** The owner reads the queue when they ask for it, not on a
  schedule, so a question gets a month before it is asked again and another
  month before it closes as "no answer". Ten new questions per run and fifty
  open keep a runaway run from burying the owner; repeats never count.
- **Questions and notes.** Three questions a day fit one end-of-day look, and
  every one is safe to ignore. Two notes a day keep "worth knowing" rare enough
  to be read.
- **Staleness.** 30/60/90 days follows the usual aging buckets and a monthly
  review cadence. Evidence on task decay is thin, so treat these as a starting
  point and tune them from your own weekly reviews.

Keys under `extensions.` are reserved for extensions and are not warned about.

## Example

```yaml
timezone: Pacific/Auckland
user:
  name: Alex Example
  role: VP Product
org:
  internal_domains: [example.com]
mail:
  read_budget:
    per_run: 5
schedule:
  sweep: "0 7,9-17/2 * * 1-5"         # cron, in the timezone setting
  briefing-prepare: "30 7 * * 1-5"
```

A number setting raised above its default with `write_setting` (pass `set_by`
to name the run or session) is listed in `sweep_state` status as
`settings_raised` until it is set back; restoring it is a silent step.

`schedule` is the only place jobs and times live. Each entry is a five-field
cron string for a known job (`sweep`, `briefing-prepare`, `weekly-prepare`,
`weekly-maintenance`, `lint`, `board-refresh`) or `{cron, run}` for your own command.
With a board, two jobs are enough:

```yaml
schedule:
  board-refresh: "30 7,12,15 * * 1-5"
  weekly-maintenance: "0 18 * * 0"
```

The first `board-refresh` of the day prepares it (and the week, on the first
work day); later ones are light and stop when nothing is new. It replaces
`sweep`, `briefing-prepare` and `weekly-prepare`. `weekly-maintenance` includes
the lint check, so it replaces `lint`. `scheduled_jobs(action="plan")` lists jobs
that overlap and suggests a schedule; yours changes only after your yes.
`/welcome --setup-schedules` (or "set up my schedules") registers them
through the `scheduler` capability; while nothing is scheduled, SessionStart
says so once; change a time here and run it again.

**Time zones.** Crons here are in the `timezone` setting. The host scheduler
runs crons in the computer's own zone, so `scheduled_jobs(action="plan")`
converts each one (`scheduler_cron`) and gives a one-line `title_note` such as
`08:00 America/Denver = 15:00 Europe/London`. When daylight saving moves the
offset between the two zones, the plan lists the job under `update` again from
`valid_until` on, and SessionStart reports it as pending. A cron that cannot be
written in the other zone (a day-of-month job that crosses midnight) is listed
under `problems` and not registered.

**Sweep and briefing.** `briefing-prepare` does not run a sweep: it drafts
from what the last sweep staged. Schedule a `sweep` shortly before it (as in the
example above), or use one custom job that runs both in order:
`morning: {cron: "15 7 * * 1-5", run: "/tars:maintain sweep, then /tars:briefing prepare"}`.

## Rules for contributors

- A new per-user value is a new key here, added to the schema in
  `mcp/tars-vault/src/tars_vault/settings.py` and to this table.
- Defaults must not reveal anyone's environment: no names, domains, or
  connector ids. Empty is a valid default.
- Provider-specific values belong in a local extension's
  `settings.defaults.yaml`, not in the schema.
