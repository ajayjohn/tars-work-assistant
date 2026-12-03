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

Run read-only scanners in parallel (paths relative to the plugin root;
`<workspace>` is the resolved workspace path). Each prints JSON.

```
python3 scripts/knowledge-lint.py  --vault <workspace> --json
python3 scripts/validate-schema.py <workspace>
python3 scripts/scan-secrets.py    <workspace>
python3 scripts/health-check.py    --vault <workspace> --json     # includes flagged_content
python3 scripts/fix-wikilinks.py   --vault <workspace> --json --dry-run --repair-broken
python3 scripts/heal-wikilinks.py  --vault <workspace> --json --dry-run
python3 scripts/sync.py            <workspace> --hydration
```

Run `heal-wikilinks` after bracket artifacts are repaired, so it sees clean
links. If a scanner fails to run, skip its checks, say so in the report, and
carry on with the rest.

Helper-backed checks: `search_by_tag` (link and orphan scans),
`resolve_alias` (canonical names), `workspace_map` (rebuilds the activity
ledger), `context_gaps`, `archive_candidates`, and `read_system_file` for
`_system/` files.

## Check table

| Check | Source | Tier and fix |
|---|---|---|
| Knowledge model (`missing_schema`, `stale_index`, `stray_backups`) | `knowledge-lint.py` | repair: `runtime_info(repair=true)` (see `knowledge.md`) |
| Keys outside the schema (`unknown_keys`) | `knowledge-lint.py` | synonyms: repair; the rest: review via `migrate_keys` (see `knowledge.md`) |
| Dated headings in living notes; duplicate subjects | `knowledge-lint.py` | route: maintain `migrate-memory` / `consolidate` |
| Unconfirmed living notes (past their staleness tier) | `knowledge-lint.py` `unconfirmed` | review: "still true?" in bulk; confirming re-stamps `tars-last-confirmed` |
| Bracket artifacts (`[[[[Name]]\|Alias]]`, `[[[[Name]]]]`) | `fix-wikilinks.py` | repair: `fix-wikilinks.py --apply` |
| Broken links, high-confidence target (`auto_safe`; fuzzy distance ≤ 1) | `fix-wikilinks.py`, `heal-wikilinks.py` | repair: `fix-wikilinks.py --apply --repair-broken`, `heal-wikilinks.py --apply` (both log to `_system/changelog/`) |
| Broken links, plausible target (`needs_review`; distance 2) | same | review: show ranked candidates per link |
| Broken links, no target | same | review: create the missing note, unlink, or leave |
| Schema: missing required field with a computable value (for example `tars-created` from the note's date) | `validate-schema.py` | repair: `update_frontmatter` |
| Schema: any other violation | `validate-schema.py` | review |
| Task title backfill (task notes without `title`), gated by `tasknotes_title_backfill_done` in `_system/housekeeping-state.yaml` | `search_by_tag(tag="tars/task")` | repair: title = body H1, else the de-slugified filename without its date prefix; set the gate after a clean pass. One-time migration, to be removed in a later release with its gate key |
| Retired task keys (`tars-age-days`, `tars-escalation-level`) | `unknown_keys` | repair: `runtime_info(repair=true)`; freshness is computed by the `freshness` tool, never stored |
| Unfiled journal notes (`journal/YYYY-MM-DD*.md` at the journal root) | path check | repair: `move_note` into `journal/YYYY-MM/` |
| Hydration counts (decisions, initiatives, people) vs `_system/maturity.yaml` | `sync.py --hydration` | repair: `update_frontmatter` on the counters |
| Activity ledger missing or older than the latest workspace activity | `workspace_map`, `context_gaps` | repair: `workspace_map` rebuilds it (derived, no memory change) |
| Install record: pointer missing or plugin version behind | `runtime_info` | repair: `runtime_info(repair=true)` |
| Install record: `workspace_path` names another folder | `_system/install.yaml` | review: `/welcome --relocate` |
| Secrets in notes | `scan-secrets.py` | critical review: the user redacts; never echo the matched value |
| Flagged negative-sentiment content | `health-check.py` `flagged_content` | route: maintain `inbox` flagged review |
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
title backfill, retired task keys. `knowledge`: every `knowledge-lint.py`
check. `stale`: unconfirmed living notes, the user-model scan, workflows
registry. `contradictions`: contradictions. `framework`: hydration counts,
activity ledger, install record, observed vs declared preferences.

## Severity in the report

Critical: secrets, required schema fields that block validation, a missing
schema the repair could not restore. Everything else is listed by tier.
