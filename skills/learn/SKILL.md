---
name: learn
description: 'Durable memory, wisdom, patterns and calibration. Use when the user says "remember this", "remember that", "save to memory", "learn from this", "calibrate".'
triggers: ["remember this", "remember that", "save to memory", "learn from this", "extract wisdom", "this changed", "note that", "calibrate", "learn how I work", "learn from that session"]
user-invocable: true
help:
  purpose: |-
    Extract durable facts, wisdom, and observed preference patterns from user
    input while preventing memory bloat and silent persistence.
  use_cases:
    - "Remember that Alex Example prefers email."
    - "Save this decision."
    - "Learn from this article."
    - "This changed since last week..."
  scope: memory,wisdom,learning,patterns,calibrate,session-logs
---

# Learn

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

## "Remember this" goes here

Every request to remember, save or note something durable ("remember this",
"save to memory", "note that", "this changed") is handled by this skill and
written to the workspace's `memory/` through the helper. Never write it to the
host's own memory files: the workspace is the source of truth, and anything
saved elsewhere is invisible to briefings, the sweep and every other device.

## Stance

Learn is how TARS gets smarter without the owner writing documentation. Treat
short context crumbs as valid input; a busy owner should not need a full
transcript. Be highly selective: most inputs add nothing durable, and memory is
not a task tracker or an event log. The consumer is every later skill that
reads `memory/`, so a saved fact must be findable, current and attributable.

## Modes

| Mode | Use when | Reference |
|---|---|---|
| Memory (default) | A durable fact, correction, preference, relationship or decision | `references/memory.md` |
| Wisdom | An article, podcast, book, video, paper or other learning content | `references/wisdom.md` |
| Patterns | Review telemetry-derived user-model and workflow proposals (also run by weekly maintenance) | `references/patterns.md` |
| Calibrate | Build or refresh the user model and working agreement in a short conversation | `references/calibrate.md` |
| Session logs | A thinking session's log is closed, or "learn from that session" | `references/session-logs.md` |

If memory versus wisdom is genuinely unclear, ask once: save as a fact, or
extract insights from it as learning content? Collaborative meetings go to the
meeting skill, not wisdom.

## Gotchas

- Check the workspace before proposing anything (`resolve_alias`,
  `fts_search`, `read_note`). One subject has one living note.
- Every candidate passes all four durability tests
  (`skills/core/references/review-gates.md`) and is classified `NEW`,
  `UPDATE`, `REDUNDANT` or `CONTRADICTS`. When in doubt it does not pass.
  Scheduling logistics, "met with" or "emailed" event logs and vague
  references ("discussed the timeline") never pass.
- Apply by tier (core → "Review gates and autonomy tiers"): what the owner
  states directly in this session is written at once and listed in the reply;
  replacements from indirect sources, decisions, working preferences and
  anything evaluative about a person wait for one numbered review.
- Never persist an unresolved or ambiguous name. Ask which person is meant
  (attended) or hold the item (unattended).
- Negative or sensitive content about a person is always confirm-tier: offer
  save with flag, rephrase, or skip.
- Never resolve a contradiction yourself; show both values with sources and
  dates and ask which is current.
- Living notes change with `update_section` and a `source`, never with
  `append_note` or dated "Update" blocks.
- More than ten memory changes from one input: stop and confirm the batch
  before writing any of them.
- Follow-up actions are staged with `proposals`, never created as tasks here.
- From a session log, lines from a simulated voice ("(simulated)") never
  become a person's view in memory; open logs are not read, they are resumed.
- Before writing any decision record, offer the pressure test
  (`skills/think/references/refine.md`); decisions stay confirm-tier.
- Pinned user-model fields and pinned workflows are never proposed for change.
- Unattended (core → "Unattended runs"): ask nothing, write silent-tier items
  only; stage the rest in the owner queue (`kind="confirm"` for a held fact,
  `kind="question"` for an open question, `skills/core/references/pending.md`).
