# Context loading and brief construction

Goal: populate most of the brief from workspace context so the user confirms
and tweaks a draft rather than writing one. Every technique starts here; the
existing-project lookup, reference texts and domain fields serve collision
only. Review mode skips this file; deepen mode starts from `review.md` →
"Deepen shortcut". Log the confirmed brief as a `direction` entry.

## Existing project

Search `mcp__tars_vault__search_by_tag(tag="tars/ideation-project",
query=<topic keywords>, limit=5)`. If a project at
`contexts/ideation/<slug>/project.md` matches, read it and take its objective,
constraints, forbidden topics, domain families and session count. Ask:
"Found existing ideation project [[<slug>]]. Continue it with a new session,
or start fresh? [Continue / Fresh]". Continuing carries forward domain
families and forbidden topics.

## Discovery escalation

When think discovery passed a brief seed (its four sections), use it as the
brief draft and go straight to confirmation. Then select reference texts:
`semantic_search(query=<subject from the seed>, limit=5)`, read the strongest
results, and keep the 2 most specific and substantive. If nothing relevant
turns up, the seed itself, compressed to about 400 words, is the only
reference text. The seed's unknowns are the initial forbidden topics.

## Context loading

Launch three subagents in one message. Each brief states that the main agent
makes all provider calls (these subagents use only workspace reads) and
includes any loaded extension instructions. Ten note reads in total across
the three.

**A. Initiatives, products and decisions**

```
Find workspace context for the topic "{topic}".
Call mcp__tars_vault__search_by_tag for tag tars/initiative (limit 8),
tars/product (limit 5) and tars/decision (limit 5), each with query "{keywords}".
Read up to 5 of the most relevant results with mcp__tars_vault__read_note.
Do not write anything.

Return only this JSON, no preamble:
{"initiatives": [{"path": "...", "summary": "..."}],
 "products": [{"path": "...", "summary": "..."}],
 "decisions": [{"path": "...", "summary": "...", "date": "YYYY-MM-DD"}]}
```

**B. Competitors and related prose**

```
Find competitor and related context for the topic "{topic}".
Call mcp__tars_vault__search_by_tag(tag="tars/competitor", limit=5) and
mcp__tars_vault__semantic_search(query="{topic}", limit=5).
Read up to 3 of the most relevant results with mcp__tars_vault__read_note.
Do not write anything.

Return only this JSON, no preamble:
{"competitors": [{"path": "...", "summary": "..."}],
 "context_artifacts": [{"path": "...", "summary": "..."}]}
```

**C. Recent meetings**

```
Find recent meeting context for the topic "{topic}".
Call mcp__tars_vault__search_by_tag(tag="tars/meeting", query="{keywords}", limit=5).
Read the 2 most relevant with mcp__tars_vault__read_note. Do not write anything.

Return only this JSON, no preamble:
{"recent_meetings": [{"path": "...", "date": "YYYY-MM-DD", "summary": "..."}]}
```

## Brief draft

```json
{
  "slug": "<kebab-case from topic>",
  "objective": "<one sentence: what we are ideating about, toward what end>",
  "context": "<2-3 sentences of background, citing workspace sources>",
  "user_domain": "<the user's field, from user.role and the user model>",
  "constraints": "<regulatory, brand, capacity, timeline>",
  "what_makes_good_ideas": "<structural quality criteria, not topics>",
  "forbidden_topics": ["<angles already explored in recent decisions or meetings>"],
  "reference_sources": ["<note paths, ranked by relevance>"]
}
```

`what_makes_good_ideas` names structural qualities ("ideas that reframe the
mechanism of value delivery"), never topics; topics narrow the search space
the collisions are meant to widen.

## Reference texts

Select from `reference_sources`: 2 in quick mode, 3 in deep mode. Rank by
specificity to the objective, then recency, then substance. Never pick two
notes about the same meeting or topic. Read each in full.

## Confirmation

Present a draft for rapid confirmation, not a form:

```
**Ideation brief: confirm before I begin**

Objective: [one sentence]

Context I'm working from:
[2-3 sentences, "(source: [[Note]])" inline for key facts]

Constraints I'll respect:
- [constraint, source]

Already explored (off-limits):
- [forbidden topic, source]

Reference material: [selected note names]
Mode: [quick / deep]

Confirm? [Yes / Edit objective / Change mode / Add constraints]
```

Apply edits, then move to domain generation. Ask at most one clarifying
question, and only if the answer would materially change the generation
space.
