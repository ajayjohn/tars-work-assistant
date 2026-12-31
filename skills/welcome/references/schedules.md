# Welcome: `--setup-schedules`

Also for "set up my schedules". Idempotent. Jobs and times live in one place,
the `schedule` setting in `_system/settings.yaml`; empty means no scheduled
runs. There is no other scheduler state to maintain: no expiry, no renewal.

## Sequence

1. `scheduled_jobs(action="plan")` and look at `suggested`. When `needed` is
   true, show `summary` in plain words, including any run the owner would lose
   (`lost`), and ask once: change it, or keep it? Only after a yes, write the
   whole `suggested.schedule` with `write_setting(key="schedule", value=...)`.
   On a no, leave every job as it is and go on with step 2. Never change an
   existing schedule without that yes; unattended, stage `suggested.offer`
   instead. The owner may change any time first (their `timezone` setting).
   - **With a board**, two jobs do everything. `board-refresh` runs several
     times a work day: the first run prepares the day (on the first work day
     also the week), later ones are light and stop when nothing is new.
     `weekly-maintenance` does the weekly upkeep and the lint check.
     Older `sweep`, `briefing-prepare`, `weekly-prepare` and `lint` jobs are
     listed in `overlaps`: they repeat the same work.
   - **Without a board**, the briefing jobs stay. `briefing-prepare` drafts from
     the last sweep and does not run one, so ask how often the sweep should
     run, and suggest one shortly before the briefing.
2. `scheduled_jobs(action="plan", scheduler_timezone=<the computer's IANA zone
   when you know it>)` returns every job with its stable name, its `cron` (owner's
   zone), `scheduler_cron` (the scheduler's zone), a `title_note`, the generated
   prompt (it carries the extension pre-flight and the unattended contract),
   and what to `register`, `update` (its time or stored prompt changed) or
   `remove`. Raise any `problems` with the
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
