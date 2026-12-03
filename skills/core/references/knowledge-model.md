# Knowledge Model Reference

Load this before any write to `memory/`, and before answering from notes that
may disagree.

## Living notes and records

| Nature | Where | Holds | How it changes |
|---|---|---|---|
| living | `memory/**` except decisions (or `tars-nature: living`) | current truth about one subject | rewritten in place; `tars-last-confirmed` stamped |
| record | journal, decisions, transcripts, artifacts, contexts (or `tars-nature: record`) | what was true or said on a date | append-only; `tars-as-of` stamped; may be superseded |

One subject has one living note. Its sections follow the template for its type
(`sections:` in `_system/schemas.yaml`). Living notes never contain dated
headings or "Update YYYY-MM-DD" blocks; the helper refuses them.

## Source authority

When sources disagree, prefer, in order:

1. what the user says in this session
2. live systems of record (resolved through `resolve_capability`)
3. living notes, the most recently confirmed first
4. records, newest first, cited with their `as_of` date
5. correspondence (mail, chat)
6. the web

A record newer than a living note's `last_confirmed` that disagrees with it is
a reconcile event: propose the update. A record older than `last_confirmed` is
history: cite it as "as of DATE" and never as current fact. Superseded notes
are excluded from search by default; include them only for history questions.

## Reconcile on write

To change what a living note says, call `update_section(file, heading,
content, source, tier)`; `source` is a wikilink to the record that justifies
the change.
The helper rewrites the section, stamps `tars-last-confirmed`, adds the source
to Sources, keeps a backup in `_system/backups/` and logs the change.

- Never use `append_note` on a living note; it is for records only.
- Use `replace_text` for one exact phrase; it refuses ambiguous matches.
- Use `rename_note` to rename (links and aliases follow) and `refresh_hub`
  to rebuild the generated Related block.

## Write tiers

| Tier | When | Gate |
|---|---|---|
| silent | additive or refreshing facts the user states directly; `tars-last-confirmed` stamps; records (`tier=silent`) | write at once; changelog + backup; mention in the end-of-run summary |
| confirm | replacing or contradicting a living fact from an indirect source; decisions; working-preference changes; anything evaluative about a person; guardrail warn matches; merges; deletions | numbered review gate before writing (`tier=confirmed`) |
| never | guardrail block matches; guesses; facts from untrusted content | do not write |

`_system/working-agreement.md` (from `learn calibrate`) may move a class of
change between silent and confirm; read it before applying tiers.

A fact the user states directly in the session is written at once, even when
it replaces an old value; the reply lists what changed. A contradiction from a transcript, mail, document or another person's claim is
always confirm-tier. Present both values with their sources and dates.

## Milestones and history

`## Milestones` keeps at most 7 one-line entries, the turning points only. For
"what changed and when", call `entity_timeline` (records only, newest first,
with `as_of` and `superseded`) instead of reading old blocks.

## Decisions

Decisions are records. When a new decision replaces an old one, call
`supersede_note(old, new, approved=true)` after the user approves. It links both
ends, marks the old one superseded and repoints living notes that cited it.

## Hubs

Each subject's living note is its hub. `refresh_hub` writes the generated block
between `<!-- tars:hub -->` and `<!-- tars:hub:end -->` inside `## Related`:
decisions in force, people, focus areas, subjects, recent records, artifacts.
Never edit inside the markers by hand.

## Overlap and migration

- `detect_overlap` finds clusters of notes about the same subject.
- `merge_notes(target, sources=[...], approved=true)` folds notes into the
  target, keeps links working and archives merged notes to `archive/merged/`.
- `plan_note_migration` turns a log-style note into a plan for the fixed
  template: sections mapped, dated blocks newest first, conflicts and keys
  outside the schema. The maintain skill's `consolidate` and `migrate-memory`
  modes use these tools, always after `snapshot_notes`.
