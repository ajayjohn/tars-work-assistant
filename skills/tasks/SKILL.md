---
name: tasks
description: 'Extract accountable tasks and manage open ones. Use when the user says "extract tasks from", "what''s on my plate", "show tasks", "mark done", "task review".'
triggers: ["extract tasks from", "what's on my plate", "show tasks", "mark done", "task review"]
user-invocable: true
help:
  purpose: |-
    Turn commitments in any text into concrete, owned, verifiable tasks
    (extract), or review, rank, complete and tidy open tasks and promote
    staged proposals (manage). Tasks that are clearly the owner's are tracked
    without asking; anything else waits for a yes.
  use_cases:
    - "Extract tasks from this email"
    - "What's on my plate today?"
    - "Show me overdue tasks"
    - "Mark [task title] done"
    - "Review my proposed tasks"
  scope: tasks,extraction,manage,accountability,proposals
---

# Tasks

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

The owner's task list should hold only real commitments: each one concrete,
owned by one person, and checkable, with no duplicates and nothing the owner
would not recognise as theirs. A short trustworthy list beats a complete noisy one.

## Where tasks live

Resolve `resolve_capability(capability="tasks")` once per run.

- `resolved`: the provider is the task store; read and write it as the loaded
  extension instructs. Note whether it declares `supports_proposed`.
- `unresolved` (no provider): task notes in `tasks/`, tagged `tars/task`,
  written with `mcp__tars_vault__*` tools only.
- `ambiguous`: follow core → "Degradation messaging convention"; do not guess.

## Modes

| Signal | Mode | Reference |
|---|---|---|
| Text with commitments; "extract tasks from..."; called by meeting or another skill | extract | `references/extract.md` |
| "What's on my plate", "show tasks", "task review", "mark X done", "reprioritize", "review proposals", "clean up tasks" | manage | `references/manage.md` |

Load the mode's reference before acting; it holds the metadata rules, the
review layout, and the tool calls.

## Accountability test

Every candidate must pass all three before it can be kept, even when the
source labels it "Action item" (labels are often aspirational):

| Criterion | Pass | Fail |
|---|---|---|
| Concrete: a specific deliverable or action | "Review hiring plan" | "Think about Q4" |
| Owned: one named person | "Alex will send the report" | "The team needs to align" |
| Verifiable: a clear done state | "Share report by Friday" | "Stay on top of things" |

Cite the failure reason: no owner ("we", "the team", "someone"), not
concrete ("look into", "keep an eye on"), not verifiable (ongoing or
monitoring language), or not actionable (an observation or a wish). A failed
item can be kept only when the user overrides it and supplies what is
missing (an owner, or a concrete rephrasing).

## Duplicate check

Before creating or promoting anything, search open tasks by title keywords
and owner (provider search, or `search_by_tag(tag="tars/task",
frontmatter={"tars-status": "open"}, query=...)`), and the queue with
`proposals(action="list", status="active")`.

- Same task, same owner: skip and say "already exists" with its date.
- Similar task, same owner: show both and let the user choose.
- Same task, different owner: allowed; people can own parallel work.

## Attended and unattended

Unattended is decided only by core → "Unattended runs" (a scheduled-run
prompt, or the run says it is unattended). Follow that contract.

- **Attended extract**: stage the kept candidates, then one numbered review of
  every candidate (tracked, waiting for a yes, filtered with reasons,
  duplicates). Ask only about the ones waiting.
- **Unattended extract**: create nothing in the task store. Stage each kept candidate with
  `proposals(action="stage", items=[{kind: "task", title, person, due,
  window, source, source_link, evidence, yours, involves}])`; when the provider declares
  `supports_proposed`, also stage it in the provider's private proposed view
  and pass that id as `external_id`. Respect what the helper rejects (caps,
  duplicates). Stage an ambiguous owner or date as a queue question. End
  with the status line, assumptions and "N added to your queue".
- **Attended manage**: show the list and open proposals; act only on the
  user's numbered choices.
- **Unattended manage**: read and report only; complete, archive, promote or
  reprioritize nothing. One exception: a task the owner closed or reopened on
  their board. That tap is their approval for that one task
  (`skills/board/references/refresh.md`, "Taps on linked tasks").

## Proposals

Every task found by the sweep, live capture or extraction is staged in the
owner's private queue. One that is clearly the owner's (`yours: true`,
`involves: []`, exact words, a source) is `tracked` at once while
`tasks.tracking` is `auto`; the rest wait for a yes. Load
`skills/core/references/pending.md` ("Tracking tasks without asking") for what
counts as clear. Tracked tasks are the owner's work: list, rank and close them
with the rest. Only a yes puts one in the task store:
`proposals(action="resolve", ids, decision="promote", approved=true)` only
after the user's reply, then create each returned item in the task store.
When the provider declares `supports_proposed`, promote the provider's
proposed item (its `external_id`) instead of creating a second copy.
`handled` closes an item on the owner's word and is not a judgement on it;
`dismiss` takes a `reason`. When either returns an `external_id`, close that
item in the provider too, and say so if that fails. `defer` and `discussed` need no task write.

## Ranking and staleness

Freshness is computed, never stored or typed in: rank open tasks with the
`freshness` tool (fresh and aging first, by weight, then due date and
priority). Stale and expired tasks never appear in daily lists; they come
back once a week in the "still relevant?" batch with any evidence of
completion, or when the user asks to clean up tasks. Nothing is closed,
archived or re-prioritised automatically; each change waits for the owner.

When `resolve_capability(capability="availability")` resolves, a review that
covers dates the owner is away calls `away_plan` with the open tasks as
`items`, flags each task in `due_while_away`, and suggests moving, delegating
or finishing it before departure. Nothing is rescheduled without the owner's yes
(`skills/briefing/references/away.md`).

## Gotchas

- Dates are absolute (YYYY-MM-DD) in every output and field; resolve
  "Friday" or "end of month" before showing the review.
- Owners use canonical names (`resolve_alias`); ask once, batched, for names
  that do not resolve rather than guessing a person.
- Form wikilinks with `format_wikilink` (core → "Wikilink discipline");
  never link to a note that does not exist; write the name as plain text.
- Do not write `tars-age-days` or `tars-escalation-level`: they are retired,
  and the schema refuses keys it does not list.
- `title` in frontmatter must equal the body H1 (task-viewer compatibility).
- Keep `tars-source` intact on every edit; it is how a task traces back to
  the meeting or message it came from.
- Proposals are the owner's alone: never put them in drafts, shared notes,
  or anything sent to someone else.
- Completing or archiving a task needs explicit confirmation; deleting needs
  an explicit instruction. Default to archiving (`archive_note`).
- An unresolved tasks provider is not an error: use workspace task notes and
  say so once (core → "Degradation messaging convention").
