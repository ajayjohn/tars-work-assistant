# Workspace retrieval for answers

Load when a lookup needs more than one obvious search: which helper call to
make per question type, how to widen a miss, and how much to read. Connected
sources (email, messages, documents, wiki, project-tracker, people-directory)
follow `skills/core/references/research.md` instead.

## Search, never scan

Every workspace lookup goes through the index: `search_by_tag` (tag plus
optional `query` and `frontmatter` filters with `__gte`, `__lte`, `__gt`,
`__lt`, `__ne` suffixes), `fts_search` (keyword/BM25; `scope` `memory`,
`journal` or `transcripts`), `semantic_search` (paraphrase recall over prose;
`scope` `journal`, `transcripts`, `contexts` or `all`, optional `since` /
`until`), `entity_timeline` (dated records for one subject, newest first) and
`context_bundle` (workspace map plus timeline for a broad question). Folder
walks miss aliases and read far more than the answer needs.

## Recipes by question

**Schedule, availability, agenda.** `resolve_capability(capability="calendar")`;
on `resolved`, call the returned `tools` (never a hard-coded provider tool).
Query only the target dates. Enrich with attendee person notes and tasks due
that day (`resolve_capability(capability="tasks")`). If the calendar is not
resolved, say so once and offer only what the workspace records, labelled as
such.

**Person.** `search_by_tag(tag="tars/person", query="<name>", limit=5)`, then
`read_note` on the match. Recent contact:
`search_by_tag(tag="tars/meeting", query="<name>", limit=5)`.

**Meeting history.** `search_by_tag(tag="tars/meeting", query="<topic or
person>", limit=10)`, or with
`frontmatter={"tars-date__gte": "YYYY-MM-DD"}` for a window. If the summary
lacks the detail, `semantic_search(scope="transcripts", query=...)` or the
transcript fallback in `references/transcripts.md`.

**Tasks.** The `tasks` capability owns live task state; call its tools for
owner, due date and status filters. Workspace task notes:
`search_by_tag(tag="tars/task", frontmatter={"tars-status": "open",
"tars-due__lt": "<today YYYY-MM-DD>"}, limit=50)` for overdue items.

**Where something stands.** Live system of record first (`project-tracker`,
`focus-areas`, `tasks`), then the living note (`read_note`), then recent
journal entries and correspondence inside the status freshness window. Report
evidence with dates; there is no status or health field to read.

**Decisions.** `search_by_tag(tag="tars/decision", query="<topic>", limit=10)`;
if nothing, search meeting journals and read their Decisions sections.

**What changed and when.** `entity_timeline(query="<subject>")`; it flags
superseded records. The living note still holds the current truth.

**General knowledge.** In order, stopping when answered:
`fts_search(scope="memory", query=..., limit=10)`; task notes and the tasks
provider; `semantic_search(scope="journal", query=..., limit=10)`;
`semantic_search(scope="contexts", query=..., limit=5)`; transcripts; connected
sources per the research protocol; the web only for genuinely external facts.
`context_bundle(query=...)` is a good first call for a broad question.

## When an entity is not found

1. `resolve_alias(name="<name>")`.
2. A partial match: `search_by_tag(tag="tars/person", query="<last name>")`.
3. A related entity: the team, focus area or initiative the subject belongs to.

Only after these say the entity is unknown.

## Dates

Resolve before querying, in the `timezone` setting (`read_setting(key="timezone")`):

| User says | Query |
|---|---|
| today / tomorrow / yesterday | that `YYYY-MM-DD` |
| this week / last week | Monday to Sunday of that week |
| "last meeting with X" | meeting journals for X, newest first |
| a month name | first to last day of that month, current or most recent year |

## Semantic search first run

`semantic_search` downloads an embedding model on first use (about 80 MB, a
minute or less). If the workspace has no `_system/embedding-cache/`, say this
once per session before the first call so the pause is not mistaken for a hang.

## Read budgets

Search results are cheap; full reads are not. Default ceilings per question:

| Source | Full reads |
|---|---|
| Memory notes | 5 |
| Journal entries | 3 |
| Transcripts | 2, only when the journal lacks the detail |
| Contexts | 2, only for deep-detail questions |
| Tasks | active list unless another is needed |
| Calendar | target dates only |

Connected sources have their own per-source budget
(`research.query_budget`). Hitting a ceiling is a reason to list the gap under
"Not checked", not to keep reading.
