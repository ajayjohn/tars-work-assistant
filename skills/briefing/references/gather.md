# Briefing gather: subagent briefs

Calendar, tasks and memory reads are independent, so they may run as three
parallel subagents launched in one message. Each returns bounded JSON; the
main agent does all synthesis, questions and saving. A failed subagent never
fails the briefing: use what came back and name the gap once, following
the degradation messaging convention in the core skill.

Every brief either carries the extension instructions loaded in the
pre-flight or says: "The main agent makes all provider calls; use only the
data passed to you." Pass resolved `YYYY-MM-DD` dates, never relative ones.

## Calendar

Daily: the target date. Weekly: Monday through Sunday of the target week.

```text
Resolve the calendar provider with mcp__tars_vault__resolve_capability
(capability="calendar"). If it is unresolved, return status "not_configured".
List events for {start_date} through {end_date}. For each, record time, end
time, title, attendee names and location. Weekly: mark meetings with
leadership, clients or key stakeholders as priority "high", and list open
slots of 60 minutes or more (daily: 30 minutes or more).

Return only:
{"status": "ok|not_configured|error",
 "events": [{"date": "", "time": "", "end_time": "", "title": "",
             "attendees": [], "location": "", "priority": "high|normal"}],
 "open_slots": [{"date": "", "start": "", "end": "", "duration_minutes": 0}],
 "error": null}
```

## Tasks and focus areas

```text
Resolve the tasks provider with mcp__tars_vault__resolve_capability
(capability="tasks"). If resolved, list its open tasks (weekly: every list,
including delegated). Rank with mcp__tars_vault__freshness: pass the provider
tasks as items with scope="focus-areas", or scope="workspace" when no
provider is resolved; mode="{daily|weekly}". Do not drop, close or relabel
anything. Mark tasks due in the window and tasks past due.

Return only:
{"status": "ok|not_configured|error",
 "daily": [{"title": "", "due": "", "owner": "", "source": "", "weight": 0}],
 "due_in_window": [{"title": "", "due": "", "owner": ""}],
 "overdue": [{"title": "", "due": "", "owner": ""}],
 "still_relevant": [{"title": "", "last_activity": "", "source": ""}],
 "error": null}
```

`still_relevant` is weekly only.

## Memory and workspace

```text
Use mcp__tars_vault__ tools only; write nothing.
- workspace_map and context_gaps: counts, inbox, recent journal, gaps.
- proposals(action="pending", limit=3): the owner queue's open counts by group
  and its top three items; proposals(action="list", status="tracked").
- sweep_state(action="status"): last sweep, per-source health.
- For each named person or subject in {attendees_and_subjects}:
  context_bundle(query=<name>) for current state, entity_timeline(query=<name>)
  for what changed since {since_date}. At most 5 (daily) or 10 (weekly).
- Weekly: journal records since {last_monday} (search_by_tag tag="tars/journal").

Return only:
{"people": [{"name": "", "summary": "", "open_items": [], "responses_owed": [],
             "changed_since": [], "note": "[[...]] or null"}],
 "proposals": [{"id": "", "kind": "task|discussion", "title": "", "person": "", "status": "open|tracked", "due": ""}],
 "sweep": {"last_run": "", "status": "", "held": []},
 "inbox_count": 0,
 "recent_records": [{"date": "", "title": "", "key_outcomes": []}],
 "counts": {},
 "gaps": []}
```

The calendar result may arrive after the memory brief was sent. Look up any
attendee the memory pass did not cover with `context_bundle` before writing
the people section.
