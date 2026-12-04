# Knowledge-Model Lint

Run `lint_scan(check="knowledge")` (read-only; it runs `scripts/knowledge-lint.py` inside the helper).
Model: `skills/core/references/knowledge-model.md`.

| Check | Severity | Remedy |
|---|---|---|
| `missing_schema` | error | `runtime_info(repair=true)` restores it (SessionStart also does, daily) |
| `dated_headings` (living note has dated headings or update logs) | warning | maintain `migrate-memory`, one cluster per session |
| `duplicate_subjects` (more than one living note answers to a name) | warning | maintain `consolidate` |
| `unknown_keys` (`tars-` keys outside the schema) | warning | resolve in bulk: `migrate_keys` plan (synonym renames included), one keep/drop table, then apply. Repair never renames keys. New writes with such keys are refused |
| `stale_index` (indexed note missing from or newer than `search.db`) | warning | `runtime_info(repair=true)` re-indexes them (SessionStart refreshes up to a time box) |
| `stray_backups` (`.bak` outside `_system/backups/`, or past retention) | warning / info | `runtime_info(repair=true)` moves and prunes them (SessionStart does it daily) |
| `unconfirmed` (living note older than its staleness tier: transient uses `staleness.fresh_days`, seasonal `staleness.stale_days`; durable is exempt) | info | propose a "still true?" review; confirming re-stamps `tars-last-confirmed` |

Lint finds; it does not leave findings for later. Reconcile or migrate in
the same run:

1. Apply the automatic repairs (`runtime_info(repair=true)`), attended or
   unattended.
2. Keys: call `migrate_keys()` for the plan. Attended: show one keep/drop
   table (recommendations first) and apply the answer with
   `migrate_keys(apply=true, approved=true, decisions=...)`, or
   `accept_recommended=true` when every recommendation was taken.
   Unattended: hold the plan in the lint record; apply nothing.
3. Route dated headings and duplicate subjects to maintain `migrate-memory`
   / `consolidate` (each needs a snapshot and its own session).

Report only what is left after that.
