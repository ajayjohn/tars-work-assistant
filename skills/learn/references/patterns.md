# Patterns

Passive, reviewed learning of how the owner works: repeated behaviour should
accrue in `_system/user-model.md` and `_system/workflows.yaml` without the
owner restating it. Read-mostly; nothing is applied without approval. Run on
request ("review my patterns") or as a section of weekly maintenance.

## Inputs

- `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/telemetry-rollup.py --vault
  <workspace> --days 14 --format json` (read-only).
- `read_system_file` for `_system/user-model.md` and `_system/workflows.yaml`.
- Journal records from the same 14 days for recurring concerns and vendor
  mentions.

## Candidates

A pattern is a candidate when it repeats at least three times in 14 days
(the owner may ask for a different threshold or window).

| Signal | Evidence | Proposed change |
|---|---|---|
| Default skill | most-invoked skill | `tars-default-skill` |
| Skill mix | per-skill invocation counts | `tars-observed-skill-mix` (top 20) |
| Meeting cadence | meeting records per week | `tars-meeting-cadence` (daily, several-per-day, a-few-per-week, rare) |
| Detail tolerance | repeated "more detail" (low) or "shorter" (high) | `tars-bluf-tolerance` |
| Vendor sentiment | repeated positive or negative mentions of a known vendor | `tars-vendor-sentiment` |
| Recurring concerns | topics recurring across think, learn and answer | `tars-recurring-concerns` (top 10, oldest evicted) |
| Multi-step routine | skill B following skill A within minutes, repeatedly | new workflow `<a>-then-<b>` with the phrase that usually started it |

Skip fields listed in `tars-pinned-fields` and workflows marked
`pinned: true`; report "N pattern matches on pinned fields suppressed".

Each candidate is a record:

```json
{"kind": "user-model|workflow", "field": "<field or workflow id>",
 "before": "<current>", "after": "<proposed>",
 "evidence": {"count": 3, "window_days": 14, "examples": ["..."]}}
```

## Surface

- **Attended:** one numbered list; default "review each". Approved user-model
  changes: `update_frontmatter(file="_system/user-model", updates,
  allow_protected_paths=true)`. Approved workflows:
  `write_note_from_content(path="_system/workflows.yaml", content,
  overwrite=true, allow_protected_paths=true)` with the file's existing
  entries preserved. Never touch a workflow's `created`, `last_used` or
  `use_count`; the router sets them.
- **Weekly maintenance or unattended:** return the records as data for the
  weekly review file. Apply nothing.

Afterwards set `tars-last-pattern-scan` on the user model to today's date,
even with zero candidates, so lint can tell when the scan has gone stale.
