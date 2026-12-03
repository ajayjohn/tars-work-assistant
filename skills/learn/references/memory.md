# Memory

Persist durable facts, preferences, corrections, people, focus areas,
initiatives, decisions, products, vendors, competitors and organisational
context. Load `skills/core/references/knowledge-model.md` first: it defines
living notes versus records, source authority and the write tiers.

## Find the delta

Read the input fully and name what is new, what contradicts existing memory,
and what combines with context into a deeper insight. If there is no delta,
reply "No action: nothing new" and stop.

Resolve every name with `resolve_alias(name)`. Ambiguous or unknown names are
resolved before anything is written: attended, ask with numbered candidates
("Who is Dan here? 1. Dan Example (Engineering) 2. Dan Sample (Infrastructure)
3. Someone new"); unattended, hold the item.

For each subject, look for what is already known:
`search_by_tag(tag="tars/<type>", query)`, `fts_search` for paraphrases (a
different wording of a known fact is `REDUNDANT`), then `read_note` on the
matches. Identical knowledge: reply "Already in memory" and stop.

## Durability

All four tests in `skills/core/references/review-gates.md` must pass.

| Passes | Why |
|---|---|
| "Alex prefers data in tables, not paragraphs" | changes every future message to Alex |
| "The vendor contract renews in June 2027" | lookup value for months |
| "We decided to delay phase 2 for the migration" | lasting effect on planning |
| "Sam is the new VP of Engineering" | durable org fact; changes routing |

| Fails | Why |
|---|---|
| "I have a meeting with Sam tomorrow" | schedule item |
| "We discussed the timeline" | vague |
| "Emailed Alex about the update" | event log |
| "The server was down for two hours today" | transient incident |

## Where it goes

| Type | Folder | Tag |
|---|---|---|
| Person | `memory/people/` | `tars/person` |
| Focus area (unless a `focus-areas` provider owns them) | `memory/focus-areas/` | `tars/focus-area` |
| Initiative | `memory/initiatives/` | `tars/initiative` |
| Decision (a record) | `memory/decisions/` | `tars/decision` |
| Product | `memory/products/` | `tars/product` |
| Vendor (we hold a contract or service relationship with them) | `memory/vendors/` | `tars/vendor` |
| Competitor (competes for the same customers) | `memory/competitors/` | `tars/competitor` |
| Organisational context | `memory/org-context/` | `tars/org-context` |

## Tier and sensitivity

Classify each item `NEW`, `UPDATE`, `REDUNDANT` or `CONTRADICTS`, naming the
section it changes. Drop `REDUNDANT`. Additive facts are silent; replacing a
fact is confirm unless the owner stated it directly in this session;
contradictions from indirect sources are always confirm and show both values
with sources and dates.

Scan person content for negative judgements (slow, political, difficult,
unreliable, hostile, underperforming and the like). Such an item is confirm
tier with three choices: save with flag (add `<!-- tars-flag:negative
YYYY-MM-DD -->` beside it and set `tars-has-flagged-content: true` on the
note), rephrase (ask for a neutral version and re-test it), or skip.

## Review and write

Write silent-tier items, and facts the owner stated directly in this session,
right away; listing them in the reply is their review. Show confirm-tier
items as one numbered list in the format of `review-gates.md` and write only
what is approved.

- New subject: `create_note` with `template=<type>`, filling the template
  sections; the helper validates frontmatter and registers aliases.
- Existing subject: `update_section(file, heading, content, source, tier)`
  with the section rewritten as the merged current truth.
- A turning point: one line in `## Milestones` (at most seven).
- A decision replacing another: `create_note` for the new decision, then
  `supersede_note(old, new, approved=true)`.

Form every wikilink with `format_wikilink` (core → "Wikilink discipline").
The helper logs each change in `_system/changelog/` and keeps a backup.

## Reply

```markdown
## Memory updates
| Action | Note | Summary |
|---|---|---|
| Updated | memory/people/alex-example.md | Now leads the platform team |
| Held | memory/vendors/example-co.md | Renewal date conflicts with the contract note (confirm) |
| Skipped | | "Discussed timeline": not durable |
```

When nothing qualified, say so with the specific reason (for example "all
items were scheduling logistics").
