# Domain generation

Goal: structurally distant domain families whose active principles produce
genuine bisociation, not surface analogy. The main agent does this alone,
with no workspace reads beyond the project note.

## Strategy

| Condition | Strategy |
|---|---|
| New project, quick | fresh, 2 families |
| New project, deep | fresh, 4 families |
| Continuing project, no loved ideas | fresh, same count as the mode |
| Continuing project with loved ideas (deepen, or deep from session 2) | deepen + refresh, 2 families each |

For a continuing project, read `tars-domain-families` from the project note.
Each entry has `family_name`, `sub_domains_used`, `produced_loved`,
`mechanisms_extracted` and `last_used`.

## Fresh

Maximise structural distance, not surface distance: two fields can share
causal architecture while having nothing in common on the surface. Choose
families that:

- have zero surface connection to the project's domain or industry;
- study mechanisms that can transfer: incentives, feedback loops, selection
  pressure, thresholds, cascades, information asymmetry;
- produced counter-intuitive mechanisms that surprised their own field;
- are not already in the project's domain history.

Exclude management, business strategy, economics and psychology: they sit too
close to executive work to collide with it. Good sources include evolutionary
biology, materials science, military logistics, culinary chemistry,
epidemiology, ecological succession, theatrical direction, fluid dynamics,
ethology, mycology, geomorphology, aviation failure analysis, glaciology,
urban transit planning, marine navigation, immunology, animal husbandry, the
history of cryptography, paleontology, acoustical engineering and
crystallography.

For each family, pick 2 or 3 specific sub-specialties and write an active
principle for each:

> "A [specific specialist role] whose work reveals [a specific
> counter-intuitive mechanism]. [2-3 sentences on what makes it work and why
> it is non-obvious.] [An open question applying the mechanism to the
> project objective.]"

- Name a granular role ("wildfire behaviour analyst", not "fire expert").
- Name the mechanism, not just the field.
- 3 to 6 sentences, ending in the open question.
- The mechanism should be one that surprised the field when discovered.

Illustration only, do not reuse: "A wildfire behaviour analyst whose work
reveals that the fastest way to stop a fire is to start another one ahead of
it. Backburning consumes the fuel in the fire's path and starves its advance.
It works only when you know what the fire is chasing, not just where it is
heading. How might the product benefit from deliberately creating a smaller
version of the problem it solves, to exhaust the conditions that feed the
larger one?"

## Deepen

Load the project's loved ideas: `search_by_tag(tag="tars/ideation-idea",
query=<slug>, limit=20)`, keep `tars-flag: loved`, and read each one's
`tars-collision-domain` and `tars-collision-mechanism`.

Take the top 2 families by loved ideas produced (ties: most recent loved
idea). For each, write active principles for 2 new sub-specialties not in
`sub_domains_used`, each exploring a different mechanism from the one that
produced the loved idea. That is exactly 4 principles: a bounded expansion.

## Refresh

For each loved idea, extract the causal mechanism, not the domain label (not
"epidemiology" but "a threshold above which adoption sustains itself without
further push"). Find 1 or 2 disciplines with no surface overlap with the
original that study the same structural pattern, and write active principles
for them in the fresh format.
