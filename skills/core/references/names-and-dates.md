# Names and Dates Reference

Load this when input names people or uses relative dates, before anything is
linked, staged or written. A wrong name or date propagates into memory,
journal and tasks and has to be cleaned up across many notes, so resolve
before you write.

## Name resolution

Resolve every person name to its canonical form before downstream work:

1. `resolve_alias(name=..., kind_hint="person", context=...)` for known
   aliases, short names and abbreviations.
2. `search_by_tag(tag="tars/person", query=...)` for people notes.
3. Context, before asking: calendar attendees for a meeting, roles and teams
   mentioned in the material, recent interactions in people notes.
4. Still ambiguous: ask one multiple-choice question, for example "Which
   Alex? 1) Alex Example (Engineering) 2) Alex Sample (Sales) 3) Someone
   new". Unattended: keep the name as plain text and list it as an open
   question.

Never guess. If you are not confident, do not link, stage or write against
that name. Form the link itself with `format_wikilink` (core → "Wikilink
discipline"). Record a newly learned variant on the person's note
(`update_frontmatter`, key `aliases`) so the next lookup resolves it.

## Dates

Never write a relative date in output or state; resolve to YYYY-MM-DD against
today's date first, and resolve before querying any provider.

| The user says | Resolves to |
|---|---|
| today / tomorrow | current date / +1 day |
| this week | Thursday of the current week |
| next week | Monday of next week |
| this month | third Monday of the current month |
| end of month | last day of the month |
| later, or no date | no date (backlog) |

These defaults give a due date that leaves room to finish within the stated
period. A date the user states explicitly always wins.
