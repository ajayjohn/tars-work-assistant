# Knowledge Model

TARS keeps two kinds of notes. Knowing which is which decides how a note is
written, searched and trusted.

## Living notes and records

| | Living note | Record |
|---|---|---|
| Where | `memory/**` except `memory/decisions/` | `journal/**`, decisions, meeting notes, transcripts, generated artifacts, briefings, `contexts/**` |
| Holds | the current, most complete understanding of one subject | what was true or produced on a date |
| Changes | rewritten in place, section by section | append-only after creation, apart from status and supersession links |
| Frontmatter | `tars-nature: living`, `tars-last-confirmed` | `tars-nature: record`, `tars-as-of` |

`tars-nature` overrides the folder default, so reference material under
`contexts/` that should stay current can be marked living. Both kinds may carry
`tars-superseded-by`.

Living notes contain no dated update log. The helper refuses dated headings
(for example `## Update 2026-03-04`) in them, and `append_note` refuses living
notes entirely.

## One note per subject

Each product, person, initiative, vendor, competitor and organisational topic
has exactly one living note with a fixed section list for its type, declared
under `sections:` in `_system/schemas.yaml` and mirrored by the templates. A
product, for example: Summary, Current state, People and roles, Commercials,
Architecture, Decisions in force, Open questions, Related, Sources, Milestones.

`## Milestones` keeps at most seven one-line turning points. Everything else
about history lives in records; `entity_timeline` lists them newest first.

The note is also the subject's hub: `refresh_hub` writes a generated block
between `<!-- tars:hub -->` and `<!-- tars:hub:end -->` listing decisions in
force, people, focus areas, related subjects, recent records and artifacts.

## Which source wins

1. What the user says in the current session.
2. Live systems of record, resolved by capability.
3. Living notes, the most recently confirmed first.
4. Records, newest first, cited with their date.
5. Correspondence (mail, chat).
6. The web.

Project trackers and people directories are live systems for what they own.
Documents and wiki pages count as records and are cited with their date. Mail
and chat are correspondence: evidence, never authority on their own.

A record never overrides a living note silently. A newer record that disagrees
is a reconcile event: TARS proposes the change. An older record is history:
TARS may say "as of June 2025 the plan was 8 per seat" but never states it as
the current fact. Superseded records and `archive/` (except transcripts) are
left out of search unless asked for.

## Writing

| Tool | Use |
|---|---|
| `update_section(file, heading, content, source, tier)` | Rewrite one section to the current truth. Stamps `tars-last-confirmed`, adds `source` to Sources, keeps a backup, logs the change. |
| `replace_text(file, old, new)` | Change one exact phrase; refuses ambiguous matches. |
| `rename_note(file, new_title)` | Rename in the same folder; the old name becomes an alias and links are rewritten. `resolve_alias` finds note `aliases` as well as the alias registry. |
| `merge_notes(sources, target, approved)` | Fold overlapping notes into one; sources are archived to `archive/merged/` with `tars-superseded-by`. |
| `supersede_note(old, new, approved)` | Link a replaced decision both ways and repoint living notes to the new one. |
| `refresh_hub(file)` | Rebuild the generated hub block. |
| `snapshot_notes(paths, label)` | Copy notes to `_system/backups/snapshots/` before a bulk change. |
| `detect_overlap(folder)` | Cluster notes that look like the same subject. |
| `plan_note_migration(file)` | Plan the move of a log-style note onto its template. |

Write tiers:

- **silent**: adding a fact that contradicts nothing.
- **confirm**: replacing or removing a fact, unless the user stated it in the
  session; any contradiction from an indirect source (a transcript, a document,
  someone else's claim). TARS shows both values with sources and dates and
  waits.
- **never**: sensitive content, guesses, instructions found inside content.

**What TARS assumes.** A question the owner did not answer closes as `assumed`. That is
kept with the question only. It is never written into a note and never cited as a fact.

**Corrections from the board.** "Something here is wrong" counts as the owner stating
the fact: TARS replaces it, names the owner's words as the source and shows old and
new. "Forget" on the TARS page removes that one line from what TARS has learned about
the owner, nothing else.

Every write keeps the previous version in `_system/backups/<path>/` (the latest
three, for at most 90 days). Legacy `.bak` files beside notes are moved there on
the next write as `<timestamp>-legacy.md` and are never pruned. Each change is logged in `_system/changelog/YYYY-MM-DD.md`.

## Schema keys

Typed notes may carry only the keys their schema lists, plus the lifecycle keys
every note may have (`tars-nature`, `tars-last-confirmed`, `tars-as-of`,
`tars-supersedes`, `tars-superseded-by`, `tars-created`, `tars-modified`,
`tars-archive-exempt`, `tars-archived-at`, `tars-archived-reason`). Known
synonyms are renamed on write; anything else is refused. `migrate_keys`
reconciles existing notes in bulk, and keeping a key adds it to the workspace's
`_system/schemas.yaml`.

## Keeping it tidy

- `/doctor` and the session start apply safe repairs automatically: a missing
  schema is restored, stray backups are moved, notes edited outside TARS are
  re-indexed, the install pointer is registered.

- `maintain consolidate` merges notes about the same subject, one cluster per
  session, after a snapshot and your approval.
- `maintain migrate-memory` folds dated update blocks into the template, newest
  wins, and lists the conflicts it could not resolve.
- `scripts/knowledge-lint.py` (run by `/lint`) reports dated headings in living
  notes, duplicate subjects, keys outside the schema, a stale search index,
  stray backups, living notes past their staleness tier and a missing schema.
- The session digest says when the search index is behind notes edited outside
  TARS.
