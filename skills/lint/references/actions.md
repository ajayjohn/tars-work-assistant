# Lint: the review queue and applying fixes

Lint ends in decisions, not a list of warnings. After the repair tier has
run (see `checks.md`), every remaining fixable finding becomes one numbered
item with its proposed fix, and items of the same kind are grouped so they
can be accepted together.

## Attended: one numbered review

```markdown
## Lint, 2026-03-21

Repaired (7): 3 bracket artifacts, 2 broken links (exact target),
1 journal note filed, index refreshed for 1 note.

### Critical (1)
1. secret: memory/people/alex-example.md line 42 matches a blocked pattern.
   Redact it in the note; I will re-scan.

### Fixes to approve (5)
2. keys: 14 notes carry 3 keys outside the schema → keep tars-region (add to
   schema), drop tars-temp, drop tars-old-id   [migrate_keys plan]
3. link: [[Alex Exmaple]] in 2 notes → [[Alex Example]] (distance 2)
4. link: [[Q3 Pricing]] → no match; create note / unlink / leave
5. still true? 6 living notes last confirmed before 2026-01-20 (list)
6. orphan: contexts/old-brief.md → archive

### Needs its own session (2)
7. 4 living notes with dated update blocks → "migrate memory"
8. "Product A" and "Product-A" look like one subject → "consolidate memory"

Reply: all / 2, 3 / all except 6 / review each / skip
```

- `all` applies every item in "Fixes to approve" with its proposed fix;
  numbers select; `review each` walks them one at a time; `skip` or no reply
  applies nothing.
- Grouped items (keys, "still true?") accept or reject as a group; the user
  may open one with "edit 2".
- Routed items are not applied here; offer the named workflow once.
- Cap the report at 50 items; past that, narrow with `--focus` or page.

## Unattended

Follow core → "Unattended runs". Apply the repair tier only, ask nothing,
and write the rest (the same numbered queue, unapplied) as the lint record
`journal/YYYY-MM/YYYY-MM-DD-lint.md` with `write_note_from_content`, so the
weekly review or the next attended lint can act on it. When nothing was
repaired and nothing is left, write no record. Stage each item that needs
the owner's decision as a queue question (`skills/core/references/pending.md`).
End with the status line, counts per tier, assumptions and "N added to your
queue".

## Applying approved fixes

| Item | Call |
|---|---|
| Schema keys | `migrate_keys(apply=true, approved=true, decisions={...})`; `accept_recommended=true` when the user took every recommendation. A kept key is added to the workspace schema |
| Link with a chosen target | `replace_text(file, old, new, all=true)` per note, target formed with `format_wikilink` |
| Link to a missing note | create it with `create_note` (from its type's template) or `replace_text` to plain text |
| Still true | `update_frontmatter(file, property="tars-last-confirmed", value=<today>)` per confirmed note; a corrected fact goes through `update_section` with a source |
| Schema value | `update_frontmatter(file, updates={...})` |
| Orphan or curator archive | `archive_note(file, reason)`; if the helper refuses, show its reason |
| Duplicate alias | `update_frontmatter` on the notes' `aliases` after the user picks the canonical note |
| Install path mismatch | hand off to `/welcome --relocate` |

The helper backs up each note and logs each change in `_system/changelog/`;
do not write a separate log.

## Subsets (`--actions <subset>`)

- `wikilinks`: link items only (bracket artifacts, `auto_safe`,
  `needs_review`, no target).
- `patterns`: user-model and workflow proposals produced by learn's patterns
  mode, one per row (`user-model field=<f> before=<v> after=<v> evidence=<n>`
  or `workflow id=<id> trigger="..."`). Reply: accept all / accept N /
  review each / skip.
- `curator`: `archive_candidates(check="all")`: memory and workflow items
  past their staleness window (pinned items are skipped and counted), plus a
  persona-switch proposal when the weekly maintenance run produced one.
  Approving archives with `archive_note`, retires a workflow by editing
  `_system/workflows.yaml` through the helper, or switches persona with
  `update_frontmatter` on `_system/install.yaml`.
- No subset: every check.

## Housekeeping

After any run, record it with `housekeeping_state(action="record",
section="last_health_check", values={schema_errors, broken_links,
alias_issues, stale_content})`; the date defaults to today. That file is
protected from the note tools, and `housekeeping_state` is the only write path
into it, limited to the sections lint and maintain own. A scheduled run skips
itself when `housekeeping_state` (status) shows `last_health_check.date` in
the last 12 hours.
