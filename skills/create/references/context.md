# Create: context gathering (Step 3)

Ground the artifact in what the workspace and connected sources know, within a
small budget so the outline stays focused.

## Workspace sources

| Need | Call |
|---|---|
| Focus areas | `search_by_tag(tag="tars/focus-area", limit=20)`, then `read_note` for the ones the topic touches |
| Initiatives (background) | `search_by_tag(tag="tars/initiative", limit=20)`, then targeted `read_note` |
| Products | `search_by_tag(tag="tars/product", limit=20)`, then targeted `read_note` |
| Decisions | `search_by_tag(tag="tars/decision", query="<topic keywords>", limit=10)` |
| Audience and stakeholders | `read_note(file="<person>")` for audience adaptation and sensitivities |
| Reference material | `semantic_search(scope="contexts", query=...)` for prose-heavy material; otherwise `search_by_tag` plus targeted reads |
| Recent journal | `search_by_tag(tag="tars/journal", frontmatter={"tars-date__gte": "<YYYY-MM-DD>"})` |

Living notes are current truth; an older record's claim is cited "as of DATE"
(core → "Knowledge model").

## Data-backed claims

When the content cites metrics, usage, roadmap or design, resolve each source
before calling it:

```text
resolve_capability(capability="data-warehouse")
resolve_capability(capability="analytics")
resolve_capability(capability="project-tracker")
resolve_capability(capability="design")
resolve_capability(capability="wiki")
```

Resolve them in parallel. An unresolved source is skipped with the one-line
degradation message (core → "Degradation messaging convention"); the artifact
says where data is missing instead of estimating. Record each source used
(capability, resolved server, query or path) for the companion's
`tars-source-data`.

## Budget

| Resource | Budget |
|---|---|
| Memory | up to 5 targeted notes (stakeholders, focus areas, initiatives, decisions) |
| Contexts | up to 3 reference documents |
| Journal | up to 2 recent entries from the current month |
| Data sources | resolved in parallel; unavailable ones skipped with the degradation line |
