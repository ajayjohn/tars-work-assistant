# Tasks: extract mode

Turn the commitments in a piece of text (transcript excerpt, email,
conversation, rough notes, an inbox item, or a hand-off from the meeting
workflow) into tasks the owner approves. The accountability test, duplicate
check, and attended/unattended split are in the card; this file holds the
detail.

## Find candidates

Collect every phrase that signals a commitment before judging any of them:
direct commitments ("I'll...", "I need to..."), assignments ("Can you...",
"Alex will..."), deadline signals ("by Friday", "before the end of..."),
explicit markers ("Action item:", "TODO:", "Next step:"), conditional
commitments ("once Y lands we need to..."), and agreements ("we agreed to...",
"the plan is to..."). Filtering happens in the accountability test, so a
missed candidate is worse than an extra one.

## Resolve metadata

**Owner.** Resolve each name with `resolve_alias(name=...)`. If that fails,
try `search_by_tag(tag="tars/person", query=<name>, limit=5)` and context
(role or team mentions). Ask once, batched, for names still unresolved. "I",
"me" and first-person commitments in the owner's own text are the owner.

**Due date.** Always an absolute YYYY-MM-DD:

| Said | Resolves to |
|---|---|
| today / tomorrow | that date |
| this week | Thursday of the current week |
| next week | Monday of next week |
| Friday / next Friday | the first such day after today |
| end of month / quarter | its last day |
| later, or nothing | no due date (backlog) |

**Source.** The record it came from, as a wikilink from `format_wikilink`
(for example the meeting's journal note or the inbox item); `email` with the
subject in the body; `direct` for something said in this conversation.

**Initiative.** When the task clearly belongs to one, find it with
`search_by_tag(tag="tars/initiative", query=<keywords>, limit=3)` and link it
in `tars-initiative`. Never ask the user to classify it.

**Category.**

| Condition | `tars-category` |
|---|---|
| Due date, owner is the user | `active` |
| Due date, owner is someone else | `delegated` |
| No due date | `backlog` |

**Priority.** `high` for explicit urgency ("ASAP", "critical") or a deadline
within three business days; `medium` for a deadline within two weeks; `low`
for later deadlines, backlog, or explicit de-prioritisation ("when you get a
chance").

**Blocked by.** When the text says the task waits on another task or a
decision, record it in `tars-blocked-by` (list of wikilinks).

## Review (attended)

Show every candidate in one numbered list, so the user sees what was
filtered and why:

```
9 possible tasks; 5 pass the accountability test.

  1. [KEEP] Review hiring plan (you, due 2026-03-25, high)
  2. [KEEP] Share migration report (Alex Example, due 2026-03-24, medium)
  3. [KEEP] Update API documentation (you, due 2026-03-28, medium)
  4. [KEEP] Schedule vendor demo (Sam Example, due 2026-03-26, low)
  5. [KEEP] Draft budget proposal (you, due 2026-03-31, high)

  -- Filtered out --
  6. "We should think about Q4": no owner, not concrete
  7. "The team needs to align on priorities": no owner
  8. "Keep an eye on the timeline": not verifiable

  -- Duplicates --
  9. "Review hiring plan": already open since 2026-03-18

Create which? all / 1, 3 / all except 4 / move 7 to keep / none
```

`move N to keep` overrides a filter: ask for the missing owner, or for a
concrete rephrasing, before keeping it. No reply, or `none`, creates
nothing. When the meeting workflow hands over candidates, this review still
happens; it is the owner's approval.

## Unattended

Stage the kept candidates with `proposals(action="stage", items=[...])`
(`kind: "task"`, `title`, `person` = owner, `due`, `source`, `source_link`,
and `evidence`: the sentence that made it a commitment). Also stage in the
provider's proposed view when it declares `supports_proposed`, passing its
id as `external_id`. Filtered candidates are not staged; list a count of
them as a queue question (`kind="question"`) only when an owner was ambiguous.

## Create (after approval)

With a tasks provider, create each approved task there as the extension
instructs, carrying owner, due date, priority and a link back to the source.

Without one, create a workspace task note:

```
mcp__tars_vault__create_note(
  path="tasks/YYYY-MM-DD-task-slug.md",
  frontmatter={
    "title": "Review hiring plan",
    "tags": ["tars/task"],
    "tars-status": "open",
    "tars-owner": <format_wikilink for the owner>,
    "tars-due": "YYYY-MM-DD",            # omit for backlog
    "tars-priority": "high | medium | low",
    "tars-source": <source>,
    "tars-initiative": <wikilink>,       # optional
    "tars-category": "active | delegated | backlog",
    "tars-created": "YYYY-MM-DD"
  },
  body="# Review hiring plan\n\n<one or two lines of context and the evidence>\n"
)
```

`title` and the body H1 are the same human-readable phrase, not the slug.
The helper validates keys against the schema, logs the write, and keeps a
backup; freshness is computed later, never written.

## Report

After creating, show one compact table: task, owner, due, category,
priority, source; then one line each for duplicates skipped, items filtered,
and items the user left out. Dates absolute.
