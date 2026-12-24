# Review Gates Reference

## Classifications

| Classification | Meaning | Action |
|---|---|---|
| NEW | Not represented in workspace | Propose for review |
| UPDATE | Changes existing knowledge | Show current vs proposed |
| REDUNDANT | Already represented | Skip, mention briefly |
| CONTRADICTS | Conflicts with existing knowledge | Ask which version is current |

Check what the workspace already knows before classifying. Process a batch
oldest first, so later inputs supersede earlier ones.

## Memory durability

Persist only when all four are true; when in doubt, it fails:

- Useful for lookup next week or next month
- High-signal, not narrow event log
- Durable, not tactical or transient
- Changes future interaction, decisions, routing, or recall

Passes: "Alex prefers data in tables, not paragraphs"; "the vendor contract
renews 2027-06-30"; "we delayed phase 2 for the migration". Fails: "meeting
with Sam tomorrow" (schedule item), "we discussed the timeline" (no insight),
"emailed Alex the update" (event log).

## Task accountability

Persist only when all three are true:

- Concrete deliverable or action (not "think about", "consider", "monitor")
- Single owner
- Verifiable completion state

## Sensitive content

Run `scan_secrets` on content before writing it. A `block` match is never
persisted: redact it and tell the user. A `warn` match (compensation, health,
performance, legal) is confirm-tier. Negative judgments about a person
("slow", "unreliable", "political") are evaluative, so confirm-tier too; when
saved, set `tars-has-flagged-content: true` on the person's note so periodic
review can find them.

## Review syntax

Use numbered choices:

```text
Proposed memory updates:
1. Jane Smith: now owns onboarding [UPDATE]
2. New decision: REST over GraphQL for public API [NEW]

Save? all / 1 / all except 2 / none / edit 1
```

Apply the autonomy tiers in `knowledge-model.md` ("Write tiers"): silent-tier
facts are written and logged, everything else waits for this gate. Tasks are
staged with `proposals`: clear own ones are tracked at once, the rest wait for
a yes, and none reaches a tasks provider before one (`pending.md`).
Harness changes are always proposals.

