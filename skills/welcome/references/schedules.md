# Welcome: `--setup-schedules`

Also for "set up my schedules". Idempotent. Jobs and times live in one place,
the `schedule` setting in `_system/settings.yaml`; empty means no scheduled
runs. There is no other scheduler state to maintain: no expiry, no renewal.

## Sequence

1. Read the setting (`read_setting(key="schedule")`). If it is empty, offer
   these defaults once and write the ones the owner accepts into
   `_system/settings.yaml` (cron, local time):
   `briefing-prepare: "0 8 * * 1-5"`, `weekly-prepare: "0 7 * * 1"`,
   `weekly-maintenance: "0 18 * * 0"`, `lint: "0 9 * * 6"`. Ask how often the
   sweep should run; add `sweep` only with the owner's cadence.
2. `scheduled_jobs(action="plan")` returns every job with its stable name, cron
   and generated prompt (the prompt carries the extension pre-flight and the
   unattended contract), and what to `register`, `update` or `remove`.
3. `resolve_capability(capability="scheduler")`. When it is unresolved, say
   once: "Scheduled runs need a scheduler connection. Everything still works on
   request." and stop.
4. For each job in `register` and `update`, create or replace it with the
   resolved scheduler's tools using the plan's name, cron and prompt; for each
   in `remove`, delete it. After each success call
   `scheduled_jobs(action="record", job, scheduler, id)` (or `remove=true`).
5. Tell the owner in plain words which runs are set and when. Times change by
   editing the `schedule` setting and running this again.

Use the plan's prompts unchanged: they are what makes a scheduled run behave as
an unattended run (core → "Unattended runs").
