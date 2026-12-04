# Lint: checks, scanners and fix tiers

Every check, where its findings come from, and what happens to them. Tiers:

- **repair**: safe and deterministic; applied in every run, attended or
  unattended, and reported as done.
- **review**: a deterministic fix exists but changes meaning or needs a
  choice; offered in bulk in the one numbered review (attended) or held in
  the lint record (unattended).
- **route**: needs its own workflow; name it and the command that starts it.
- **info**: signal only, no fix.

## Scanners

Run them through the helper: `lint_scan(check="all")` returns each scanner's
JSON under `results.<check>`, and `failed` names any that did not run. It works
in every host, including scheduled runs whose shell cannot read the plugin
folder. Secrets come from `scan_secrets(path=".")` (file and line only).

| `check` | Scanner | `apply=true` (repair tier) |
|---|---|---|
| `knowledge` | `scripts/knowledge-lint.py --json` | no |
| `schema` | `scripts/validate-schema.py` | no |
| `health` | `scripts/health-check.py --json` (includes `flagged_content`) | no |
| `wikilinks` | `scripts/fix-wikilinks.py --dry-run --repair-broken` | bracket artifacts and `auto_safe` targets |
| `heal` | `scripts/heal-wikilinks.py --dry-run` | high-confidence targets |
| `hydration` | `scripts/sync.py --hydration` | writes the counts to `_system/maturity.yaml` |
| `secrets` | in the helper (same patterns as `scripts/scan-secrets.py`) | no |

Run `heal` after `wikilinks` has been applied, so it sees clean links. If a
check fails, skip it, say so in the report, and carry on with the rest. In a
host with shell access to the plugin folder the scripts may also be run
directly; the results are the same.

Helper-backed checks: `search_by_tag` (link and orphan scans),
`resolve_alias` (canonical names), `workspace_map` (rebuilds the activity
ledger), `context_gaps`, `archive_candidates`, and `read_system_file` for
`_system/` files.

## Check table

| Check | Source | Tier and fix |
|---|---|---|
| Knowledge model (`missing_schema`, `stale_index`, `stray_backups`) | `lint_scan` `knowledge` | repair: `runtime_info(repair=true)` (see `knowledge.md`) |
| Keys outside the schema (`unknown_keys`) | `lint_scan` `knowledge` | review: one `migrate_keys` decision (see `knowledge.md`) |
| Dated headings in living notes; duplicate subjects | `lint_scan` `knowledge` | route: maintain `migrate-memory` / `consolidate` |
| Unconfirmed living notes (past their staleness tier) | `lint_scan` `knowledge` `unconfirmed` | review: "still true?" in bulk; confirming re-stamps `tars-last-confirmed` |
| Bracket artifacts (`[[[[Name]]\|Alias]]`, `[[[[Name]]]]`) | `lint_scan` `wikilinks` | repair: `lint_scan(check="wikilinks", apply=true)` |
| Broken links, high-confidence target (`auto_safe`; fuzzy distance ≤ 1) | `lint_scan` `wikilinks`, `heal` | repair: `lint_scan(check="wikilinks", apply=true)`, then `lint_scan(check="heal", apply=true)` (both log to `_system/changelog/`) |
| Broken links, plausible target (`needs_review`; distance 2) | same | review: show ranked candidates per link |
| Broken links, no target | same | review: create the missing note, unlink, or leave |
| Schema: missing required field with a computable value (for example `tars-created` from the note's date) | `lint_scan` `schema` | repair: `update_frontmatter` |
| Schema: any other violation | `lint_scan` `schema` | review |
| Task title backfill (task notes without `title`), gated by `tasknotes_title_backfill_done` in `_system/housekeeping-state.yaml` | `search_by_tag(tag="tars/task")` | repair: title = body H1, else the de-slugified filename without its date prefix; set the gate after a clean pass with `housekeeping_state(action="record", section="tasknotes_title_backfill_done", values=true)`. One-time migration, to be removed in a later release with its gate key |
| Retired task keys (`tars-age-days`, `tars-escalation-level`) | `unknown_keys` | review: part of the one `migrate_keys` decision; freshness is computed by the `freshness` tool, never stored |
| Unfiled journal notes (`journal/YYYY-MM-DD*.md` at the journal root) | path check | repair: `move_note` into `journal/YYYY-MM/` |
| Hydration counts (decisions, initiatives, people) vs `_system/maturity.yaml` | `lint_scan` `hydration` | repair: `lint_scan(check="hydration", apply=true)` |
| Activity ledger missing or older than the latest workspace activity | `workspace_map`, `context_gaps` | repair: `workspace_map` rebuilds it (derived, no memory change) |
| Install record: pointer missing or plugin version behind | `runtime_info` | repair: `runtime_info(repair=true)` |
| Install record: `workspace_path` names another folder | `_system/install.yaml` | review: `/welcome --relocate` |
| Secrets in notes | `scan_secrets(path=".")` | critical review: the user redacts; never echo the matched value |
| Flagged negative-sentiment content | `lint_scan` `health` `flagged_content` | route: maintain `inbox` flagged review |
| Contradictions between related notes (entities co-linked in the last 90 days) | model pass | review: show both claims with sources and dates; never pick one yourself |
| Duplicate aliases (one alias, several notes) | `resolve_alias` reverse map | review: choose the canonical note |
| Orphan notes (no backlinks, not in a `.base` view) | link graph | review: archive (`archive_note`) or keep |
| Missing backlinks (A links B, B's Related omits A) | link graph | info; offer an `update_section` on B's Related when B is a living note |
| Sparse living notes (under 150 words) | word count | info: consolidate, retire, or mark `tars-archive-exempt` |
| Observed vs declared preferences (`_system/user-model.md` against `_system/config.md` or settings) | both files | route: learn patterns mode |
| User model not scanned in 14 days while telemetry is recent | `tars-last-pattern-scan` | route: learn patterns mode |
| `_system/workflows.yaml` missing, invalid, or entries unused for 60 days and not pinned | the registry | review: retire or keep |
| Memories saved 90 days ago and never read since | `_system/telemetry/` | info |

Initiatives get no staleness or health check: they are background context,
not something the owner is asked to maintain. Old open tasks are not a lint
finding either; they reach the owner only through the weekly "still
relevant?" batch.

## `--focus` families

`links`: bracket artifacts, broken links, missing backlinks, duplicate
aliases. `orphans`: orphans, sparse notes. `schema`: schema violations, task
title backfill, retired task keys. `knowledge`: every `lint_scan`
`knowledge` check. `stale`: unconfirmed living notes, the user-model scan, workflows
registry. `contradictions`: contradictions. `framework`: hydration counts,
activity ledger, install record, observed vs declared preferences.

## Severity in the report

Critical: secrets, required schema fields that block validation, a missing
schema the repair could not restore. Everything else is listed by tier.
