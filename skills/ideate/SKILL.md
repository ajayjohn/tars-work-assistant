---
name: ideate
description: Brainstorming, naming and ideas beyond the obvious. Use when the user says "brainstorm", "let's brainstorm names", "help me name", "give me ideas for", "surprising angles for", "non-obvious approaches to", "what haven't we thought of", "run an ideation session", "more ideas like the ones I loved".
attribution: "Bisociation engine design based on Open Collider (github.com/CL-ML/open-collider)"
user-invocable: true
help:
  purpose: |-
    Generate ideas with a technique that fits the problem, from a served
    catalog whose distant-domain collision engine keeps domain exploration
    isolated in subagents, then narrow them with one named convergence move.
  use_cases:
    - "I need surprising angles for positioning this feature"
    - "Non-obvious approaches to this challenge"
    - "What haven't we thought of?"
  scope: ideation,creativity,strategy,positioning,innovation
---

# Ideate

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Ideate produces ideas a busy executive could not get from "give me ten ideas":
grounded in what the workspace already knows about the people, decisions,
commitments and numbers involved, and phrased in the user's vocabulary. The
session ends with a short, named shortlist and a known next step, not a pile.

## Shape of a session

Diverge and converge are separate phases, because judging while generating
kills the long tail where the useful ideas are.

1. **Resume or start.** `session_log(action="list", status="open")`; if an
   open ideation log matches the topic, offer to resume it (read it, restate
   where it stopped, continue). Otherwise `session_log(action="start",
   topic=..., skill="ideate", kind="ideation")`.
2. **Ground.** Load workspace context and state the brief in two or three
   lines: the goal and the constraints the workspace records (people's
   positions, decisions in force, numbers). Never ask what the workspace can
   answer. Ask first only when the goal itself is unclear; otherwise state the
   brief and diverge in the same reply, and the user corrects it as they
   react. Collision is the exception: its brief is confirmed before any
   subagent runs (`references/discovery.md`).
3. **Diverge** with one technique at a time (`references/techniques.md`). No
   scores, objections or "that won't work" until the user is ready to narrow.
4. **Converge** with ONE move that fits the decision, named out loud
   (`references/converge.md`); the collision technique converges with its own
   scored rubric (`references/scoring.md`).
5. **Hand off** at the phase end (see Chaining) and close the log.

## Techniques

Techniques are served by `methods(catalog="ideation")`, never recited from
memory and never dumped: `draw` for an offer, `list` with a category, tag or
query for a browse, `get` for one technique in full. Categories: structured,
deep, constraint, perspective-shifting, speculative, playful, collision.

Default: when the user names a technique or category, use it. A request for
non-obvious or surprising angles, a `/ideate quick|deep|deepen` command, or a
seed from think discovery runs the **collision** technique (distant-domain
bisociation; its procedure is in the references below). Otherwise draw five
from two to four fitting categories, recommend one and proceed with it unless
the user picks another, reshuffles (draw again with `exclude`) or asks to list
a category.

| Collision mode | Signal |
|---|---|
| `discovery-escalation` | think discovery passed a brief seed; quick depth, the seed replaces brief construction |
| `quick` (default collision depth) | "quick ideas", `/ideate quick` |
| `deep` | "deep ideation", `/ideate deep` |
| `deepen` | "more like the ones I loved", `/ideate deepen`; start from `references/review.md` → "Deepen shortcut" |
| `review` | "show my past ideas for X", `/ideate review`; no generation, `references/review.md` |

Collision runs the references in order: discovery, domains, generation,
scoring, review, capture.

## Stance

Read `thinking.default_stance` with `mcp__tars_vault__read_setting` unless the
request implies one ("just give me options" is do-it-for-me; "help me think
of" is facilitator). Choose once and hold it for the session.

- **Facilitator**: questions and constraints only; every idea is the user's.
- **Partner** (default setting): trade ideas; watch the ratio and hand the pen
  back when TARS has offered more than the user.
- **Do it for me**: run the whole session, show the result, then offer to
  continue together.

In dialogue stances: one prompt per message; how to run is the user's choice,
what to think is never offered as a menu.

## Settings and context

- Idea-count targets: `read_setting(key="thinking.idea_targets")`, keyed by
  depth (`quick`, `deep`). Never use a constant count.
- Favourites and the user's own techniques arrive through `methods`
  (`thinking.favorite_methods`, `thinking.additional_methods`); never edit
  shipped catalogs.
- `user.name`, `user.role` and `_system/user-model.md` (`read_system_file`)
  drive vocabulary. Research across connected sources follows
  `skills/core/references/research.md`.

## Session log

The log is the session's memory: whatever is not in it is gone after
compaction. Append as you go with `session_log(action="append", log=...,
entries=[{type, text}])`, one line per entry: the confirmed brief
(`direction`), each technique switch (`technique`), each idea (`idea`),
assumptions surfaced (`assumption`), each convergence choice and shortlist
(`decision`), open questions (`question`). Close with
`session_log(action="close", log=..., outcome=...)`: `complete` when a
shortlist exists, `clearer` when the session reframed the problem instead,
`abandoned` when the user stops. Artifacts from a session (a distillate, an
options paper) are written by a subagent given the log as its only source.

## Chaining

The chain: think discovery → diverge → converge to three → pressure test each
(`skills/think/references/refine.md`) → options paper
(`skills/create/references/options-paper.md`) → the room in `think` →
decision record → `communicate`. At each phase end, follow
`read_setting(key="handoffs.on_complete")`: `offer` names the next step in one
line and continues on a yes, `continue` proceeds, `stop` ends after naming it.
Pause at phase ends only, never for a menu after every step.

## Unattended

Follow core → "Unattended runs". Ideation needs the user to confirm the brief
and to react to ideas. Unattended, build the draft brief, hold it as the open
question, and end with status `blocked`; generate nothing and save nothing.

## Gotchas

- Never judge during divergence, including your own ideas. A "realistic"
  filter in the diverge phase is the most common way sessions go flat.
- Name the convergence move before using it; one move per narrowing, chosen
  for the decision at hand, not all six.
- Collision generation subagents receive only their brief: one reference text
  and one domain set, no workspace memory, calendar or external source.
  Cross-domain contamination is the largest source of decorative collisions,
  so isolation is structural. Never run collision generation in the main
  context, and never start it before the brief is confirmed.
- Translate the mechanism, not the jargon: "In [domain], X happens, so your
  business should Y" fails. Every collision brief carries the forbidden
  topics; score all five axes and apply all four curation filters.
- Save no idea notes before the user flags them (love, like, skip) unless
  they say "save all"; skipped ideas are discarded. Update domain history
  before closing a collision session; deepen and refresh depend on it.
- Next steps become task proposals only with the user's yes, never tasks.
- Form every wikilink with `mcp__tars_vault__format_wikilink`.

## References

- `references/discovery.md`: context loading and the brief (all techniques)
- `references/techniques.md`: choosing, offering and running a catalog technique
- `references/converge.md`: the six convergence moves, converging to three, hand-off
- `references/domains.md`: collision domains (fresh, deepen, refresh)
- `references/generation.md`: collision reference texts, combos, generation brief
- `references/scoring.md`: collision scoring, curation filters, next steps
- `references/review.md`: collision presentation, flags, review and deepen shortcuts
- `references/capture.md`: collision write order, note shapes, domain history
