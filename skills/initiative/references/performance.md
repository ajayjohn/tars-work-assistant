# Initiative: performance mode

A KPI report with trends for the teams and areas the owner defines. It covers
operational metrics, not focus-area status. A leader acts on it, so every number
comes from a query and every gap is named.

## Sequence

1. Read `_system/kpis.md` with `read_system_file`: which teams or areas to
   report on, which metrics, and where each metric comes from. When it lists
   nothing, say so and stop rather than inventing metrics.
2. Query each metric's source. Resolve `project-tracker`, `data-warehouse` and
   `analytics` with `resolve_capability`; time-tracking and monitoring only when
   `_system/kpis.md` names them and they resolve. Up to 3 tracker queries per
   team or area; up to 3 related notes for context.
3. Compute trends: current period (last two weeks or current sprint) against
   the previous one. Improving or declining when the change exceeds 10%,
   otherwise stable.
4. Flag a metric that crossed a negative threshold (for example a defect rate
   above 15%), declined for two or more consecutive periods, has items blocked
   more than 5 days, or has missing data (query failed or source unresolved).
5. Write the report and save it to the journal.

Typical tracker metrics: velocity (completed items per sprint), cycle time,
open bugs by severity, blocked items, sprint completion, deployment frequency.

## Report

```markdown
## Performance report: YYYY-MM-DD

### [Team or area]

| KPI | Current | Previous | Trend | Status |
|-----|---------|----------|-------|--------|
| [Metric] | [Value] | [Value] | [Improving/Declining/Stable] | [OK/Warning/Critical] |

### Flagged issues
- [Issue with specific data and timeline, or "None"]

### Recommended actions
- [Data-driven recommendation with priority]

### Data source notes
- [Limitations or gaps in metric collection]
```

Repeat the section per team or area. The flagged-issues and data-source
sections always appear, even when empty, so a reader can tell "nothing wrong"
from "not checked".

## Saving

```text
mcp__tars_vault__create_note(
  path="journal/YYYY-MM/YYYY-MM-DD-performance-report.md",
  name="YYYY-MM-DD Performance Report",
  frontmatter={
    "tags": ["tars/journal"],
    "tars-date": "YYYY-MM-DD",
    "tars-title": "Performance Report",
    "tars-type": "performance",
    "tars-created": "YYYY-MM-DD"
  },
  body=<report>
)
```

Never fabricate a metric: a failed query is reported as a gap.
