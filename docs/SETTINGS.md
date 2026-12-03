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

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `timezone` | string | system time zone | IANA time zone for dates and schedules |
| `user.name` | string | empty | How TARS addresses you |
| `user.role` | string | empty | Your role, used to frame briefings and drafts |
| `org.internal_domains` | list | empty | Email domains treated as internal (a priority signal, never a filter) |
| `org.manager` | string | empty | Your manager's people-note title |
| `people.one_on_one` | list | empty | People you meet one-to-one, or a pointer to where that list lives |
| `mail.read_budget.per_run` | int | 15 | Message bodies read per sweep run |
| `mail.read_budget.per_day` | int | 40 | Message bodies read per day |
| `sweep.caps.per_item` | int | 3 | Proposals staged from one source item |
| `sweep.caps.per_run` | int | 15 | Proposals staged per sweep run |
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
  briefing-prepare: "30 7 * * 1-5"     # cron, local time
  sweep: "0 9-17/2 * * 1-5"
```

`schedule` is the only place jobs and times live. Each entry is a five-field
cron string for a known job (`sweep`, `briefing-prepare`, `weekly-prepare`,
`weekly-maintenance`, `lint`) or `{cron, run}` for your own command.
`/welcome --setup-schedules` (or "set up my schedules") registers them
through the `scheduler` capability; while nothing is scheduled, SessionStart
says so once; change a time here and run it again.

## Rules for contributors

- A new per-user value is a new key here, added to the schema in
  `mcp/tars-vault/src/tars_vault/settings.py` and to this table.
- Defaults must not reveal anyone's environment: no names, domains, or
  connector ids. Empty is a valid default.
- Provider-specific values belong in a local extension's
  `settings.defaults.yaml`, not in the schema.
