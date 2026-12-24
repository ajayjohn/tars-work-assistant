# Welcome: `--setup-schedules`

Also for "set up my schedules". Idempotent. Jobs and times live in one place,
the `schedule` setting in `_system/settings.yaml`; empty means no scheduled
runs. There is no other scheduler state to maintain: no expiry, no renewal.

## Sequence

1. Read the setting (`read_setting(key="schedule")`). If it is empty, offer
   these defaults once and write the ones the owner accepts into
   `_system/settings.yaml` (cron, local time):
   `briefing-prepare: "0 8 * * 1-5"`, `weekly-prepare: "0 7 * * 1"`,
   `weekly-maintenance: "0 18 * * 0"`, `lint: "0 9 * * 6"`, written with
   `write_setting(key="schedule", value={...})`. Times are in the owner's
   `timezone` setting. Ask how often the sweep should run; add `sweep` only
   with the owner's cadence. `briefing-prepare` drafts from the last sweep and
   does not run one, so suggest a sweep shortly before it. When the owner has
   a board, offer one `board-refresh` job instead (for example
   `"45 7,12 * * 1-5"`): it runs the sweep, the briefing draft and the board together.
2. `scheduled_jobs(action="plan", scheduler_timezone=<the computer's IANA zone
   when you know it>)` returns every job with its stable name, its `cron` (owner's
   zone), `scheduler_cron` (the scheduler's zone), a `title_note`, the generated
   prompt (it carries the extension pre-flight and the unattended contract),
   and what to `register`, `update` or `remove`. Raise any `problems` with the
   owner.
3. `resolve_capability(capability="scheduler")`. When it is unresolved, say
   once: "Scheduled runs need a scheduler connection. Everything still works on
   request." and stop.
4. For each job in `register` and `update`, create or replace it with the
   resolved scheduler's tools using the plan's name, `scheduler_cron` and
   prompt, with the `title_note` in the job's title or description; for each in
   `remove`, delete it. After each success call
   `scheduled_jobs(action="record", job, scheduler, id, scheduler_timezone)`
   (or `remove=true`).
5. Tell the owner in plain words which runs are set and when, in their own
   zone, and say when the scheduler's zone differs. Times change by editing the
   `schedule` setting and running this again.

Use the plan's prompts unchanged: they are what makes a scheduled run behave as
an unattended run (core → "Unattended runs").
