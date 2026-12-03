# Consolidate and Migrate Memory

Both modes reshape living notes into the model in
`skills/core/references/knowledge-model.md`. They are slow, reviewed work:
one cluster per session, nothing written without approval.

## Always first

1. `snapshot_notes(label="consolidate"|"migrate-memory")` and report the
   snapshot path. Stop if it fails.
2. Tell the user how many clusters or notes are in scope and that this session
   handles one.

## consolidate

1. `detect_overlap(folder="memory")` lists clusters of notes about the same
   subject with their reasons (shared alias, similar title, shared vocabulary).
2. Pick the largest cluster, or the one the user names. Read every note in it.
3. Propose: which note is kept (the most linked or most complete), what moves
   into which section, and every conflicting fact with both values, sources and
   dates. Conflicts follow the source-authority order; unresolved ones are
   listed, never guessed.
4. On approval: apply the merged section content to the kept note with
   `update_section(..., source=...)`, then
   `merge_notes(target, sources=[...], approved=true)`. Links are rewritten and
   merged notes are archived to `archive/merged/`.
5. `refresh_hub(file=target)` and report what changed.

## migrate-memory

For living notes with dated "Update" headings or a log-style body.

1. Find candidates: lint's "dated headings in living notes" check, or
   `plan_note_migration` on notes the user names. Group them by cluster
   (a subject and the notes that link to it).
2. For each note in the cluster, `plan_note_migration(file)` returns the
   template sections, which existing sections map where, and the dated blocks
   newest first.
3. Fold the dated blocks into the template sections, newest wins. A fact an
   older block states and a newer one contradicts is history: keep the newest
   value and, if it was a turning point, one line in Milestones (at most 7).
   Facts that cannot be ordered or conflict on the same date are conflicts.
4. Show the proposed note and the list of unresolved conflicts. On approval,
   write each section with `update_section` (tier `confirm`).
5. Leave dated blocks the user did not approve untouched and report them.

## Keys outside the schema

Both modes start by reconciling frontmatter keys for the whole workspace:
`migrate_keys` (plan), one keep/drop table for keys without a mapping, then
`migrate_keys(apply=true, approved=true, ...)`. Synonyms are renamed and
`tars-name`/`tars-related` are folded automatically. Do not pass the per-note
`keys_outside_schema` from `plan_note_migration` back to the user one by one.

## Report

End with: snapshot path, notes changed, notes merged and where they went,
unresolved conflicts, and the clusters left for later sessions.
