# Changelog

## v4.3.0 (2026-12-30)

The board becomes the main way to use TARS, updates cost far less, and setup guides you
one step at a time.

### Added

- **A review with an end.** "Needs you" holds seven items at most, each with why it is
  there. Go one at a time or select several; the rest waits below. The board says when
  you are through, and names any source it could not read in full.
- **New, Updated and "Since you last looked".** Only a changed date, person, time or
  choice, or a development with evidence, counts as news. New wording does not.
- **Ask, check, correct, add a follow-up** on any item. Answers appear on the item and
  stay in the history on the TARS page.
- **Receipts.** "In progress" shows what you asked for. A failure gives its reason and
  "Try again". A task in another tool counts as done only after that tool confirms it.
- **Meetings and 1:1s.** Purpose, last agreements, what to raise and who owes what. After
  a meeting, a box for notes; follow-ups come back for your yes.
- **What TARS cannot see.** At most three questions a day, each with what TARS assumes
  without an answer. An assumption is never saved as a fact. "Worth knowing" notes join
  at least two sources, two a day at most.
- **The TARS page** has past answers and results, what TARS watches, preferences, and what
  it has learned about you, which you can correct or make it forget.
- **Guided setup** that looks at what already works, continues at the first open step and
  proves each connection with one small read. For a tool without a connection, TARS
  helps to build one: new guide `docs/CONNECT-YOUR-TOOLS.md`.
- **Pictures** in the README and guides, made from invented data by
  `tests/board/screenshots.py`.

### Changed

- **Runs are sized by what is new.** The first run of a day prepares it. Later ones list
  the sources, compare, and stop when nothing changed. Unchanged items keep their text.
- **Two scheduled jobs are enough** with a board: `board-refresh` and
  `weekly-maintenance`. Your own schedule changes only after your yes.
- The page may start a run after a tap or when it is out of date, if you allow it. Six
  automatic runs a day at most (`board.auto_runs_per_day`); Refresh always works.
- Results made in Claude, such as a document or a processed meeting, are kept on the board.
- New settings: `board.review_limit`, `board.auto_runs_per_day`, `sweep.light_reads`,
  `questions.per_day`, `questions.ask_at`, `questions.outside`, `insights.per_day`.
- The README and guides are rewritten to be shorter and to start from what you can do.
- The plugin files no longer carry an email address; contact is through GitHub issues.

### Fixed

- `/welcome` did not read its own setup instructions and worked from a short summary, so
  setup skipped steps. It now reads the guide for each step first.
- Setting TARS up in the evening could count as the next day in the check for days
  without notes.
- A later run could wipe suggestions and people the first run had prepared.
- Undoing several taps at once could leave one of them closed for a moment.

### Updating

Update the plugin, restart Claude, then say "refresh my board". TARS publishes the new
page to the same address. Closed items, drafts, settings and extensions stay as they are.
Say "set up my schedules" to see the lighter schedule.

## v4.2.2 (2026-12-30)

The board is easier to read.

### Fixed

- **Board text was one unbroken block.** Descriptions everywhere on the board now
  show simple Markdown: bold, italic and code in every text, and paragraphs, lists
  and links in the longer ones. Points written as "(1) ... (2) ..." inside a
  sentence are shown as a list, also in items already on the board. Drafts stay
  plain text, ready to copy.
- The background of a question was cut at 600 characters, in the middle of a
  sentence. It now holds 2,000, and longer text ends between words with "…". A
  question that was cut is completed when a run asks it again.

## v4.2.1 (2026-12-24)

What you tap on the board now sticks.

### Fixed

- **Closed items came back.** An item that a run had enriched with detail
  reappeared as a new one after you closed it, because the detail no longer
  found its queue entry or task note. It now stays away, and undo brings it back
  with its detail. The same goes for items answered, approved or closed outside
  the board.
- A closed item came back when the next run changed its title, date, options or
  key. Only a new request (`asked_again: true`) reopens it now.
- An item from another task system is one item, whichever key a run gives it and
  whether or not the queue also holds it.
- A choice on work that is still open was asked again, or hid the work. The item
  now stays and shows what you chose.
- "Ask me later" now waits until the next day.
- Undo also withdraws the follow-up of an answer or a choice.
- A focus area you turned down or dropped came back under a slightly different
  name, or after a rebuild.
- A clash stayed marked at the top of the day after it was handled.
- A tap on an item that changed its id during a run was lost.
- Answered questions and approved tasks could be staged again from the same
  message, and closed tasks in other words. The helper now names the closed one,
  and takes `distinct: true` when it is a different ask.
- Edits to a draft were lost on reload. They are saved with the page, and "Use
  what TARS wrote" takes them back.

### Added

- **Linked tasks stay in step in both directions.** Closing one on the board
  closes it in your task system, also in a scheduled run: your tap is the
  approval for that one task. Finishing it there closes it on the board at the
  next refresh (`proposals(action="reconcile")` takes `done: true`).
- A tap that could not be carried out stays open and the board says so
  (`board(action="settle", failed={id: why})`), also when it waited over a day.
- `board(action="prepare")` returns `skipped` and `reused`, and takes `remove`.
  `board(action="status")` lists the `keys` in use and what was recently `closed`.

## v4.2.0 (2026-12-24)

The day board: one private page with your day, the people waiting on you, the
work you promised and what TARS did. And TARS stops asking permission to
remember your own work.

### Added

- **The day board** (`docs/BOARD.md`). Say "set up my board". Four pages (Day,
  People, Work, TARS), items that open in place with their story, choices and a
  draft to send yourself, one-tap **Handled** with undo, quick answers, a clean
  list for a 1:1, focus areas with a status you set, and a place to paste notes.
  It works on a phone, needs no other website, and is private to you.
- **Refresh on demand.** The button warns that it can take several minutes,
  shows the step it is on and says when it is done, when one source failed or
  when it stopped early. A draft you are editing is never replaced.
- A new board names one next step at a time and starts with a short look around.
- Skill `board`, command `/board`, helper tool `board`, and a `board-refresh` job
  that runs the sweep, the briefing draft and the board together.
- Queue items can say who owes them (`owed_by: "them"`) and which focus area they
  belong to (`area`). What a person clearly promised you is tracked too.
- **Tracking without approval, on by default.** A task that is clearly yours is
  tracked as soon as TARS notices it. The helper checks this: the item must say
  it is yours, that no money, people decision or outsider is involved, and carry
  the exact words and a source. Anything less waits for your yes. Tracking stays
  in the private queue: nothing reaches a tasks provider until you say so. New
  pickups show once under "Picked up without asking" in `/pending`.
- Setting `tasks.tracking` (`auto` or `ask`). Say "ask before tracking" to
  approve every task as before. After an upgrade, TARS says once that tracking
  is new and how to turn it off.
- `proposals(action="resolve")` decisions `track`, `done`, `handled` and
  `reopen`. `handled` closes any kind of item without judging it. `dismiss`
  takes a `reason` and a `note`.
- Queue items can carry `window` when there is no date. `list` takes
  `status="tracked"` and `status="active"`.
- Backups of the owner queue in `_system/backups/state/`: the latest copy and
  one a day for 14 days.

### Changed

- An item you closed does not come back from the same source. When a different
  message asks again it returns, says how you closed it, and waits for your yes
  if you had dismissed it.

### Fixed

- Asking to brainstorm names was often answered without the ideation skill. Its
  summary now covers brainstorming and naming.
- A damaged queue file was read as empty and then saved over, which lost the
  queue. It is now restored from the newest good copy, the unreadable file is
  kept, and `/pending` says what happened.
- Two runs changing the queue at the same time could lose each other's items.
  On macOS and Linux, changes now happen one at a time.

## v4.1.1 (2026-12-24)

### Changed

- `classify_file` matches a loose file to the initiatives in your own
  workspace, by title or alias. It used to carry one fixed keyword rule.
- `tests/validate-no-private-data.py` also checks the messages and author
  addresses of commits that are not on `origin/main` yet, against the local
  denylist. `--commits RANGE` checks any other range.
- The repository history was simplified, and retired planning documents were
  removed from it. If you have a clone, clone it again or reset it to
  `origin/main`.

## v4.1.0 (2026-12-17)

The owner queue. Unattended runs used to end with open questions and held
items written only in their own reply, so they scattered across scheduled
sessions and were forgotten. Now everything waiting on the owner is staged in
one private queue and answered in one place.

### Added

- `proposals` kinds `question` (something only the owner can settle) and
  `confirm` (a held fact: it replaces or contradicts a note, decides, or
  judges a person). Each carries `context`, `source_link`, `on_answer`,
  `options`, a `recommended` default, the owning `skill`, `default_tier`,
  `run_id`, `first_seen`, `last_seen` and `seen_count`. The same question
  staged by several runs, however worded, is one entry (`repeated`). Their own
  caps: `queue.caps.per_run` and `queue.caps.open`. They take any run label,
  not only a sweep run, and never go to the tasks provider.
- `proposals(action="pending")`: every open item across days, grouped
  (questions, confirmations, task proposals, discussion points), numbered,
  oldest first, with counts, the top three and a Markdown rendering; `limit`
  for the briefing. The numbering is saved, so `resolve` takes `numbers`.
- `proposals(action="resolve", decision="answer", answers={number: text})`
  records the owner's answers and returns each item's route (owning skill,
  target, what to do), applied through that skill's review gates. New
  decision `skip`. `promote` refuses questions; `answer` refuses tasks.
- Aging: `proposals(action="age")` re-asks an item once after
  `queue.stale_days` (default 30), then closes it as `no-answer`. Only an item
  whose default is silent-tier closes as `defaulted` and is returned in
  `apply_default`; a confirmation never is.
- `/pending` and "what's pending on me" (routed by core,
  `skills/core/references/pending.md`): catch up on earlier scheduled runs,
  list everything open and take the answers in one reply ("1 yes, 2 the
  second option, 4 skip"). No scheduled job: the queue waits until asked.
- Backfill: `session_digest(action="unstaged", days=30)` returns scheduled
  runs not yet checked, read or not, including runs from before 4.1.0, with
  the questions their final message left open; `checked(session_ids)` marks
  them done. `/pending` runs it first, so existing questions are absorbed,
  not only future ones.
- `proposals(action="list", query=...)`: the answer skill's one filtered
  call, which names an open question or confirmation about the subject as
  unsettled in the answer.
- Sessions safety net: `session_digest(action="list")` now returns scheduled
  runs it used to skip as captured live, flagged `check: "unstaged"`, with
  their final message, the `candidates` listed under an open-questions or
  held heading, and the `queue_line`. The sweep stages what is missing.
- Settings `queue.stale_days`, `queue.caps.per_run`, `queue.caps.open`.

### Changed

- Core "Unattended runs" and the scheduled-run prompt: stage every open
  question and held item through the helper; the last line is only "N added
  to your queue". Sweep, meeting, inbox, sync, worktrees, lint, tasks, learn,
  research, initiative, create and the room follow the same rule.
- The daily briefing shows "Pending on you": the open count and the top
  three. The weekly briefing and the converse pass triage the whole queue.
- Core card: the duplicated "Degradation" section folded into the messaging
  convention and wikilink rules tightened, to stay within the card budget.

### Upgrading

Run "set up my schedules" once so existing jobs get the new scheduled-run
prompt, then say "what's pending": the first run stages the questions left
by scheduled runs of the last 30 days.

## v4.0.4 (2026-12-05)

Fixes from a first unattended weekly review and from sweeps that were capped,
interrupted or run twice at once.

### Added

- `telemetry_rollup`: the telemetry rollup inside the helper, so weekly
  maintenance, the pattern review and the Monday briefing need no shell access
  to the plugin folder.
- `extract_text(path, max_chars, offset)`: plain text from a large saved tool
  result (HTML, JSON or text), in pages, for runs with no shell.
- `proposals(action="reconcile")`: compares open entries that carry a provider
  id with the provider items the agent read. Vanished ids are marked
  `orphaned`, never deleted; unknown provider items are listed; counts are
  reported. `proposals(action="duplicates")` reports likely duplicate pairs
  among open entries only, so both sides still exist.
- Sweep run claims: `sweep_state(action="start", sources)` refuses while an
  unfinished run on a shared source is younger than `sweep.run_ttl_minutes`
  (default 60), unless `acknowledge_active=true`; `status` lists unfinished
  runs and their ages.
- Read budget: `spend` takes a `purpose`; reads that are not part of a sweep
  cannot take the last `mail.read_budget.reserve` reads of the day. An
  `override` needs a `reason`, is logged in the run and the changelog, and is
  capped by `mail.read_budget.override_max`. `status` splits `reads_today` by
  run, source and purpose and reports `left_today`.
- `settings_raised` in `sweep_state` status: number settings raised above
  their default through `write_setting` (new optional `set_by`) and not yet
  restored.
- `triage kind=chat` takes an `allow` list of chat ids; other chats are
  skipped as `not_allowed`. Triage reports `no_watermark: true` and
  `default_window_days` (new setting `sweep.default_window_days`, 7) for a
  source with no watermark.
- Intake triage returns `stub` for a content-free session pointer left by
  older versions; inbox marks it processed, moves it and counts it.
- `context_gaps` returns `capture_start` (new setting `capture.start_date`,
  else the install date); calendar gaps start there.
- `housekeeping_state` accepts `note` in every section, `last_items_processed`
  and `last_batch_id` (inbox), `calendar_window` (last_sync), and
  `weekly_review`, `weekly_review_items`, `weekly_review_path` (last_run). Lint's
  `last_health_check` record is stamped with the plugin version.

### Changed

- `scan_secrets` classes every hit as `credential` (stored secrets, card
  numbers checked with the Luhn checksum, card security codes, tax ids) or
  `flagged_content` (sensitive-topic words), names every hit, and takes
  `class` to filter. The weekly review reports only credentials.
- `sweep_state(action="finish")`: health per source may be a string or
  `{status, ahead, note}`; `advance_exhausted=true` moves exhausted sources to
  their newest recorded item; a run that fell behind another writes no health
  for that source and reports `stale_run`; top-level `reads` and
  `reads_by_source` come from the read ledger, and caller `counts` keys that
  collide with computed ones are rejected (`counts_rejected`).
- `proposals(action="stage")` rejects a second entry with the same
  `external_id`, and links a provider id to an existing entry for the same
  source item instead of adding one.
- Weekly maintenance: findings are sorted into run now (one summary line),
  queue for the owner and wait for a named event; only actionable items are
  numbered, each marked with its group; reconcile runs before the duplicates
  check; lint findings from an older plugin version are ignored; the run is
  recorded in `last_run.weekly_review`. Maintain and lint use the same three
  groups.
- Calendar gaps collapse to one line when meeting recording is not connected.
- The daily briefing reads sweep health and says "covered by the sweep at
  TIME" instead of "not queried".
- The answer skill spends from the shared read budget before opening a body.
- Sweep and capture docs: `query "*"` for searches with no keyword, per-sender
  searches with a chat allow list, triage from the ~250-character summary,
  date-filtered search instead of whole-chat reads, token-sized budgets, and a
  `window_days` default in the capture-extension contract.


## v4.0.3 (2026-12-04)

Fixes found while running 4.0.2 in scheduled, unattended runs.

### Added

- `lint_scan`: runs lint's scanners (knowledge, schema, health, wikilinks,
  heal, hydration, secrets) inside the helper, so a scheduled lint completes
  every check without shell access to the plugin folder. `apply=true` runs the
  repair tier for wikilinks, heal and hydration; hydration counts are written
  to `_system/maturity.yaml`.
- `housekeeping_state`: lint and maintain record their own run state in the
  protected `_system/housekeeping-state.yaml`, one owned section at a time
  (`last_health_check`, `last_maintenance`, `last_sync`, `inbox`, `archive`,
  `last_run`, `tasknotes_title_backfill_done`); dates default to today.
- `scan_secrets(path=...)`: scans a workspace file or folder, or `"."` for the
  whole workspace, and returns file and line only, never the matched text.
- `sweep_state(action="record")`: marks decided items per source. Triage with
  `source` returns already-recorded ids as `seen`, and records `skip`
  decisions at once.

### Fixed

- Sweep watermarks can no longer skip items: `finish` refuses a watermark later
  than the newest item recorded for the source in that run (unless the source
  is passed in `exhausted`, and then never past the run's start), keeps the old
  one, and reports it in `watermarks_refused`. Health reports `ahead`, the
  items triaged but not decided. Hand-filled folder sources (`folders`) take no
  date watermark and report `unrecorded` from an id or count check.
- `last_session_at` follows real sessions: the SessionEnd hook stamps it (date
  only); scheduled runs do not count, so welcome-back still works.
- Chat triage counts results outside the declared scope (`out_of_scope`).
- Lint recorded `last_health_check` and the hydration counts with
  `update_frontmatter`, which refuses `_system/` files; it now uses
  `housekeeping_state` and `lint_scan(check="hydration", apply=true)`.
- The lint references still said repair renames schema-key synonyms and
  retired task keys; since 4.0.2 both go through the one `migrate_keys`
  decision.

### Changed

- Sweep reference, `docs/CAPTURE.md` and `docs/EXTENSIONS.md`: list oldest
  first from the watermark, record decided items, watermark = time of the last
  recorded item; a message search always carries a scoping filter (for the
  owner's chat with themself, sender and recipient both set to the owner).
- `docs/HOSTS.md`: which hosts can run plugin scripts, and the SessionEnd hook.


## v4.0.2 (2026-12-03)

Fixes found while upgrading a real 3.x workspace to 4.0.1.

### Fixed
- **Helper finds the workspace when the host passes `${TARS_VAULT_PATH}` unexpanded.** The literal text is treated as unset and the helper falls back to the working directory and the install pointer, as before; what was missing was the pointer itself on upgraded workspaces. The first call that passes `vault=` now records the pointer when none exists, the error says to pass `vault=`, and `/doctor` reports an unexpanded variable.
- **One YAML reader everywhere.** Frontmatter, system files, extension manifests, the registry, settings and the hooks all use a new stdlib reader (`yaml_lite`). It handles block scalars (`|`, `>`, with chomping), nesting at any depth, lists of mappings, scalars wrapped over several lines, flow collections and trailing comments, so the documented manifest's `summary: >-` and `activation: matched  # or "always"` read correctly and the registry no longer flattens. Quoted values unescape only `\"` and `\\`, so values written by older versions read the same.
- **Schedules respect the `timezone` setting.** `scheduled_jobs plan` converts each cron from the owner's zone to the scheduler's (`scheduler_timezone`, default the computer's zone) and returns `scheduler_cron`, a `title_note` and `valid_until` (the next daylight-saving change, after which the job shows up for update). Schedules that cannot be converted are reported in `problems`.
- **Repair records the installed version.** After the safe repairs, `plugin_version` (and `plugin_version_updated`) in `_system/install.yaml`, `_system/extensions.yaml` and `_system/housekeeping-state.yaml`, and the install pointer's version, are set to the installed plugin.
- **Session start upgrades the schema.** 4.0.1 said the schema upgrade ran at session start, but only `/doctor` ran it; the daily session-start repair now includes it.
- **`migrate_keys` plans against the upgraded schema**, so its plan is the same whether or not the upgrade ran first; applying runs the upgrade before touching notes.
- **Repair never rewrites notes.** `runtime_info(repair=true)` no longer bulk-renames keys; `/doctor` shows the `migrate_keys` plan and applies it only after the owner agrees.
- **`resolve_extension` sets `ambiguous` only for a capability or provider lookup** whose top candidates tie; several matches for a skill are normal and all load.
- **Wikilinks may contain em dashes, en dashes and ellipses.** Only curly quotes are rejected, and `format_wikilink` no longer adds a display pipe for typography-only differences.
- **Renames keep what older notes say.** `rename_note` and `merge_notes` rewrite a plain `[[Old Name]]` to `[[New Name|Old Name]]`; piped links keep their text.
- **`allow_protected_paths` works the same on every write tool.** `archive_note` now honours it, `replace_text` and `update_section` accept it, and the refusal names the dedicated tool and the flag.

### Added
- **`write_setting`**: set one key in `_system/settings.yaml`, type-checked, edited in place so comments and other keys stay, backed up and logged.
- **`uninstall_extension`** (`approved=true`): removes the registry entry, moves the folder to `archive/extensions/`, removes empty directories and drops the extension's fail-closed guards from the install pointer.
- **Always-on extensions reach the agent without hook context.** The helper's first successful reply in a session carries `session_digest`, `resolve_extension` returns `always_on`, and `/doctor` reports what the SessionStart hook last emitted. `docs/HOSTS.md` records which hosts show hook context.
- **Initiatives can be retired into a successor** with `supersede_note`, which sets `tars-superseded-by` (initiatives still carry no status).
- **Optional `availability` capability and `away_plan`.** An extension may provide the owner's away periods; briefing, weekly review and task review turn them into per-day facts with `away_plan` (capacity, zone changes, items due while away, preparation and catch-up days) and follow `skills/briefing/references/away.md`. New setting `availability.work_days`. The sweep never turns trip logistics into tasks.
- Docs: the sweep and briefing order in `docs/SETTINGS.md` (`briefing-prepare` drafts from the last sweep and does not run one).

## v4.0.1 (2026-12-03)

### Fixed
- **Existing workspaces now get the 4.0 schema.** Upgrading from 3.x left `_system/schemas.yaml` at its old version, so 4.0 types (focus areas, session logs, session digests) were never validated and retired 3.x keys were never flagged for migration. A new repair step (`upgrade_schema`, run at session start and by `/doctor`) brings the workspace schema up to the installed plugin's seed. It keeps the workspace's own additions (keys kept through key migration, extra enum values, custom types) and drops properties and values that only older seeds shipped, so key migration can retire them from notes. It writes only when the schema would change, after a backup, and logs the change.
- **CI runs the schema and secret checks on a scaffolded workspace**, since system files now ship from `templates/system/`.

### Added
- `mcp/tars-vault/src/tars_vault/data/schema-history.txt`: every property and enum value any shipped seed has contained, so the upgrade can tell a user's addition from a retired plugin key. `tests/validate-schema-history.py` fails when the seed gains entries the history lacks (`--write` regenerates it).

## v4.0.0 (2026-12-03)

### Added

- **Extension manifest fields.** `activation` (`matched` or `always`), `summary`, and `provides` (capability → tool patterns). `applies_to` accepts a list, a skill-to-modes map, or the older `{skills, modes}` form; modes rank matches but never exclude them. `owns.tags` accepts a string or a list.
- **Capability resolution order.** Extension `provides`, then `_system/integrations.md` preferences, then the tools registry. Results add `resolution` (`resolved`, `unresolved`, `ambiguous`) and accept older capability names as aliases. New core vocabulary: calendar, tasks, focus-areas, email, messages, meeting-recording, sessions, documents, project-tracker, wiki, people-directory, scheduler.
- **Installation settings.** `_system/settings.yaml` with a typed schema and the new `read_setting` helper tool. See `docs/SETTINGS.md`.
- **Install pointer.** `/welcome` registers `~/.tars/install.json` so hooks and the helper find the workspace from scheduled runs and other working directories.
- **Session digest** (at most 1,200 characters) listing the workspace, always-on extensions, the pre-flight rule, and recent hook errors.
- **Shared pre-flight block** in every skill and command, kept identical by `tests/validate-preflight.py`, plus `templates/scheduled-run-prompt.md` for scheduled jobs.
- **Advisory extensions warn instead of staying silent.** A provider call made before its advisory extension is loaded still runs, but the agent is told to load the extension first and the skip is counted in the next session digest.
- **Digest names governed tools** for `required` and `fail_closed` extensions, and prompts `/doctor` when the install pointer is missing or stale.
- **`/doctor` registers existing workspaces** for the install pointer (`runtime_info` with `register_install=true`).
- **Researched settings defaults:** mail reads 15 per run and 40 per day, proposals 3 per item and 15 per run, staleness 30/60/90 days (rationale in `docs/SETTINGS.md`).
- **Native write guard.** Host `Write`/`Edit`/`MultiEdit`/`NotebookEdit` calls into paths or tags owned by fail-closed extensions are denied.
- **`tests/validate-no-private-data.py`** and an extension contract suite in CI.
- **Knowledge model.** Living notes (`memory/**`, current truth, rewritten in place) and records (dated, append-only), with `tars-nature`, `tars-last-confirmed`, `tars-as-of`, `tars-supersedes` and `tars-superseded-by`. Fixed section templates per type under `sections:` in `schemas.yaml`. See `docs/KNOWLEDGE-MODEL.md`.
- **Write primitives:** `update_section`, `replace_text`, `rename_note`, `merge_notes`, `supersede_note`, `refresh_hub`, `snapshot_notes`, `detect_overlap`, `plan_note_migration`. Merges and supersession require `approved=true`.
- **Source authority** in core: user in session, live systems, living notes, dated records, correspondence, web. Older records that disagree are cited as history.
- **Maintain modes** `consolidate` and `migrate-memory`, each snapshot-first and one cluster per session.
- **`scripts/knowledge-lint.py`** (wired into `/lint`): dated headings in living notes, duplicate subjects, keys outside the schema, stale index, stray backups, unconfirmed living notes, missing schema.
- **Schema keys are enforced.** Writes to typed notes refuse `tars-` keys outside the type's schema; known synonyms (`tars-updated`, `tars-meeting-date`, ...) are renamed on write. Keys earlier versions wrote (`tars-archived-at`, `tars-staleness` on initiatives and decisions, transcript source fields, ...) are now in the schema.
- **`migrate_keys`** reconciles a whole workspace in one pass: synonyms renamed, `tars-name`/`tars-related` folded into aliases and the Related section, and one keep/drop/rename decision per remaining key (keep adds it to the workspace schema). Snapshot first.
- **Automatic repairs.** SessionStart re-indexes notes edited outside TARS (time-boxed) and, once a day, restores a missing schema, registers the install pointer, sweeps stray backups and counts keys outside the schema. `/doctor` runs every safe repair (`runtime_info(repair=true)`) and asks one keep/drop question for the rest.
- **`memory.host_auto_memory`** setting (default `off`): the workspace's `.claude/settings.json` turns Claude Code's own auto-memory off so "remember this" goes to TARS memory. The digest and runtime contract say the same.

- **Autonomy tiers and live capture.** Silent (logged, reversible), confirm and never tiers replace the blanket review rule; a working agreement can move classes between silent and confirm. Every session keeps a ledger of commitments, asks, decisions, corrections and preferences and shows at most one summary line per exchange.
- **Session markers and digest.** Hooks mark every Claude session on the machine in `inbox/sessions/` (through the install pointer; `sessions.excluded_projects` opts folders out). `session_digest` is the built-in `sessions` source: sessions captured live are skipped, the rest are read once and recorded in a daily session-digest record.
- **`maintain sweep`.** Unattended-safe collection from email, messages, meeting recordings, sessions and inbox files, each with a watermark. `sweep_state` triages on metadata (bulk, notification, announcement and copy-only mail is never opened), enforces a hard per-run and per-day read budget and one read per conversation, routes long transcripts to the meeting workflow, and records per-source health. A messages provider must declare its `scope`.
- **Proposals.** `proposals` is the owner's private queue of tasks and discussion points, capped per item and per run and de-duplicated; promotion needs the owner's reply. A tasks provider may declare `supports_proposed` and `supports_heartbeat`.
- **Focus areas.** New `focus-area` living note type and template (`memory/focus-areas/`): an outcome with a finish line, owned or delegated, with a requester. The initiative skill plans and reports focus areas.
- **Freshness.** `freshness` computes bands from last activity using the `staleness.*` settings; ranking fades with age, stale items wait for the weekly "still relevant?" batch, nothing closes automatically.
- **Briefing prepare and converse.** An unattended prepare run writes a draft; the conversation has three passes with one question each and persists nothing without a reply. Weekly adds proposal triage, the still-relevant batch and `understanding_check` (up to five beliefs, contradicted ones first).
- **`learn calibrate`.** Builds `_system/user-model.md` and `_system/working-agreement.md` (`write_profile`, after review); unattended runs read both.
- **`scheduled_jobs`.** Jobs and times come only from the `schedule` setting; generated prompts carry the pre-flight and the unattended contract.
- **Telemetry.** Hooks record `session_start`, `session_end`, `session_compact` and `skill_invoked`; a test fails when none are recorded. `docs/CAPTURE.md` describes the whole loop.
- **Research protocol** (`skills/core/references/research.md`). Evidence tiers by source kind; a status question checks the live system and recent correspondence before memory and answers with dates and links; one bounded subagent per source; `research.query_budget` (default 3 queries per source per question); what a run learns is reconciled on write.
- **Validators.** `tests/validate-skill-links.py` (every reference, repository path, core section and Markdown link resolves; nothing shipped cites a document outside the repository). `validate-harness-budget.py` now also checks every reference and resource file (12,000 characters), the description format, that no legacy protocol file remains, and that no skill names a model. `validate-preflight.py` checks that every subagent brief carries the extension instructions or says the main agent makes all provider calls. These, the framework-contract, docs, Phase 5/6 and smoke tests run in `tests/run-all.sh`, which the regression suite and release workflow run.
- **`docs/HOSTS.md`**: host differences by capability, in one place.
- **Note aliases resolve.** `resolve_alias` falls back to `aliases` in `memory/` frontmatter, so a renamed subject's old title still resolves.
- **`freshness` scopes** `focus-areas`, `tasks` and `workspace` (the default).
- **Method catalogs.** 55 critique and elicitation methods and 35 ideation techniques ship as data, served by the new `methods` helper tool: categories, a filtered list of at most 15, one method, or a category-diverse random draw. Listing a whole catalog is refused. Favourites, your own methods and new categories come from `thinking.*` settings; shipped catalogs are never edited.
- **Stances.** `think` and `ideate` run as facilitator, partner or do-it-for-me (`thinking.default_stance`), one prompt per message in the dialogue stances.
- **Pressure test (`think refine`).** Offers a few methods from fitting categories (reshuffle, list, proceed), runs the chosen one, and proposes changes; nothing changes until you accept, and each pass builds on the accepted version. Offered after a `create` outline, a `communicate` draft, a focus-area plan, a requirements draft, and before any decision is recorded. Unattended runs three methods and changes nothing.
- **The room** replaces the scripted council: voices with an incentive and a behaviour, from `thinking.personas`, your own personas, and simulated stakeholders built from people notes. Each simulated position is cited and labelled "(simulated)"; nothing is written to that person's note. You address, summon or dismiss voices; synthesis only when you end it.
- **Forge.** An interactive stress test: one question at a time with a current hypothesis, two voices per turn, honest exits (hardened, killed, clearer). The one-shot validation stays as the quick version.
- **Review lenses.** Adversarial, claims, structure and prose, and reader lenses (`thinking.reader_lenses`) run in parallel fresh contexts; the main agent verifies, grades, groups by root cause and routes findings, decisions first, and lists rejected findings with reasons. A separate red-team option gets only the conclusion and a search budget.
- **Ideation phases.** Diverge and converge are separate; narrowing uses one named convergence move. Idea-count targets come from `thinking.idea_targets`. The distant-domain collision engine is one technique among the catalog.
- **Requirements family in `create`:** brief, requirements document, PR/FAQ, options paper (hard gates apart from a re-weightable matrix, named runner-up, the strongest argument against the pick, the cheapest way to stay reversible, facts cited from the workspace), and a distillate generated from a session log.
- **Course correction and retrospectives** for focus areas: an evidenced trigger, exactly three options (adjust, roll back, re-scope) with effort, risk and viability, old/new changes and explicit approval; retrospectives with sourced findings, dispositions and lessons routed to `learn`.
- **Research discipline.** A plan gate before multi-source runs, effort presets, claim verdicts (verified, disputed, unverified, overturned), freshness windows by kind of fact (`research.freshness_windows`), contrary evidence and a staleness map, a stop-and-write valve, and a paste-ready prompt for outside research tools.
- **Session logs.** The new `session_log` helper tool keeps an append-only, atomically written log of each thinking session; any skill offers to resume an open one, artifacts are generated from the log alone, and `learn` reads closed logs.
- **What next.** A small workflow catalog (`skills/core/references/next-steps.md`) lets help recommend the next step from what already exists; skills hand off at checkpoints per `handoffs.on_complete`.
- **Skill evaluations** (`tests/evals/`): judgment-heavy skills are run against the bare model, a stripped variant (card only) and a rubric scored by a blind judge, plus trigger accuracy, on a fictional fixture workspace. `tests/validate-evals.py` keeps the cases complete in CI.

### Changed

- **Initiatives are background.** Initiative notes no longer carry `tars-status` or `tars-health` (retired; `runtime_info(repair=true)` drops them after a snapshot) and there are no stale-initiative warnings or context gaps.
- **Task age is computed.** `tars-age-days` and `tars-escalation-level` are retired; the escalation ladder that pushed old tasks up is replaced by `freshness`.
- **Scheduling has one path.** The host-specific scheduler special case, the CronCreate expiry timer and its re-registration notice, and the `cron_jobs` copy in housekeeping state are removed; SessionStart reports jobs in the `schedule` setting that are not registered, and says once when nothing is scheduled ("set up my schedules" routes to setup). The helper's tool modules load on first use, which keeps SessionStart well under its 300 ms budget.
- **Session stubs replaced.** PreCompact and SessionEnd no longer write `inbox/pending/claude-session-*.md`; they maintain the session marker instead.
- **Persona defaults** name think modes (`analyze`, `refine`, `room`, `forge`) instead of letters.
- **Skills rewritten to one canon.** Every skill card states the destination rather than the route, has a "summary. Use when the user says ..." description, attended and unattended variants instead of "ask before bulk", and detail in `references/`. The `legacy-full-protocol.md` files are gone; their rules live in the references that use them.
- **Weekly review is a journal record.** `maintain weekly` writes `journal/YYYY-MM/YYYY-MM-DD-weekly-review.md` (the sweep reads `inbox/pending/` as intake) and reads unattended lint records from `journal/YYYY-MM/YYYY-MM-DD-lint.md`.
- **Session self-evaluation** is restated in core: one closing question per session, logged to `_system/backlog/` only on a yes, de-duplicated by occurrence count. The backlog schemas accept every key the shared backlog template writes.
- **Briefing template** follows the 4.0 shapes (most important, proposals, weekly batches, draft status); the Monday daily briefing keeps the 7-day telemetry rollup.
- **Mobile guidance** describes capture into swept sources and reading prepared drafts. Model names, citations to outside documents and "the assistant does not run in the background" are gone from skills and docs.
- `commands/README.md` moved to `docs/COMMANDS.md` so it no longer registers as a command; the release inventory counts `skills/*/SKILL.md` and `commands/*.md`; `.mcp.json` points `PYTHONPATH` at the plugin root.

- `read_extension` pages large files (`offset`, `complete`, `next_offset`); an extension counts as loaded only when its instructions have been read to the end.
- `resolve_extension` returns every match and a `load` list.
- The provider-bypass guard applies whatever skill is active, ignores detection patterns, and skips tool-name endings shared by several servers.
- `SessionStart` no longer runs integration discovery; `refresh_integrations` runs in-process from the session's tools.
- Workspace system seeds moved from `_system/` to `templates/system/` so packaged installs receive them.
- `append_note` refuses living notes; memory updates in learn and meeting rewrite sections instead of appending dated blocks.
- Backups moved from `.bak` files beside notes to `_system/backups/` with retention (legacy `.bak` copies are moved, never pruned); every write refreshes the keyword index and logs to `_system/changelog/`.
- `create_note` honours `template`, stamps `tars-last-confirmed` or `tars-as-of`, errors when `schemas.yaml` is missing, and warns about keys outside the schema. `scaffold_workspace` writes `schemas.yaml`.
- Search excludes superseded notes and `archive/` (except transcripts) by default and annotates results with nature and dates. `rerank` reads BM25 as lower-is-better, ranks living notes first and drops the transcript boost.
- `entity_timeline` lists records only by default and flags superseded ones; answer, briefing and initiative use it for history.
- Frontmatter values starting with a YAML indicator (such as `[[Link]]`) are now quoted, so wikilink properties stay strings.
- Transcript formats are generic: `vtt`, `speaker-json`, `speaker-labelled`, `raw_text`.
- Examples, tests, and templates use fictional people and providers; no named product is a default source.

### Fixed

- `fix-wikilinks.py`, `heal-wikilinks.py` and `health-check.py --fix-prefixes` write through the local TARS helper (`tars_vault.script_writes`): protected and extension-owned notes are refused, prior versions go to `_system/backups/`, the index is refreshed and each change is logged. They no longer leave `.pre-v3.1-wiki-backup` or `.pre-migration` copies beside notes.
- Tag search, backlink checks and link rewrites skip `_system/backups/`, so de-duplication never matches a backup and a move never edits one.
- Backup pruning never removes moved legacy `.bak` copies.
- The brand pointer in communicate and create reads `_system/config.md` through `read_system_file` and caches with the protected-path flag; the old `read_note(file="config")` call never found the file.

### Removed

- `scripts/capability-classifier.py` and its YAML; classification lives in the helper's provider catalog.


## v3.7.3 (2026-06-16)

### Fixed

- **Slash commands reach their skill.** Command wrappers pointed at `skills/<name>/` relative to the session folder, which does not exist inside a workspace, so `/doctor` and the others ran without their skill. They now read `${CLAUDE_PLUGIN_ROOT}/skills/<name>/SKILL.md`.
- **Tests never touch the real install pointer.** The regression suite and helper tests use a throwaway `TARS_INSTALL_POINTER`; automatic pointer registration never replaces a pointer that names another live workspace.
- **Extension load acknowledgement works across Claude plugin mounts.** `PostToolUse` now recognizes TARS vault `read_extension` calls by normalized tool action and TARS/vault server identity instead of one canonical MCP tool name, so plugin-namespaced or hyphenated tool names can still unlock legitimate extension provider calls.


## v3.7.2 (2026-06-16)

### Added

- **Extension ownership enforcement.** Extensions can now declare an `owns:` policy for capabilities, workspace paths, tags, provider tools, and enforcement level. `tars-vault` blocks local writes to fail-closed owned state so externalized capabilities such as task stores cannot silently split across Markdown and a provider.
- **Provider bypass guard.** The `PreToolUse` hook watches provider MCP calls claimed by enabled extensions and denies required/fail-closed provider calls until the governing extension has been loaded in the session.
- **Direct command extension pre-flight.** Slash-command wrappers now name the generic extension pre-flight before handing off to workflow skills, so direct `/maintain`, `/tasks`, `/create`, and future command execution paths do not rely only on core routing.

### Changed

- **Extension runtime state is explicit.** `InstructionsLoaded` records the active skill and `read_extension` records loaded extensions in `_system/extension-runtime.json` so enforcement can distinguish loaded from bypassed extensions.


## v3.7.1 (2026-06-15)

### Changed

- **Extension discovery is a mandatory workflow pre-flight.** Core routing now requires `list_extensions`/`resolve_extension`/`read_extension` before a target skill's main workflow runs, and matched extensions force capability resolution before provider work is skipped.

### Fixed

- **Maintain no longer relies on implicit extension discovery.** Inbox and sync maintenance references now explicitly run extension pre-flight before scanning `inbox/pending/` or checking external drift.


## v3.7.0 (2026-06-14)

### Added

- **Workspace extension foundation.** TARS now has a workspace-only extension model for provider adapters, workflow playbooks, template packs, retrieval packs, and validation packs. Extensions live under `extensions/` in the user's workspace and are tracked by `_system/extensions.yaml`; the plugin root remains reserved for canonical framework code.
- **Extension helper tools.** `tars-vault` now exposes `list_extensions`, `validate_extension`, `resolve_extension`, `read_extension`, `scaffold_extension`, and `install_extension` so core skills can discover and load extensions through a deterministic path-safe boundary.
- **Extension architecture guide.** New `docs/EXTENSIONS.md` defines the path model, manifest contract, registry shape, resolver contract, conflict rules, authoring flow, and catalog-installation model.

### Changed

- **Fresh workspaces include extension state.** `/welcome` scaffolding now creates `extensions/` and `_system/extensions.yaml` so extension discovery never searches the local machine or infers paths from the dynamic plugin root.
- **Documentation and release guidance describe extensions.** README, Getting Started, Architecture, Catalog, Build, and command reference docs now explain when to use workspace extensions instead of adding new plugin skills or commands.

### Fixed

- **Plugin/workspace path separation is test-covered for extensions.** New tests reject plugin-root or absolute extension paths, require workspace-relative registry entries, and validate that catalog-installed extensions are copied into the workspace before use.


## v3.6.0 (2026-05-26)

### Added

- **Harness-first progressive disclosure.** `core`, `briefing`, `meeting`, `maintain`, `learn`, `think`, and `ideate` now load as compact router cards with mode-specific references. The original long manuals are preserved as legacy references, while always-loaded context stays lean.
- **Harness budget validation.** New `tests/validate-harness-budget.py` guards split skill cards and `CLAUDE.md` against prompt bloat.
- **Dynamic activity ledger.** `_system/activity-ledger.yaml` is now scaffolded as derived state and rebuilt by helper navigation tools. It tracks active file count, last-use signals, stale initiatives, overdue tasks, inbox pressure, and context gaps.
- **Markdown-native navigation tools.** `tars-vault` now exposes `workspace_map`, `context_gaps`, `entity_timeline`, `context_bundle`, and `archive_candidates` for bounded context packs without requiring a database runtime.
- **Harness-review maintenance references.** Weekly maintenance now has a review-gated harness health surface for routing misses, repeated workflow failures, unused aliases, prompt bloat, and instruction/implementation drift.

### Changed

- **Natural language is now the primary UI.** `/help` and core routing are workflow-first; slash commands remain shortcuts rather than the product surface users must memorize.
- **`/briefing` is adaptive by default.** Daily, weekly, re-entry, sparse-intake, and drift-aware briefings are inferred from workspace state. No new briefing flags are required.
- **SessionStart uses the activity ledger when available.** Startup guidance reads the tiny state capsule instead of doing broad scans, with legacy fallbacks for older workspaces.
- **Archival is lifecycle-aware.** Archive scans now use `tars-modified` / `tars-updated` / `tars-inbox-processed` dates, read both `tasks/` and legacy `memory/tasks/`, protect pinned/durable/active content, and route notes into typed archive folders.
- **Fresh workspaces include `tasks/` and typed archive roots.** `archive/inbox/`, `archive/tasks/`, `archive/people/`, `archive/initiatives/`, and `archive/notes/` are scaffolded alongside existing transcript archival.

### Fixed

- **Welcome-back guidance no longer points to `/briefing --catchup`.** Users can say "catch me up" or run `/briefing`; the briefing skill chooses the right posture automatically.
- **Archive dry-runs now show typed destinations.** `archive_note` reports paths such as `archive/people/YYYY-MM/<note>.md` instead of the old flat `archive/YYYY-MM/` bucket.

## v3.5.3 (2026-05-23)

### Added

- **`/ideate` skill — Open Collider bisociation engine for non-obvious idea generation.** A new skill and slash command that generates genuinely non-obvious ideas by colliding workspace context (initiative notes, product notes, decisions, meeting notes) with structurally distant knowledge domains. Based on Arthur Koestler's bisociation theory and the [Open Collider](https://github.com/CL-ML/open-collider) model; validated at 62% originality preference in blind LLM-judge evaluation and 4–13× geometric distance over vanilla brainstorming baselines.

  Core pipeline: (1) auto-constructs the ideation brief from vault context so the exec confirms rather than fills forms; (2) generates domain active-principle narratives (not keyword lists) from disciplines structurally distant from the project domain; (3) spawns isolated parallel subagents — one per reference-text × domain-set combo — to prevent cross-domain convergence; (4) scores every idea on 5 axes (structural originality, resistance to objection, thesis density, concrete grounding, cognitive load) with a threshold of 4.2/5 and drift-down to 4.0; (5) applies 4 mandatory curation filters (real collision? verifiable? non-trivial? project voice?) before showing anything to the exec; (6) presents a short, prioritized list with collision mechanism in plain language, strongest objection, and a concrete next step per idea.

  Three iteration strategies preserve continuity across sessions: Fresh (random distant domains), Deepen (new sub-specialties within families that produced loved ideas), and Refresh (new disciplines exhibiting the same causal mechanism as loved ideas). Domain family history and forbidden topics are tracked in `tars-domain-families` and `tars-forbidden-topics` frontmatter on the project note, so each session builds on the last.

  Ideas are expressed in the executive's domain vocabulary — source-domain jargon is translated at generation time, not after. Generic structural terms ("threshold", "feedback loop", "selection pressure") are used freely; specialized terms that have no plain-language equivalent may appear once with a short parenthetical.

- **Three new note types** with schema validation: `ideation-project` (project brief and domain history), `ideation-session` (per-session output), and `ideation-idea` (individual loved/liked ideas with collision metadata). Schemas added to `_system/schemas.yaml`; templates added to `templates/`.

- **Storage layout**: `contexts/ideation/[slug]/project.md` (persists across sessions), `contexts/ideation/[slug]/session-NNN.md` (session output), `contexts/ideation/[slug]/ideas/` (individual curated ideas), and a thin `journal/YYYY-MM/YYYY-MM-DD-ideation-[slug].md` daily-activity pointer.

### Changed

- **`/think` discover mode now offers structured escalation to `/ideate`** when discovery reveals the gap is generative (options not yet conceived) rather than analytical. The escalation packages the discovery output as the ideation brief seed, skipping Phase 0 brief construction. After ideation completes, the user is offered `/think validate` to stress-test the strongest idea.

- **Routing updated in `skills/core/SKILL.md`.** Ideation-specific signals ("non-obvious approaches", "what haven't we thought of", "going in circles on", "creative angles for") route to `/ideate`. Generic "brainstorm" alone still routes to `/think` (deep) for backward compatibility; the `/ideate` command is the explicit direct shortcut for returning users who know the workflow.

## v3.5.2 (2026-05-16)

### Added

- **TaskNotes plugin compatibility.** Tasks now write a `title` frontmatter field alongside the existing `tars-*` fields. This is the only structural change required for the Obsidian TaskNotes plugin (https://github.com/callumalpass/tasknotes) to display TARS tasks correctly: every other TaskNotes-relevant property (status, priority, due, scheduled, contexts, projects, dateCreated, dateModified, completedDate, blockedBy, the task-identifier tag, and the enum values for status/priority) is remappable in TaskNotes settings to TARS's existing `tars-*` keys and values, so no other TARS conventions changed. Non-Obsidian users benefit too — a frontmatter title is easier to read than a date-prefixed slug filename.
- **One-time title backfill in `/lint`.** Existing tasks without `title` are migrated automatically on the next `/lint` run: title is derived from the body H1 when present, otherwise from a de-slugified filename. Gated by `tasknotes_title_backfill_done` in `_system/housekeeping-state.yaml` so it runs exactly once per workspace. **Scheduled for removal in a later release** — once all installs have cleared the gate, both the `/lint` check and the housekeeping key should be deleted.

### Changed

- **Task schema bumped to 3.5.2** in `_system/schemas.yaml`: `title` added to `task.required_properties`. Task creation paths in `skills/tasks/SKILL.md` (Step 7) and `skills/meeting/SKILL.md` (post-extraction step) now emit `title` matching the body H1.

## v3.5.1 (2026-05-10)

### Fixed

- **Release workflow now ships a complete plugin.** `.github/workflows/release.yml` previously packaged its own zip that omitted `commands/`, `mcp/tars-vault/`, `hooks/`, `requirements*.txt`, the `mcpServers` field of `plugin.json`, and `.claude-plugin/mcp-servers.json`, while incorrectly bundling `_system/` (a user-workspace folder, not a framework asset). The workflow now invokes `build-plugin.sh` so the release artifact matches the canonical plugin layout, and runs `tests/validate-release-artifact.py` against the built zip so future drift fails CI.
- **`_system/guardrails.yaml` is parseable again.** The `api_key` and `password_assignment` block patterns used `["\']` inside a single-quoted YAML string, which prematurely closed the string and made the file unparseable to PyYAML. Replaced with the YAML-correct `["'']` so `health-check.py` can run its flagged-content sub-check and `/lint --fix-prefixes` can detect frontmatter pollution.
- **`scripts/health-check.py` and `scripts/scan-secrets.py` degrade instead of crash on a malformed `guardrails.yaml`.** Defensive parsing returns `None` and a diagnostic instead of a stack trace.

### Changed

- **Release pipeline now runs `scripts/regression-suite.sh` automatically.** The 9-scenario SessionStart matrix, adversarial probes, perf gate, notice-string lint, and QA-finding re-verifier are now release prerequisites, not optional local commands.
- **`tests/validate-templates.py` now actually parses YAML files** when PyYAML is installed, instead of relying on a key-shaped-string heuristic. Catches the class of escape-sequence bug above before it ships.
- **Lean cleanup follow-up.** Removed the dormant `validate_fixtures()` branch from `scripts/validate-schema.py`; the `tests/fixtures/` directory it scanned was retired in v3.5.0.

### Deferred

- Merging `scripts/fix-wikilinks.py` and `scripts/heal-wikilinks.py`: their concerns (bracket-artifact regex repair vs. fuzzy alias/distance resolution) are largely disjoint and `/lint` already chains them in the correct order. The duplication worth fixing is the shared frontmatter/quote parsing — a separate refactor.
- Deeper consolidation of frontmatter-pollution parsing with the schema validator: requires a shared parser contract and is out of scope for a point release.

## v3.5.0 (2026-05-08)

### Added

- **Session start now uses plain, state-aware guidance.** TARS avoids the old wall of setup jargon, suppresses repeated schedule and integration notices, shows empty-folder and welcome-back hints, and surfaces stale initiatives, overdue tasks, inbox items, version drift, and non-TARS frontmatter in user-facing language.
- **The local helper can read managed system files.** `read_system_file` returns parsed YAML for system settings while keeping traversal and unsupported file types blocked.
- **`/briefing --catchup` for sparse returners.** A new briefing mode produces a one-screen catch-up summary (gap days, overdue tasks, stale initiatives, recent journal entries) for users returning after a long absence. Triggered by the SessionStart welcome-back notice or invoked directly.
- **Frontmatter pollution is now detectable and fixable.** `scripts/health-check.py` finds notes with bare `pm:`/`status:`/`title:` style keys imported from outside TARS and can rename them to canonical `tars-*` equivalents through `/lint --fix-prefixes` (with originals preserved as `<name>.md.pre-migration`). Surfaced via SessionStart.
- **Obsidian views can be refreshed when stale.** `scripts/refresh-obsidian-views.py` detects views whose `# generated-by` stamp doesn't match the current plugin, backs them up to `_views/.attic/<timestamp>/`, and regenerates from current templates. `--keep-views` skips regeneration with a warning. Wired into `/welcome --enable-obsidian`.
- **Concrete `/welcome --setup-schedules` procedure.** The welcome skill now documents step-by-step scheduler detection (Cowork preferred, Claude Code fallback), idempotent registration of the four standard jobs, mutual-exclusion enforcement, and the housekeeping/install record updates. `--skip-schedules` permanently dismisses the SessionStart notice.
- **Exhaustive regression suite.** `scripts/regression-suite.sh` runs 7 layers — structural validators, MCP pytest, 9-scenario SessionStart matrix, 19 adversarial probes, perf gate (<300ms median), notice-string lint, and a 12-check QA-finding re-verifier — and writes a machine-readable report to `tests/regression/last-run.json`. Wired into CI on every PR.
- **`tests/test_notice_strings.py` string-lint.** Catches PRs that re-introduce raw shell commands, MCP tool names, internal yaml filenames, "cron" jargon, or phantom "step N" references in user-visible SessionStart notices.

### Fixed

- **Legacy migration support is retired from the active v3.5 framework.** Fresh workspaces stamp the live plugin version during setup; stale install records refresh without prompting users to run migration scripts.
- **Fresh seeds no longer claim to be on an old plugin version.** New workspaces stamp the live plugin version during setup instead of inheriting a stale migration state.
- **Workspace writes now fail closed.** MCP writes are blocked when the install record points at another workspace, unknown tool arguments are rejected, and automatic vault resolution no longer falls back to an arbitrary current directory.
- **Freeform note writes no longer create empty files.** `write_note_from_content` accepts full Markdown content or split frontmatter/body, rejects mixed shapes, and shares create-time schema validation.
- **Created notes are validated against workspace schemas.** Managed notes with missing required fields or invalid enum values now fail before anything is written, with `validate=false` available for intentional partial stubs.
- **Schema validation is no longer over-strict on freeform notes.** Notes without a `tars/<type>` tag pass through validation untouched (matching `write_note_from_content`'s "no template available" contract); only notes with an inferable entity type are checked against the schema.
- **Managed paths are protected.** Direct writes, moves, archives, and frontmatter updates are blocked for TARS system areas and generated views unless an internal maintenance flow opts in via the now-public `allow_protected_paths` argument.
- **Secret scanning catches more common tokens.** Slack, GitHub, Stripe, Twilio, SendGrid, Google, OpenAI, and Anthropic key patterns are now blocked.
- **Obsidian views carry a generated-by version stamp.** Newly scaffolded views include the plugin version so stale generated views can be detected later.
- **Empty-folder hint surfaces from any non-vault directory.** SessionStart now prompts `/welcome` whenever the resolved path lacks `_system/` — including when `TARS_VAULT_PATH` points at a folder with no workspace yet.
- **Stale-initiative detection uses `tars-modified` instead of filesystem mtime.** Backups, copies, and git checkouts no longer reset the staleness clock on real workspace data.
- **Plugin-self-checkout no longer pesters framework developers.** SessionStart silently skips the empty-folder hint when run from inside a `~/.claude/plugins/cache/...`, `~/.claude/plugins/marketplaces/...`, or repo with `.claude-plugin/plugin.json`.

## v3.4.4 (2026-05-07)

### Fixed

- **Installed `/welcome` no longer exposes missing skill-file lookups.** The command wrapper now tells Claude not to read packaged skill files from the user's workspace, so a fresh workspace does not show `note not found: skills/welcome/SKILL.md`.
- **Fresh setup closeout now gives a concrete first demo.** The welcome fallback and full skill both ask the user to paste or upload a meeting transcript, PDF/report excerpt, email thread, or rough notes so TARS can preview memory, journal, and task extraction before saving anything.
- **Slash commands are explained as optional shortcuts.** The welcome closeout now includes natural-language examples next to the most useful starter commands instead of leaving users to memorize command names.
- **Empty workspaces no longer get briefing as a starter suggestion.** Welcome now avoids recommending `/briefing` until the workspace has useful context, tasks, meetings, or integrations.

## v3.4.3 (2026-05-06)

### Fixed

- **Packaged helper registration now uses Claude's plugin manifest path.** The install artifact declares `tars-vault` directly in packaged `plugin.json` and ships a plugin-root `.mcp.json`, so Claude can register `mcp__tars_vault__runtime_info`, `mcp__tars_vault__scaffold_workspace`, and the rest of the local helper tools after marketplace install.
- **The local helper no longer requires a pip-installed MCP SDK.** `tars-vault` now falls back to a bundled stdlib MCP transport when the Python `mcp` package is unavailable, so marketplace users only need Python for first setup.
- **Installed plugin now includes command wrappers and MCP metadata.** The release package now ships `commands/` and `.claude-plugin/mcp-servers.json` so `/welcome`, `/start`, and the rest of the command surface route into TARS reliably after marketplace-style install.
- **Fresh setup is deterministic for Sonnet or stronger models.** `/welcome` is now a short setup contract that asks essential personalization questions, calls the deterministic scaffold tool, verifies `index.md`, `_system/install.yaml`, `_system/config.md`, `memory/`, and `inbox/pending/`, then offers an immediate demo with a transcript, report, email thread, or notes.
- **Setup failures now explain the local TARS helper, not raw tool plumbing.** `/welcome` and `/doctor` describe `tars-vault` as the one required local helper, keep Obsidian/calendar/tasks/email/Slack clearly optional, and give nontechnical recovery steps before technical details.
- **The first-run closeout now prescribes a concrete demo.** After setup, TARS asks the user to paste or upload a meeting transcript, PDF/report excerpt, email thread, or rough notes so it can preview memory candidates, journal notes, and tasks.
- **The installed runtime contract no longer carries stale Obsidian assumptions.** Shipped `CLAUDE.md` now states that the Markdown workspace is authoritative, Obsidian is optional, writes go through `tars-vault`, and uninitialized workspaces must route to `/welcome`.
- **Obsidian mode scaffolds views without changing the data model.** Headless setup creates the canonical portable workspace only; Obsidian setup creates the same workspace plus `_views/*.base`.
- **Release validation now tests the artifact users install.** New artifact validation extracts the built zip, verifies required packaged files, starts the packaged local helper over stdio, fails unless required tools are visible, runs scaffold from the extracted helper, rejects generic `knowledge/`, `projects/`, or `research/` setup folders, and checks the generated `index.md` for natural-language and inbox guidance.
- **Helper/tool contract gaps are closed.** `resolve_alias` and `runtime_info` are now real helper tools, semantic search accepts `limit` as well as `top_k`, and single-property `update_frontmatter` examples are supported.
- **Semantic-search dependencies are optional.** `requirements.txt` has no third-party requirement for first setup; `fastembed` and `sqlite-vec` live in `requirements-search.txt` and degrade to FTS-only when absent.

## v3.4.2 (2026-05-06)

### Fixed

- **Fresh setup now creates the real workspace.** `/welcome` now calls a deterministic MCP scaffold tool so `inbox/`, `memory/`, `journal/`, `archive/`, `_system/`, and root `index.md` are created in the selected workspace instead of relying on model-only folder creation.
- **First-run onboarding asks essential questions again.** The welcome flow captures name, role/title, company/team, first use case, persona, and workspace type before scaffolding, then offers a guided first demo with a transcript, report, email thread, or inbox file.
- **Plugin installs without an explicit `TARS_VAULT_PATH` no longer drift silently.** The MCP server now falls back to the Claude-selected working folder when the env var is unset or passed through as a literal shell variable.
- **Install records can be verified through MCP.** `_system/install.yaml` and other explicit non-Markdown system files can now be read through the shared MCP path resolver.
- **TARS path-qualified wikilinks work again.** The wikilink validator now allows TARS links such as `[[memory/people/alex]]` while still rejecting illegal characters inside each path segment.

### Added

- **Real-world smoke tests.** `tests/test_real_world_smoke.py` now validates fresh headless setup, Obsidian-mode setup, inbox/memory/index creation, MCP read/write/search, task references, archive guardrails, duplicate detection, secret scanning, FTS indexing, and semantic-search fallback behavior.

## v3.4.1 (2026-05-05)

### Added

- **Inbox-first onboarding.** Welcome, help, README, Getting Started, and Catalog now explain that users can drop transcripts, PDFs, decks, docs, screenshots, exports, and notes into `inbox/pending/` and ask TARS to process the inbox in bulk.
- **Deferred setup continuation.** `/welcome --continue-setup` and the natural-language request "continue TARS setup" resume people, initiative, integration, schedule, brand, maintenance, and Obsidian setup after the one-minute path.
- **Runtime doctor.** `scripts/doctor.py` checks Python, MCP importability, workspace path resolution, write permissions, and install-record consistency with cheap deterministic output.

### Changed

- **Natural-language-first cheat sheet.** The generated workspace `index.md` now states that slash commands are shortcuts and includes natural-language examples for every workflow.
- **Workspace terminology.** User-facing setup and docs consistently call the working folder a workspace, with a clear note that an Obsidian-enabled workspace is also an Obsidian vault.
- **Safer setup defaults.** Fresh setup now recommends `~/Documents/TARS Workspace`, shows the Claude-selected folder and active TARS workspace before scaffolding, and stops when the requested folder cannot be honored by the active MCP session.

### Fixed

- **Accidental `.claude` workspaces.** Hooks and doctor checks now warn or block fresh writes when the active workspace resolves under `~/.claude` without an explicit existing install record.
- **Self-learning documentation.** Getting Started now describes the supported observed-preference review loop without implying that proposals are auto-applied.
- **Stale index references.** Remaining user-facing `_index.md` guidance now points to search, `.base` views, or targeted workspace reads.

## v3.4.0 (2026-05-05)

### Added

- **Local Markdown workspace mode.** `_system/install.yaml` now records `workspace_type`, `workspace_path`, `obsidian_enabled`, and `obsidian_vault_path`, while preserving `vault_path` as a backward-compatible alias.
- **`/start` and `/help`.** New first-time demo and grouped help commands make TARS useful before integrations or Obsidian setup.
- **Coaching state.** `_system/maturity.yaml` now tracks restrained coaching, dismissed tips, milestone counters, and Daily Digest "Next useful thing" suggestions.
- **Example inputs.** Product, Engineering, and Sales paste targets support zero-setup evaluation.
- **Workspace validation.** `tests/validate-workspace.sh` provides a fast cross-cutting regression check.
- **Existing-user backfill script.** `scripts/migrate-install-record.py` adds local-workspace install fields to existing Obsidian installs without moving data.

### Changed

- **Progressive `/welcome`.** Setup now starts with folder, identity, persona, and workspace type, then defers integrations, people, initiatives, schedules, and Obsidian helper skills.
- **Obsidian is optional.** `/welcome --enable-obsidian` and `/welcome --disable-obsidian` switch the view layer without moving or rewriting existing data.
- **Docs and plugin metadata.** README, Getting Started, Architecture, Catalog, MCP README, and marketplace metadata now describe the Markdown workspace as the primary data model.

### Fixed

- **`search_by_tag` implementation gap.** The MCP tool now supports the `query` and `frontmatter` filters already used by skills.
- **Archive guardrails.** `archive_note` now checks recent backlinks and active task references, and supports `dry_run`.
- **Dead MCP modules removed.** Unused skeleton modules were deleted so the source tree no longer advertises incomplete paths.
- **FastEmbed first-run warning.** `/answer` now warns before the one-time embedding model download.

## v3.3.0 (2026-05-05)

**Design-efficiency release: doc-code alignment, token trimming, and mode removal.**

This release resolves documentation-implementation mismatches, removes the casual/standard engagement-mode bifurcation, consolidates redundant always-on token surface, and adds data-integrity safeguards for the alias registry and session stubs.

### Removed

- **Engagement modes (`standard` | `casual`).** The `mode:` field in `_system/install.yaml` is removed. All vaults now run the full pipeline and TARS adjusts automatically based on connected integrations. Migration `v3.3.0-remove-casual-mode.py` strips the obsolete field.

### Fixed

- **PostToolUse doc-code mismatch.** 18 incorrect claims across 8 skill files and the hooks README incorrectly stated that the `PostToolUse` hook writes to the daily note, changelog, or deduplicates backlog issues. In reality, it only emits `vault_write` telemetry events. All skills now explicitly write daily-note summaries and changelog entries via `mcp__tars_vault__append_note`.
- **Session-stub coalescing.** `pre-compact.py` and `session-end.py` now check for existing stubs with matching `(session_id, calendar_day)` before writing, preventing duplicate stubs when both hooks fire for the same session.

### Added

- **Alias registry rebuild migration (`v3.3.0-rebuild-alias-registry.py`).** Recomputes `_system/alias-registry.md` from entity-note `aliases:` frontmatter. Existing manual-only entries are preserved in a `## Manual entries` section for user review.
- **Lint empty-review skip gate.** Scheduled lint runs that find zero Critical, Warning, or Auto-fixable findings skip writing the review file entirely and emit a `lint_clean` telemetry event. Prevents inbox clutter from clean-vault nightly runs.

### Changed

- **CLAUDE.md token reduction (~1,190 tokens, ~13%).** The duplicated MCP tools table, key constraints enumeration, and routing table were replaced with compact pointers to canonical definitions in `skills/core/SKILL.md`.
- **Decision frameworks catalog relocated.** The full framework catalog (12 frameworks) moved from `skills/core/SKILL.md` (always-loaded, ~260 tokens) to `skills/think/manifesto.md` (loaded on demand when `/think` is invoked). Core retains a one-line pointer.
- **Banned phrases table compacted.** 12-row table replaced with grouped-by-category format (~100 tokens saved).
- **Session self-evaluation rewritten (Phase 5).** Session-end self-evaluation now uses structured criteria instead of freeform reflection.
- **ARCHITECTURE.md, GETTING-STARTED.md, CATALOG.md** updated to reflect casual-mode removal and v3.3 version.

### Migration

Existing v3.2 vaults: run `python3 scripts/run-migrations.py --vault <path> --apply` to apply `v3.3.0-remove-casual-mode` and `v3.3.0-rebuild-alias-registry`. Both migrations are safe and reversible.

---

## v3.2.1 (2026-05-04)

**Patch — fix hook and MCP server paths that break on spaces in directory names.**

Paths containing spaces (e.g. `Library/Application Support/`) caused all six plugin hooks to fail at launch because `${CLAUDE_PLUGIN_ROOT}` was not quoted in the shell command strings inside `hooks/hooks.json`. The unquoted expansion split the path into multiple shell arguments, breaking the `python3` invocation.

### Fixed

- **`hooks/hooks.json` — quote `${CLAUDE_PLUGIN_ROOT}` in all hook commands.** All six hook entries (`SessionStart`, `InstructionsLoaded`, `PreToolUse`, `PostToolUse`, `PreCompact`, `SessionEnd`) now wrap the expanded path in double quotes so paths with spaces are treated as a single argument.
- **`.claude-plugin/mcp-servers.json` — updated comment to v3.2.1.**

## v3.2.0 (2026-05-03)

**Persistence, cold-start, wikilink hygiene, and self-improvement plumbing.**

A round of foundational work: every onboarded user can produce a useful day-1 briefing, broken backlinks stop accumulating and existing ones get repaired, the cron-fired weekly job actually has work to do, and observed preferences accrue without manual restating. Casual users who only use TARS for occasional decks/drafts/brainstorms are explicitly supported via a `mode: casual` toggle that gates review queues and weekly cron registration.

### Added

- **Persistent install record (`_system/install.yaml`).** Vault-specific record carrying `vault_path`, `installation_id`, `persona`, `mode`, `plugin_version`, and timestamps. Hooks consult it on every session start to detect a moved or duplicated vault and refuse silent writes.
- **Persona templates (`templates/personas/`).** Seven starter profiles — product-leader, sales-customer-facing, delivery-pm, data-science-lead, architect-staff-eng, support-ops-lead, engineering-manager — each ~1.5 KB with `tars-config-defaults`, `tars-taxonomy-tags`, `tars-briefing-sections`, `tars-default-mode`. The wizard reads the chosen persona and applies its defaults to `_system/config.md` and `_system/taxonomy.md`.
- **Engagement modes (`standard` | `casual`).** Casual mode skips Step 5 rounds 3-4 in welcome, registers only the daily-briefing cron (opt-in), and suppresses staleness/drift/curator proposals on session start. Power-user behavior is the default.
- **Wikilink discipline (forward correctness).** New MCP tool `mcp__tars_vault__format_wikilink(text, kind)` resolves raw text into an Obsidian-safe wikilink via the alias registry and vault file lookup. Status taxonomy: `resolved`, `disambiguation_needed`, `new_entity`, `error`. Skills MUST use this instead of hand-forming `[[...]]`.
- **Wikilink discipline (write-side rejection).** `create_note`, `append_note`, `write_note_from_content` reject content payloads containing wikilinks with smart quotes or Obsidian-illegal characters. The `pre-tool-use` hook runs the same scan as defense-in-depth.
- **Wikilink retroactive repair.** `scripts/fix-wikilinks.py --repair-broken` scans every wikilink, classifies into `auto_safe` / `needs_review` / `unresolvable` buckets, and `--apply` only acts on `auto_safe`. The other two buckets surface via `/lint --actions wikilinks`. The four-pattern bracket repair from v3.1 is preserved.
- **`_views/broken-links.base`** — Bases view over notes with broken-link counts.
- **40 KB body cap + `tars-` prefix enforcement at the hook layer.** `pre-tool-use` rejects oversized bodies on non-chunking write tools (pointing the caller at `append_note`) and rejects non-prefixed frontmatter keys outside the reserved set (`tags`, `aliases`) unless `allow_user_properties=true`.
- **SessionStart banner.** Composes install-mismatch warning, legacy-vault notice, stale `tools-registry.yaml` notice (24h TTL), and unregistered-cron notice (parses `_system/housekeeping-state.yaml` cron_jobs block).
- **Session-summary stubs.** `pre-compact` and `session-end` write `inbox/pending/claude-session-<ts>.md` with frontmatter so `/maintain inbox` surfaces sessions next time.
- **Telemetry rollup script (`scripts/telemetry-rollup.py`).** Stdlib aggregator over `_system/telemetry/*.jsonl`. `--days N` (default 7), `--format text|json`, `--since`/`--until` window overrides. Aggregates events-by-type, skills loaded, vault writes by destination, retrieval source-tier mix, miss signals, daily totals. Single source feeds `/briefing` weekly footer + `/maintain --weekly`.
- **Active `/lint --actions` mode.** Materializes fixable findings as a numbered queue. Two surfaces: inline for interactive users, `inbox/pending/weekly-review-YYYY-MM-DD.md` for cron-fired callers. Subsets: `wikilinks`, `patterns`, `curator`.
- **Weekly maintenance job (`/maintain --weekly`).** Cron-fired Sunday 18:00 (registered by `welcome` Step 7 in standard mode). Pipeline: telemetry rollup → `_system/changelog/`, backlog auto-grouping, `/lint --actions`, `/learn --review-patterns` proposals, curator + persona-drift proposals, materialize the weekly review file, update housekeeping-state cooling-off timestamps.
- **Briefing weekly-rollup footer.** `/briefing` calls the rollup script in text mode on the configured weekday (default Monday) and appends the output. Degrades silently on script error or zero-event windows.
- **User model (`templates/user-model.md`).** Single living note (~5 KB cap) capturing observed preferences distinct from declared config: BLUF tolerance, decision speed, default skill, meeting cadence, recurring concerns, vendor sentiment, observed skill mix. Updated passively by `/learn` Mode C when patterns repeat ≥3× in 14 days.
- **Workflows (`templates/workflows.yaml`).** Vault-owned saved multi-step routing aliases. Created only on user approval of pattern proposals from `/maintain --weekly`. `core` consults the registry before default routing.
- **`/learn --review-patterns` (Mode C).** Detects candidate patterns from telemetry, returns proposals to either an inline numbered list or to `/maintain --weekly`'s review queue. Honors `tars-pinned-fields` and `pinned: true`.
- **Vault-side staleness curator (`scripts/archive.py --check workflows`).** Workflow-staleness check (60 days unused) and memory-staleness check honoring `tars-pinned: true`. Always archive, never delete. Surfaced via `/lint --actions curator` and `/maintain --weekly`.
- **Persona-drift detection.** Inside `/maintain --weekly`, runs only when ≥30 days of telemetry exist and the cooling-off window (14 days) has elapsed. Compares observed skill-mix signature against persona expectations and proposes a switch when drift exceeds threshold.

### Changed

- **Routing rules.** `core` now consults `_system/workflows.yaml` (workflow-alias expansion) and `_system/user-model.md` (observed-preference soft defaults) before default fallthrough. Declared config in `_system/config.md` always wins on conflict.
- **Wikilink discipline paragraph in `core`.** New mandatory subsection. One-line pointers added to `meeting`, `learn`, `communicate`, `briefing`, `initiative`, `answer`, `tasks`.
- **Welcome wizard restructured.** New Step 1.5 (persona + mode pick), Step 2b writes `install.yaml`, Step 5 skips rounds 3-4 in casual mode, Step 6 skips weekly-schedule prompts in casual mode, Step 7 registers `tars-weekly-maintenance` cron in standard mode.
- **Lint check table.** New rows: install-record health, observed-vs-declared drift, user-model staleness, workflows registry health.
- **Maintain weekly mode** is now a real pipeline; the v3.1 Step 4 telemetry-rollup-as-journal-note was removed in favor of `scripts/telemetry-rollup.py` and `/lint` ownership of telemetry-derived findings.
- **Stdlib YAML parser** in `tars_vault/_common.py` now correctly recognizes nested-mapping keys that contain hyphens (e.g. `tars-bluf-level:`).

### Removed

- **`.claude/skills/defuddle/`.** Not central to any of the seven personas; URL ingestion (rare) falls back to `WebFetch`. References in `welcome`, `CLAUDE.md`, `maintain`, and `tests/smoke-tests.py` were also removed.
- **Two legacy `obsidian-cli` direct examples** in `core` and `meeting` replaced with `mcp__tars_vault__*` equivalents.

## v3.1.1 (2026-04-18)

**Patch — make the `tars-vault` MCP server actually work.**

The v3.1.0 release shipped the Python MCP harness as a Phase-1a skeleton: `run_stdio()` instantiated a `Server` object but never entered the request loop, so the process exited immediately on launch and Claude Code reported the server as failed to connect. 13 of 17 tool handlers raised `NotImplementedError`. This release lands real, minimal-but-correct implementations so `/tars:*` skills can function end-to-end.

### Changed — `mcp/tars-vault/`

- **`server.py` — real request loop.** `run_stdio()` now wires `list_tools` and `call_tool` handlers against the MCP Python SDK's `Server` + `stdio_server`, returns `InitializationOptions(server_name="tars-vault", server_version="3.1.1", ...)`, and blocks on `server.run(read, write, init_opts)`. Tool dispatch runs synchronous handlers via `asyncio.to_thread` and wraps all exceptions so a bad handler can't kill the server.
- **`_common.py` (new).** Stdlib-only frontmatter parser + serializer supporting scalars, flow/block lists, and one-level nested mappings — the subset TARS frontmatter actually uses. No PyYAML runtime dependency.
- **`tools/read_note.py`** — reads a note, returns parsed frontmatter + body + path.
- **`tools/create_note.py`** — writes a new note with schema-light validation; rejects non-tars-prefixed keys unless `allow_user_properties=true`; refuses to overwrite unless `overwrite=true`.
- **`tools/write_note_from_content.py`** — alias of `create_note` (template-free path, resolves issue-obsidian-template-not-configured).
- **`tools/append_note.py`** — appends with automatic 40KB chunking (resolves issue-obsidian-append-large-content).
- **`tools/update_frontmatter.py`** — upserts or deletes frontmatter keys; same prefix-enforcement as `create_note`.
- **`tools/search_by_tag.py`** — walks the vault, parses frontmatter, matches exact tag or (with `prefix_match=true`) tag prefix.
- **`tools/archive_note.py`** — archives into `archive/YYYY-MM/` with guardrails: refuses if note carries a durable tag (`tars/decision`, `tars/org-context`) or `tars-archive-exempt: true`, unless `force=true`. Uses `move_note` internally so wikilink refs follow.
- **`tools/move_note.py`** — moves a note and rewrites path-qualified wikilinks (`[[folder/old]]` and `[[folder/old|alias]]`) across the vault.
- **`tools/classify_file.py`** — path-based classifier for the Organization Engine. Rule set covers resumes, walkthroughs, meeting prep, initiatives, research/strategy/roadmap, and screening-interview-CV docs; falls through to `contexts/misc/` at low confidence.
- **`tools/detect_near_duplicates.py`** — three similarity signals (content SHA-256, normalized filename, body-prefix hash) with cluster reporting.
- **`tools/resolve_capability.py`** — reads `_system/integrations.md` preferences + `_system/tools-registry.yaml` discovered state; prefers connected servers, falls back to declared, returns `unresolved` with reason when nothing covers a capability.
- **`tools/refresh_integrations.py`** — shells out to `scripts/discover-mcp-tools.py` and returns the updated registry path.
- **`tools/scan_secrets.py`** — stdlib-only guardrail loader + matcher; classifies content as `clean`/`warn`/`block` against `_system/guardrails.yaml`.

### Changed — `scripts/`

- **`fix-wikilinks.py` — real implementation.** Applies the four regex transforms documented in the v3.0 → v3.1 migration runbook (`[[[[X]]|X]]` → `[[X]]`, `[[[[X]]|Y]]` → `[[X|Y]]`, `[[[X|Y]]` → `[[X|Y]]`, defensive `[[[[X]]` → `[[X]]`). Writes per-file `.pre-v3.1-wiki-backup`. `--skip-dirs` defaults to `.git,.claude,.obsidian,archive`. Honors the PRD §26.15 migration-script contract (clean-worktree check before `--apply`).
- **`discover-mcp-tools.py` — real implementation.** Reads `.mcp.json`, classifies servers via a short-name hint table + command/URL regex, probes `claude mcp list` status when available, and emits a `_system/tools-registry.yaml` with capability coverage, transport, and ttl.

### Added — tests

- **`mcp/tars-vault/tests/test_tools.py`** — 14 stdlib-only unit tests covering the write path (create/read/append/update), search, classify, dedupe, move+wikilink-rewrite, archive guardrails, capability resolution, and secret classification. All pass.

### Known remaining gaps (v3.2 candidates)

- No dedicated `resolve_alias` tool; alias lookups still route through `search_by_tag` + direct read of the alias-registry markdown. Adequate for v3.1.1 skill prose, but a single-call tool would tighten the read path.
- `discover-mcp-tools.py` only probes `claude mcp list` for connection status — it does not invoke each server's `tools/list` to enumerate tool names. The `tools:` arrays in the generated registry are empty; capability coverage comes from the short-name hint table alone.
- `fix-wikilinks.py` is regex-only; it does not consult the alias registry to propose canonical targets for unresolved links. The ~247 broken links surfaced after the v3.0 → v3.1 wikilink repair remain broken until v3.2 adds auto-stub creation.

## v3.1.0 (2026-04-17)

**TARS 3.1: Harden, simplify, and extend — hooks, MCP wrappers, hybrid retrieval, office productivity**

### Phase 8 — Docs (§8)
- **CLAUDE.md**: version bump to v3.1. New "Write interface: `tars-vault` MCP tools" section documents all `mcp__tars_vault__*` tools. Skill roster adds `/lint`. Startup checks re-ordered around the SessionStart hook + integration-registry refresh + Anthropic-skills probe. Key constraints expanded: `mcp__tars_vault__*` mandate, provider-agnostic resolve_capability rule, office-delegation rule, nuance-capture rule. Vault structure block updated (telemetry, search-index, embedding-cache, tools-registry, search.db). Template + script blocks reflect the Phase 7 consolidation.
- **README.md**: version-agnostic intro broadened with retrieval, integrations, office-delegation, nuance-capture bullets. Architecture-at-a-glance adds `hooks/` and `mcp/tars-vault/`. Documentation map links to the new Migration / Release / Mobile guides.
- **ARCHITECTURE.md**: renamed to "TARS 3.1 Architecture". New "Three operations" framing paragraph. Repo-layout block adds `.mcp.json`, `mcp/tars-vault/`, `hooks/`, `scripts/githooks/`, `archive/historical/`, `docs/`, `requirements.txt`. Runtime-layers section gains explicit "Write interface", "Hooks", "Retrieval", "Integration (provider-agnostic)", and "Office output" sub-sections. State/schema layer documents the v3.1 additions (`tools-registry.yaml`, `telemetry/*.jsonl`, `search-index-state.json`, `search.db`). Template layer lists the consolidated `briefing.md` and `backlog-item.md`. Added "What's new in v3.1" section covering all 10 strategic bets. Retrieval section rewritten with the hybrid tier-A / tier-B priority.
- **GETTING-STARTED.md**: prerequisites add Python 3.10+ and `tars-vault` MCP server. Installation section adds the `pip install -r requirements.txt` step and sets the zero-office-libs expectation. Integrations section rewritten around the capability-preference map and `resolve_capability`. New "First semantic search — FastEmbed model download" and "Office output prerequisites" subsections. `/lint` added to "Your first workflows".
- **New `docs/MIGRATION-v3.0-to-v3.1.md`**: 9-step user-executed migration runbook (backup → integrations-v2 migration → wikilink fixes → search-index build → githooks install → `/welcome` refresh → `/lint` pass → cron registration → verification). Rollback, duration, known-issues sections included.
- **New `docs/RELEASE-v3.1.0.md`**: user-executed release runbook (authorship guards, pre-release verification, retroactive tag backfill, version bump, CHANGELOG finalization, commit, build, tag, merge, push). Zero-Claude-attribution enforced via the installed git hooks.
- **New `docs/MOBILE-USAGE.md`**: Claude Remote Control setup + daily use + troubleshooting + security for iOS / Android. Matches §26.14 outline — Pro/Max plan + launchd keepalive + mobile mic-first workflow.

### Phase 7 — Consolidation and cleanup (§7)
- **Repo cleanup (§7.1)**: 6 legacy rebuild docs (`TARS_REBUILD_FOUNDATION.md`, `TARS_V2_REBUILD_PLAN.md`, `TARS_V3_REBUILD_PLAN.md`, `TARS_V3_INSTANCE_MIGRATION_PLAN.md`, `MIGRATION_HANDOFF.md`, `REBUILD_HANDOFF.md` — ~197 KB) moved from the repo root into `archive/historical/`. They were already untracked via `.git/info/exclude`, so no git history was rewritten.
- **Template consolidation (§7.2)**: `templates/daily-briefing.md` + `templates/weekly-briefing.md` → single `templates/briefing.md` with `tars-briefing-type: daily|weekly`. `templates/issue.md` + `templates/idea.md` → single `templates/backlog-item.md` with `tars-backlog-type: issue|idea`. Skills (`briefing`, `learn`, `meeting`) and `_system/taxonomy.md` updated to reference the merged templates. Net: 17 templates → 15.
- **Script consolidation (§7.4)**: `scripts/scan-flagged.py` merged into `scripts/health-check.py` as a `flagged_content` sub-block (markers, unmarked sentiment, stale-flag count). `_system/guardrails.yaml` header, `tests/smoke-tests.py` required-scripts list, `skills/lint/SKILL.md`, and `skills/welcome/SKILL.md` updated to point at the consolidated script. Net: 13 scripts → 12.
- **Validator hardening**: `tests/validate-scripts.py` now treats imports wrapped in `try/except ImportError|ModuleNotFoundError` as optional (§26.2 "graceful degrade path"), which unblocks the 6 pre-existing YAML-fallback scripts without loosening the pinned-deps allowlist.
- **Commands readme (§7.5)**: new `commands/README.md` documents the 12 command-to-skill mappings; the thin wrappers remain in place pending end-to-end verification of Claude Code skill auto-registration (narrow-path per §26.18 — retirement deferred).
- **`.mcp.json` project defaults (§7.6)**: repo-root `.mcp.json` now declares the `tars-vault` MCP server entry (stdio transport, `python3 -m tars_vault`, `PYTHONPATH=mcp/tars-vault/src`), alongside the existing `filesystem` server.
- **Doc counts synced**: `README.md` and `ARCHITECTURE.md` framework-inventory summary sentences updated to reflect 13 commands / 12 scripts / 15 templates.
- **Deferred (documented in `docs/HANDOFF-NOTES.md`)**: deep skill-body trimming to the ≤300-line target (meeting, welcome, think, learn, briefing), retirement of the 12 thin command wrappers, shared-validator extraction into `scripts/lib/validators.py`.

### Phase 5 — Backlog fixes + state self-healing (§5)
- **Brand auto-load (§5.1)**: new `templates/brand-guidelines.md` with `tars-brand: true` flag. `/communicate` gains a mandatory Step 0 that resolves the active brand (via `_system/config.md`.`tars-active-brand` or a `search_by_tag(tag="tars/brand")` filtered on the frontmatter flag) and caches the chosen file for future sessions. `/create` Step 2 performs the same resolution and forwards the brand-file path to the render skill.
- **Framework self-state (§5.2)**: `scripts/sync.py` grows a `compute_hydration()` helper and a `--hydration` flag that returns live counts of people / initiatives / decisions / journal / task notes. `/briefing` (daily + weekly) now sources its System-status line from the live count rather than the drifting `_system/maturity.yaml`. The "Level 2 (15 people, 42 meetings)" artifact is gone; `/lint` owns the `maturity.yaml` repair per the updated check-table row.
- **Task lifecycle (§5.3)**: `_system/schemas.yaml` gains optional fields `tars-blocked-by`, `tars-age-days`, `tars-escalation-level` on the task schema (plus `tars-category`, `tars-completed`, `tars-completed-by`) and `tars-brand` / `tars-draft-status` on a new `context-artifact` schema. `/tasks` manage-mode sort is now escalation-aware (level 3 → 2 → 1 → 0, then overdue, then due-date, then priority). `/lint` owns the computation of `tars-age-days` / `tars-escalation-level` on its nightly pass with 30d / 60d / 90d thresholds.
- **Telemetry + reflection (§5.4)**: `hooks/_common.py` gains `append_telemetry()`. `hooks/post-tool-use.py` emits `vault_write` events for successful `mcp__tars_vault__*` mutations. `hooks/instructions-loaded.py` emits `skill_loaded`. New `_views/skill-activity.base` queries `tars/telemetry-rollup` notes; `/maintain sync` now produces the 14-day rollup note that populates the view. New `/lint` rules: memories-saved-but-never-re-read and tasks-created-but-never-transitioned.

### Phase 6 — /create office-productivity upgrade (§8.10)
- **Orchestrator rewrite**: `skills/create/SKILL.md` rewritten as a 9-step orchestrator — capability probe → intake → brand auto-load → context gathering → format selection → content-first markdown draft → review → delegate render → verify + companion + telemetry. Renders delegate exclusively to Anthropic's first-party `pptx`, `docx`, `xlsx`, `pdf`, `web-artifacts-builder` skills. TARS ships zero office-format libraries.
- **Structural templates**: new `templates/office/` with content-outline templates (`deck-executive`, `deck-narrative`, `deck-technical-review`, `spreadsheet-kpi-dashboard`, `spreadsheet-roadmap`, `doc-decision-memo`, `doc-project-status`, `html-board-update`) plus a README documenting the delegation split. Each template is plain markdown with `{{placeholder}}` fields.
- **Companion-note contract (§26.13)**: `/create` Step 8 writes the per-artifact `.md` companion under `contexts/artifacts/YYYY-MM/<slug>.md` with `tars-companion-of`, `tars-generated-by`, `tars-brand-applied`, `tars-source-data`, SHA-256, etc. Schema updated (`companion` in `_system/schemas.yaml`) to cover all office companion fields and the `html` original-type value.
- **`/welcome` pre-flight addition**: the onboarding flow now probes which Anthropic first-party skills are available in the host Claude Code install and persists the result in `_system/config.md.tars-anthropic-skills`. `/create` reads this at session start instead of reprobing per invocation. `/welcome` also offers to scaffold the first brand file from `templates/brand-guidelines.md`.
- **New validator**: `tests/validate-phase5-6.py` asserts brand-auto-load plumbing, hydration flag, task-lifecycle fields, telemetry hook wiring, office templates presence, `/create` step markers, and the absence of any reintroduction of a custom office MCP.

### Phase 4 — Hybrid retrieval + meeting nuance pass (§6)
- **Hybrid retrieval index**: `scripts/build-search-index.py` now builds FTS5 (Tier A: `memory/**`; Tier B: `journal/**`, `archive/transcripts/**`, `contexts/**`) plus a `sqlite-vec` vector layer over Tier B with `BAAI/bge-small-en-v1.5` (384-dim) embeddings via FastEmbed. Incremental SHA-256 state at `_system/search-index-state.json`; bounded 10-minute runs; graceful FTS-only fallback when FastEmbed or sqlite-vec is unavailable.
- **MCP search tools implemented**: `mcp__tars_vault__fts_search` (keyword, tier+source filters), `mcp__tars_vault__semantic_search` (hybrid 0.7 semantic + 0.3 FTS, scope by journal/transcripts/contexts/all, optional date filter), `mcp__tars_vault__rerank` (deterministic score-based rerank with recency + source boosts).
- **Meeting nuance pass (Step 7b)**: new sub-step inserted in `skills/meeting/SKILL.md` between summary and persistence. Spawns a Haiku sub-agent with the verbatim PRD §26.8 prompt to capture notable phrases, contrarian views, specific quotes, unusual terms, strong emotional statements, and missed numbers/dates. Rendered as `## Notable phrases & perspectives` in the journal entry. Telemetry: `meeting_nuance_captured` or `meeting_nuance_failed`. Never blocks the pipeline.
- **Test surface**: `mcp/tars-vault/tests/test_search_index.py` — 18 stdlib-only unit tests covering tier classification, chunking, FTS round-trip, tool contracts (no-index / missing args / fallback), and rerank ordering + boosts.
- **Dependency guard**: `tests/validate-scripts.py` now recognizes the PRD §26.2 approved deps (`mcp`, `fastembed`, `sqlite_vec`, `tars_vault`) alongside stdlib.

### Migration

Existing v3.0 vaults migrate via the user-executed runbook at [docs/MIGRATION-v3.0-to-v3.1.md](docs/MIGRATION-v3.0-to-v3.1.md) — snapshot → integrations-v2 → wikilink cleanup → search-index build → git-hooks install → `/welcome` refresh → `/lint` pass → cron registration → verification. Schema additions are backward-compatible; no v3.0 frontmatter shapes break.

### Release runbook

User-executed release steps are documented at [docs/RELEASE-v3.1.0.md](docs/RELEASE-v3.1.0.md). Mobile access via Claude Remote Control is documented at [docs/MOBILE-USAGE.md](docs/MOBILE-USAGE.md).

## v3.0.0 (2026-03-22)

**TARS 3.0: Obsidian-native rebuild — complete architecture redesign**

### Architecture
- **Obsidian-native**: All vault mutations via `obsidian-cli` (create, append, property:set, search). No direct filesystem writes for content.
- **Bases replace indexes**: 15 live `.base` query files replace all hand-maintained `_index.md` files. Zero drift, always accurate.
- **Schema-validated frontmatter**: All TARS notes use `tars-` prefixed properties validated against `_system/schemas.yaml` (14 entity types).
- **Vault-first runtime**: The deployed Obsidian vault is the runtime source of truth. The repository is the framework source and packaging surface.
- **Tag-driven filterability**: Hierarchical `tars/` tags on all managed notes for reliable search and base filtering.

### New capabilities (10 real-world issues addressed)
- **Transcript format detection + mandatory calendar check** (Issue 1): Meeting processing always queries calendar even when transcript provides a date. Multiple-choice confirmation for ambiguous matches.
- **Task review UX** (Issue 2): All task extraction presents numbered lists with selection syntax (`all`, `1,3,7`, `all except 4`, `none`). No silent task creation.
- **Ask don't assume** (Issue 3): Core principle — multiple-choice questions, max 3-4 per round, always check vault first, always include skip option.
- **File organization + companion files** (Issue 4): Non-markdown files get companion `.md` notes with metadata. Maintenance auto-organizes user-added files by date.
- **Quick capture / screenshot processing** (Issue 5): Multimodal image analysis with calendar context inference for screenshots captured during meetings.
- **Transcript-linked fallback lookup** (Issue 6): Transcripts archived with bidirectional journal links. Answer skill falls back to raw transcript when summaries lack detail.
- **Check before writing** (Issue 7): Knowledge inventory before all extraction — NEW/UPDATE/REDUNDANT/CONTRADICTS classification prevents stale overwrites.
- **Negative statement capture + cleanup** (Issue 8): Sentiment detection with inline flags. Periodic maintenance review with numbered removal. `flagged-content.base` view.
- **Self-evaluation backlog** (Issue 9): Auto-detected framework errors logged to `_system/backlog/issues/` (deduplicated). User ideas captured separately. `backlog.base` view.
- **Scheduled execution** (Issue 10): CronCreate for daily briefings, weekly briefings, and maintenance. Cron self-check at every session start.

### Added
- `_system/` directory: config, integrations, alias-registry, taxonomy, kpis, schedule, guardrails.yaml, maturity.yaml, housekeeping-state.yaml, schemas.yaml, changelog/, backlog/
- `_views/` directory: 15 `.base` files (all-people, all-initiatives, all-decisions, all-products, all-vendors, all-competitors, recent-journal, active-tasks, overdue-tasks, stale-memory, inbox-pending, all-documents, all-transcripts, flagged-content, backlog)
- `templates/` directory: 15 Obsidian templates (person, vendor, competitor, product, initiative, decision, org-context, meeting-journal, daily-briefing, weekly-briefing, wisdom-journal, companion, transcript, issue, idea)
- `commands/` thin wrappers retained for explicit slash-command invocation in the v3 framework
- `scripts/validate-schema.py`: Schema validation against schemas.yaml with PyYAML fallback
- `scripts/scan-flagged.py`: Negative sentiment scanner for people notes
- `scripts/health-check.py`: Rewritten for v3 schema, broken links, alias consistency, staleness
- `scripts/scan-secrets.py`: Rewritten for v3 guardrails.yaml format
- `scripts/sync.py`: Rewritten for v3 meeting journals, memory freshness, task drift
- `scripts/archive.py`: Rewritten with guardrails (never archive backlinked or task-referenced notes)
- `tests/smoke-tests.py`: 13-point verification suite
- `tests/fixtures/`: 6 schema validation fixtures (valid + invalid examples)
- `CLAUDE.md`: Vault-level agent configuration for v3
- Architectural decisions and deviation notes recorded during the rebuild
- `.claude/skills/`: obsidian-cli, obsidian-bases, obsidian-markdown, json-canvas, defuddle skill references

### Changed
- **All 12 skills rewritten** for Obsidian-native operation (core, welcome, learn, tasks, meeting, briefing, answer, maintain, think, communicate, initiative, create)
- **Name resolution**: 3-layer system (Obsidian aliases → context-aware registry → search fallback) replaces flat `replacements.md`
- **Inbox processing**: Simplified to pending/processed (no processing/failed intermediate states)
- **Think modes**: All 5 modes (A-E) check existing vault knowledge before analyzing
- **Communication drafting**: Loads stakeholder memory, checks for flagged negative content
- **Documentation set refreshed**: README, GETTING-STARTED, ARCHITECTURE, BUILD, CATALOG, and contribution docs now describe the actual v3 runtime model and release flow
- **Repository cleanup**: Removed duplicate legacy `.claude-plugin` payload trees, obsolete helper scripts, and stale release artifacts that were not part of the active v3 plugin

### Retired from the active runtime architecture
- `_index.md` files: Replaced by `.base` live queries
- `reference/` as runtime control plane: Replaced by `_system/`
- Manual index rebuilding as the primary query model: Replaced by live views and schema-driven note structure

## v2.2.0 (2026-02-19)

**Framework audit: efficiency, consistency, and automated validation**

### Added
- **Documentation consistency validator** (`tests/validate-docs.py`): 5-check validator catching stale skill references, provider-name leaks, count drift, archival tier terminology, and empty changelogs. Prevents semantic drift between docs and implementation.
- **CI integration for doc validation**: `validate-docs.py` added to `.github/workflows/validate.yml` with change detection for documentation files (ARCHITECTURE.md, README.md, GETTING-STARTED.md, CHANGELOG.md, CATALOG.md, reference/**, skills/**, commands/**, scripts/**).
- **Universal constraints in core skill**: 9 cross-cutting rules (date resolution, wikilink mandate, name normalization, task verification, integration constraints, index-first pattern, no-deletion, journal persistence, frontmatter compliance) now defined once in core and referenced by all skills.
- **Maintain skill developer reference**: Internal procedures for health-check.py, rebuild-indexes.py, and archive.py documented in ARCHITECTURE.md for maintainers without inflating the active skill.
- **CONTRIBUTING.md**: Consistency checklist for skill/script/protocol/integration/version changes, plus local validator run instructions.
- **Maintenance breadcrumbs**: HTML comments in core and maintain skills pointing to validate-docs.py and CONTRIBUTING.md.
- **Help metadata**: Added `purpose`, `use_cases`, `scope` help metadata to all 8 skills that were missing it (core, learn, think, maintain, welcome, initiative, create, communicate).
- **Name resolution protocol** (core skill): Cascading resolution for ambiguous and unknown names. Uses calendar attendees, transcript context, and memory files before asking the user. Batch clarification minimizes interruptions.
- **Health mode auto-fix** (maintain skill): Deterministic issues (decision file renames, index orphan removal, index rebuilds) are now auto-fixed instead of only suggested. Non-deterministic issues still presented to user.
- **Inbox name pre-resolution** (maintain skill): Names across all pending transcript files are resolved in a single pass before sub-agents spawn, ensuring consistency and preventing redundant user queries.

### Changed
- **Skill efficiency (~400 lines reduced)**: Deduplicated shared protocols across skills by referencing core definitions. Consolidated 3 inbox sub-agent templates into shared pipeline + type-specific processing. Streamlined maintain skill health/rebuild modes to script invocation with fallback references. Trimmed per-skill absolute constraints to unique-only (universal constraints in core).
- **workflows.md**: Rewrote all 8 workflow entries to use v2.2 skill names and reflect current pipeline architecture (was using v1.x names like `process-meeting`, `extract-tasks`).
- **ARCHITECTURE.md**: Fixed sub-agent descriptions to match actual implementations, corrected token baseline count, fixed script count (10→11), removed duplicate lines in workspace structure, corrected runner.sh reference.
- **README.md**: Fixed archival tier names from "active/warm/cool/archived" to canonical "durable/seasonal/transient/ephemeral".
- **welcome skill**: Updated command references (`/daily-briefing`→`/briefing`, `/process-meeting`→`/meeting`), replaced nonexistent `create-shortcut` skill reference with Cowork shortcut mechanism.
- **shortcuts.md**: Replaced `create-shortcut` skill reference with manual setup instructions.
- **answer skill**: Replaced hardcoded provider names (`eventlink`, `remindctl`) with generic language per provider-agnostic principle.
- **CHANGELOG.md**: Fixed wrong file path for getting-started guide (was `reference/getting-started.md`, corrected to `GETTING-STARTED.md`).
- **ARCHITECTURE.md help schema**: Aligned documented schema with actual implementation (`purpose`, `use_cases`, `scope`).
- **Script count**: 10→11 (added update-reference.py in v2.1.0, corrected in docs).
- **Meeting skill pipeline reorder**: Calendar lookup now runs before speaker name resolution so attendee lists inform the resolution cascade.
- **Meeting skill name resolution**: Enhanced from assumption-based inference to the core name resolution protocol with user clarification for remaining ambiguities.
- **Learn skill**: Both memory and wisdom modes now check for name ambiguity before processing. Unresolved names block extraction to prevent incorrect memory entries.
- **Health mode output**: Split into "Auto-fixed" and "Manual action required" sections. Deterministic fixes executed automatically, ambiguous issues presented to user.
- **Health mode constraint**: Expanded auto-fix scope from "only replacements" to include deterministic file renames, index orphan removal, and index rebuilds.
- **Version**: 2.1.0 → 2.2.0

---

## v2.1.0 (2026-02-19)

> Bumped from v2.0.1


## v2.0.1 (2026-02-10)

> Bumped from v2.0.0

### Added
- **Task creation verification**: All task creation paths (meeting, inbox, tasks skills) now include mandatory post-creation verification via `list_reminders`. Prevents silent failures where tasks are reported as created but never appear in the task manager.
- **Reference file update mechanism**: New `scripts/update-reference.py` surgically updates workspace reference files when the plugin is updated, preserving user customizations (name replacements, KPI definitions, schedule items). Three merge strategies: `full_replace`, `section_merge`, `additive_merge`.
- **Maintain update mode**: New `/maintain update` mode checks workspace reference files against the installed plugin version and applies updates with user confirmation.
- **Plugin version tracking**: `scaffold.sh` now writes `plugin_version` to `.housekeeping-state.yaml` at install time. Used by update-reference.py to detect stale workspaces.
- **Wikilink validation**: Inbox sub-agent templates now read memory indexes before creating wikilinks. Unverified names are flagged and added to replacements.md with placeholders.

### Changed
- **Inbox sub-agent templates**: Expanded from thin bullet-point templates to structured 6-step pipelines with memory index reads, speaker resolution, calendar lookup, structured report sections, wikilink validation, and task verification.
- **Inbox result collection**: Three-way handling (ok/partial/error) replaces binary ok/error. Partial status captures items where the journal was saved but task creation or memory extraction had issues.
- **Inbox file-move ordering**: Files are now moved from pending to processing as a batch before any sub-agents are spawned (prevents race conditions).
- **Task skill Step 6**: Now requires checking each `create_reminder` tool response before counting a task as created. New Step 7 calls `list_reminders` for post-creation verification.
- **Meeting skill Sub-agent A**: Task extraction template now includes response checking and `list_reminders` verification with `creation_unverified` tracking.
- **Integrations.md Tasks section**: Added verification requirement constraint.
- **Script count**: 9 → 10 (added update-reference.py)

---

All notable changes to the TARS framework are documented in this file.

Format follows [Keep a Changelog](https://keepachangelog.com/). Version numbers follow [Semantic Versioning](https://semver.org/).

---

## v2.0.0 (2026-02-08)

**Architecture overhaul: skill consolidation, integration abstraction, automated housekeeping, and enterprise distribution**

### Breaking changes
- Consolidated 28 skills into 12 (7 background skills merged into single core skill, workflow skills merged by domain, 2 composite skills absorbed)
- Reduced 23 commands to 11 thin wrappers matching consolidated skills
- Renamed `/setup` to `/welcome` with progressive onboarding
- Replaced pipe-delimited index tables with YAML format
- Replaced hardcoded Eventlink/remindctl references with provider-agnostic integration registry
- Skill help metadata changed from flat string to structured object (purpose, use_cases, invoke_examples, common_questions, related_skills)

### Added
- **Skill consolidation**: core (7→1), meeting (2→1), tasks (2→1), learn (2→1), think (5→1), initiative (2→1), maintain (3→1)
- **9 automation scripts**: health-check.py, rebuild-indexes.py, scaffold.sh, sync.py, archive.py, verify-integrations.py, scan-secrets.py, bump-version.py (all Python stdlib only)
- **Provider-agnostic integration registry**: category-based design supporting http-api, cli, and mcp provider types
- **Progressive welcome flow**: 3-phase onboarding (instant setup, first win, background learning) replacing 4-round interrogation
- **YAML-based indexes**: improved editability and parseability over pipe tables
- **4-tier content archival**: durable/seasonal/transient/ephemeral with automatic expiry
- **Batch processing inbox**: inbox/pending → processing → completed/failed with isolated sub-agent processing
- **Sub-agent parallelization**: meeting (task extraction || memory extraction), think deep mode (validation || executive council), briefing (calendar || tasks || memory)
- **Automated daily housekeeping**: session-start check triggers maintenance scripts if not run today
- **Inline help metadata**: structured help objects in all skill YAML frontmatter
- **Sensitive data guardrails**: script-based scanning (scan-secrets.py) with configurable patterns in reference/guardrails.yaml
- **CI/CD pipeline**: GitHub Actions for PR validation (validate.yml) and auto-release (release.yml)
- **Test suite**: 6 validation scripts + test runner with dynamic test selection
- **CATALOG.md**: leadership adoption document for enterprise distribution
- **Maturity model**: reference/maturity.yaml tracking onboarding progress
- **Getting started guide**: GETTING-STARTED.md for new users
- **Workflow patterns**: reference/workflows.md documenting multi-skill patterns
- **Communication rules go global**: BLUF, anti-sycophancy, banned phrases now apply to ALL TARS outputs
- **AskUserQuestion integration**: structured UI clarification in Cowork mode
- **TodoWrite progress tracking**: real-time visibility during long-running operations
- **Context management directive**: intermediate results offloaded to files
- **Proactive learning triggers**: TARS suggests memory extraction when user corrects facts or shares context
- **Help routing**: core skill handles "how do I", "what can you do" queries via inline help metadata
- **Cowork shortcut support**: scheduled daily housekeeping via create-shortcut skill

### Changed
- Session baseline: ~115 tokens → ~48 tokens (12 skills × ~4 tokens vs 28 × ~4)
- Version: 1.5.0 → 2.0.0
- Plugin name: lowercase "tars" in manifest
- Skill descriptions: optimized with trigger keywords for better auto-routing accuracy
- Index format: pipe-delimited markdown tables → YAML entries
- Welcome flow: 4-round interrogation (10+ min) → 2 questions + auto-discovery (5 min)
- Integration references: hardcoded tool names → category-based ("query calendar integration")

### Removed
- 7 individual background skill directories (identity, communication, memory-management, task-management, decision-frameworks, clarification, routing) — merged into core
- 2 composite skill directories (meeting-processor, deep-analysis) — absorbed into meeting and think
- 8 individual workflow skill directories (process-meeting, extract-tasks, manage-tasks, extract-memory, extract-wisdom, housekeeping, rebuild-index, update, setup, quick-answer, strategic-analysis, executive-council, validation-council, discovery-mode, performance-report, create-artifact) — consolidated into domain skills
- 12 command files — consolidated to match 11 merged skills

---

## v1.5.0 (2026-02-07)

**Structural compliance rebuild: spec-compliant Claude Cowork plugin**

### Breaking changes
- **Removed**: `agents/` directory -- converted to composite skills
- **Removed**: `data/` directory tree -- workspace template created at runtime by `/setup`
- **Removed**: `reference/executive-council-manifesto.md` -- duplicate of `skills/executive-council/manifesto.md`
- **Removed**: `reference/migrate-tasks.sh` -- one-time v1.3 migration utility
- **Removed**: `.claude/settings.local.json` -- malformed permissions, plugins should not ship local settings
- **Changed**: Plugin name `"tars"` → `"TARS"` in plugin.json

### Added
- **2 composite skills**: `skills/meeting-processor/SKILL.md` and `skills/deep-analysis/SKILL.md` (converted from agents)
- **2 new commands**: `commands/meeting-processor.md` and `commands/deep-analysis.md`
- **YAML frontmatter** on all 23 commands (`description` + optional `argument-hint`)
- **`reference/schedule.md`**: Template for recurring and one-time scheduled items (heartbeat)
- **Heartbeat integration**: `/update` checks schedule (Step 1.5), `/daily-briefing` surfaces due items, `/setup` creates schedule template
- **Source attribution**: Confidence tiering added to `quick-answer`, `strategic-analysis`, `executive-council`, `validation-council`
- **`author` field** in plugin.json: `{"name": "Ajay John"}`
- **Filesystem MCP server** configured in `.mcp.json`
- **Routing entries** for composite skills (deep-analysis, meeting-processor)
- **Expanded plugin.json**: Added `author.url`, `repository`, `homepage`, `bugs`, `keywords`, `contributors` fields
- **`NOTICE` file**: Apache 2.0 attribution file at plugin root
- **Copyright headers**: Added to ARCHITECTURE.md and README.md
- **`.claude-plugin/marketplace.json`**: Marketplace catalog entry for distribution

### Changed
- Plugin version: `1.4.0` → `1.5.0`
- 3 thick commands (setup, update, rebuild-index) thinned to standard skill redirects
- Counts: 26 → 28 skills, 21 → 23 commands, 4 → 5 reference templates
- Version numbering corrected: what was previously labeled v2.0.0 is now v1.5.0 (the current state is a structural compliance rebuild, not the full architecture overhaul)

### Fixed
- All `data/` and `data/data/` path prefixes in `reference/taxonomy.md`
- Stale `protocols/meeting-processor.md` reference in `skills/extract-wisdom/SKILL.md`
- Stale `data/journal/` paths in `skills/process-meeting/meeting-context-query.md`
- Routing signal table now references `skills/deep-analysis/` instead of inline chain

---

## v1.4.0 (2026-02-06)

**Major architecture migration: protocols → native Claude plugin skills**

### Breaking changes
- **Removed**: protocols/ directory - all logic now in skills/
- **Removed**: install.sh - replaced by /setup skill
- **Removed**: build-plugins.sh and modular plugin system
- **Removed**: .claude/rules/ and .claude/commands/ - framework reads from plugin directly
- **Removed**: .agent/ Antigravity compatibility layer
- **Path change**: `data/` prefix removed from all workspace paths (data/memory/ → memory/)

### New architecture
- **26 skills** (7 background + 19 workflow): All with YAML frontmatter, user-invocable flag
- **21 commands**: Thin wrappers passing modes to skills
- **2 sub-agents**: meeting-processor, deep-analysis (orchestrate skill chains)
- **3-level loading**: L1 metadata (~105 tokens), L2 full skill, L3 supporting files
- **Provider-based integrations**: reference/integrations.md supports eventlink|mcp|none

### Token efficiency
- Session baseline: ~4,000 tokens saved (was ~4,200 for all behavioral skills, now ~105 for metadata only)
- L2 (full skill) loads on-demand, same cost as v1.3 protocol loading
- Net result: Significantly improved token efficiency with no functionality loss

### New skills (user-invocable workflow skills)
- process-meeting, extract-tasks, manage-tasks, extract-memory, extract-wisdom
- briefing (daily/weekly modes), communicate, strategic-analysis
- executive-council, validation-council, discovery-mode
- create-artifact, performance-report, initiative (planning/status modes)
- quick-answer, housekeeping, rebuild-index, setup, update

### Migration from v1.3.0
- Protocols merged into skills, behavioral constraints preserved
- All path references updated (removed data/ prefix)
- setup skill replaces install.sh + bootstrap command
- Signal table in routing skill now references skills/ not protocols/
- Reference files moved from data/reference/ to reference/ at plugin root

---

## [1.3.0] — 2026-02-04

### Added
- `/housekeeping` command and `protocols/housekeeping.md` for workspace maintenance and cleanup
- MCP discovery section in routing skill for detecting available integrations
- Decision status values in taxonomy (proposed, decided, implemented, superseded, rejected)
- Product specification frontmatter template in taxonomy
- Core concepts section in taxonomy (durability test, accountability test, index-first pattern)
- Auto-add unknown names to replacements.md with placeholder during meeting processing
- Calendar title priority hierarchy for meeting filename generation
- Contexts/products indexing in rebuild-index command
- Decision file naming validation in rebuild-index command
- MCP detection patterns and fallback hierarchy in CONNECTORS.md
- Migration scripts: `scripts/migrate-decisions.sh` and `scripts/add-product-frontmatter.sh`
- Bootstrap now creates `contexts/products/_index.md` and `contexts/artifacts/_index.md`
- Plugin decomposition: 6 modular plugins (core, memory, productivity, journal, analysis, comms)
- Plugin manifest: `plugins/manifest.json` with dependencies and presets
- `--plugins` flag for install.sh to select which plugins to install
- `.tars-plugins` marker file to track installed plugins
- `build-plugins.sh` script to package each plugin as a versioned zip file

### Changed
- **BREAKING**: Replaced `--no-antigravity` flag with `--platform <name>` flag in install.sh. Default is now Claude Code only (no `.agent/` generation). Use `--platform antigravity` to enable Antigravity shims. This prepares for future platform support.
- **BREAKING**: Consolidated user data under `data/` folder. Old paths (`memory/`, `journal/`, `contexts/`, `reference/`) are now `data/memory/`, `data/journal/`, `data/contexts/`, `data/reference/`. Existing workspaces need manual migration.
- Deprecated `tasks/` folder removed from scaffolding (tasks migrated to Apple Reminders via remindctl)
- Meeting processor Step 0.5 upgraded from RECOMMENDED to MANDATORY WHEN AVAILABLE
- Meeting frontmatter now includes `calendar_title`, `organizer`, and `source` fields
- Merged `reference/mcp-guide.md` into `reference/integrations.md` (token efficiency)
- Simplified 18 command files to routing stubs (reduced ~600 tokens per session)
- Routing table now lives only in `.claude/rules/07-routing.md`, removed from CLAUDE.md
- CLAUDE.md now references 21 commands and 17 protocols
- Install.sh now copies routing skill as `07-routing.md`
- Reference files reduced from 6 to 5

### Removed
- `reference/mcp-guide.md` (content merged into integrations.md)
- Routing table duplication in generated CLAUDE.md

---

## [1.2.0] — 2026-02-02

### Changed
- Antigravity workflows now contain inlined command content instead of redirect shims
- All 20 commands generate workflows automatically (was 13 manually-configured)
- `.agent/` generation loop auto-discovers commands (zero maintenance for new commands)

### Removed
- `.agent/skills/` directory and all 7 skill shims (consolidated into workflows)
- `generate_workflow()` and `generate_skill()` functions from install.sh
- Manual workflow/skill mapping in install.sh

---

## [1.1.0] — 2026-02-02

### Added
- `ARCHITECTURE.md` — comprehensive framework documentation (architecture, design decisions, maintenance guide)
- `CHANGELOG.md` — version history tracking
- `AGENTS.md` symlink — Antigravity reads `AGENTS.md` instead of `CLAUDE.md`; symlink ensures both clients share the same root config

### Fixed
- Antigravity workflow shims now include YAML `description` frontmatter (previously started with `# Title`, which Antigravity silently ignored)
- Antigravity skill shims now use folder/SKILL.md structure (`.agent/skills/<name>/SKILL.md`) instead of flat files (`.agent/skills/<name>.md`)
- Antigravity rules shim now concatenates full content of all 6 rule files instead of containing redirect pointers that Antigravity doesn't follow

---

## [1.0.0] — Initial release

### Added
- 7 skills: routing, identity, communication, memory management, task management, decision frameworks, clarification
- 20 commands: bootstrap, update, process-meeting, extract-memory, extract-tasks, extract-wisdom, daily-briefing, weekly-briefing, initiative-status, manage-tasks, quick-answer, communicate, strategic-analysis, executive-council, validation-council, discovery-mode, initiative-planning, create-artifact, performance-report, rebuild-index
- 16 protocols: meeting-processor, meeting-context, briefing-protocol, extract-wisdom, extract-memory, extract-tasks, initiative-planning, artifact-generation, search-protocol, stakeholder-comms, strategic-analysis, performance-report, executive-council, validation-council, text-refinement, discovery-mode
- 5 reference files: executive-council-manifesto, mcp-guide, taxonomy, replacements, kpis
- 8 connector categories with `~~placeholder` abstraction
- `install.sh` workspace expander for cowork and Antigravity compatibility
- `CLAUDE.md` generation with user block preservation, intelligent router, file map, cowork protocol
- `.agent/` shim layer for Antigravity (rules, workflows, skills)
- Plugin manifest (`plugin.json`) with skills, commands, and connectors
