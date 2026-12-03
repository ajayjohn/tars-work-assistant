# Collision: capture and domain history

Runs only after the user flags ideas. Session, project and journal records are
written even when every idea is skipped; idea notes are written only for loved
and liked ideas. Everything lives under `contexts/ideation/<slug>/`, which
holds records. Use absolute dates (`YYYY-MM-DD`). Form every wikilink with
`mcp__tars_vault__format_wikilink`. The helper logs each write to the
changelog; do not write `_system/` yourself.

## Paths

- project: `contexts/ideation/<slug>/project.md`
- session: `contexts/ideation/<slug>/session-<NNN>.md`, N = session count + 1
  (1 for a new project)
- ideas: `contexts/ideation/<slug>/ideas/idea-<N>-<seq>-<first-three-words>.md`
- journal pointer: `journal/<YYYY-MM>/<YYYY-MM-DD>-ideation-<slug>.md`

## Write order

The project (the entity) is written first so every later note can link to it.

1. **Project note.** New project: `create_note` with template
   `ideation-project` and frontmatter `tags: [tars/ideation-project]`,
   `tars-slug`, `tars-objective`, `tars-constraints`, `tars-forbidden-topics`,
   `tars-reference-source-types`, `tars-domain-families: []`,
   `tars-related-initiative` and `tars-related-product` when found during the
   brief, `tars-session-count: 1`, `tars-last-session`, `tars-status: active`,
   `tars-created`, `tars-modified`. Body sections: Objective, Context, What
   makes a good idea. Continuing project: `update_frontmatter(file=...,
   updates={"tars-session-count": N, "tars-last-session": date,
   "tars-modified": date})`.
2. **Idea notes**, loved and liked only: `create_note` with template
   `ideation-idea` and `tags: [tars/ideation-idea]`, `title` (the first eight
   words), `tars-project` and `tars-session` (wikilinks; the session link is a
   forward reference written next), `tars-score`, `tars-flag` (`loved` or
   `liked`), `tars-has-collision`, `tars-collision-domain`,
   `tars-collision-mechanism` (one sentence in the user's vocabulary, empty
   for insights without collision), `tars-challenge` (the strongest
   objection), `tars-next-step`, `tars-combo` (`<reference>×<domain>`),
   `tars-linked-initiative` and `tars-linked-product` when found, `tars-created`,
   `tars-modified`. Body: the idea, then sections Collision mechanism,
   Strongest objection, Next step.
3. **Session note**: `create_note` with template `ideation-session` and
   `tags: [tars/ideation-session]`, `title` ("Ideation: <subject> — Session
   N"), `tars-project`, `tars-session-number`, `tars-date`, `tars-mode`
   (`quick`, `deep` or `deepen`), `tars-strategy` (`fresh`, `deepen`,
   `refresh` or `combined`), `tars-domains-used`, `tars-combos-run`,
   `tars-ideas-generated`, `tars-ideas-passing-score`, `tars-loved-count`,
   `tars-liked-count`, `tars-skip-count`, `tars-created`. Body: the full review
   output, the domains and the brief summary.
4. **Journal pointer**: `create_note` with `tags: [tars/journal, tars/analysis]`,
   `tars-date`, `tars-created`, and a one-line body: "Ideation
   session [[session]]: C combos, R raw ideas, L loved, K liked. Domains: ...".

## Next steps as task proposals

For each loved idea whose next step passes the accountability test, ask: "Idea
N has a concrete next step: '<step>'. Propose it as a task? [Yes / No]". On
yes, stage it with `proposals(action="stage")`; it stays a proposal until
approved (core → "Review gates and autonomy tiers").

## Domain history

Update the project note so deepen and refresh work next time. Each entry in
`tars-domain-families`:

```yaml
- family_name: "Evolutionary biology"
  sub_domains_used: ["Phylogeography", "Syndromic surveillance"]
  produced_loved: true
  mechanisms_extracted:
    - "threshold dynamics: adoption becomes self-sustaining above a critical mass"
  last_used: "YYYY-MM-DD"
```

For each family used this session: find or create its entry, add new
sub-specialties (deduplicated), set `produced_loved` if any loved idea came
from it, append the mechanisms of its loved ideas, and set `last_used`.

Grow `tars-forbidden-topics` from every idea that scored ≥ 4.0, flagged or
not: condense each thesis to a 5 to 10 word phrase naming the angle, not the
source domain ("pricing at the self-reinforcing adoption threshold"). This
stops future sessions recycling the same angles.

Write both with one `update_frontmatter(file=<project>, updates={...})`.

## Closing summary

```
**Session saved.** N idea(s) added to contexts/ideation/<slug>/ideas/

Next session recommendation:
```

- Two or more loved: "Deepen will explore new sub-specialties in [families
  with loved ideas]. Refresh will find new disciplines with the same
  mechanism as '<mechanism>'."
- Zero or one loved: "Next session will use fresh domains; this session's
  families didn't produce strong collisions, so a new set will scatter wider."

End with: "To continue, say 'another round' or use `/ideate deepen`."

Then close the session log (`converge.md` → "Closing"): `complete` when
anything was loved or liked, otherwise `clearer` or `abandoned` as fits.

## Signals for next time

Note, without interrupting the review: "too obvious" means more distant
domains or a higher threshold next session; "seen these before" means the
forbidden topics are incomplete; five or more loves at once marks those
families as productive for deepen.
