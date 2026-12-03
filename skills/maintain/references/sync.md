# Sync and Gaps

Compare the workspace with the systems that hold live truth, and find context
that should exist but does not. The output is a drift and gap list for the
owner; sync never changes external state and never fabricates records.

## Pre-flight

Before checking calendar gaps, task drift, or workspace/external drift, run
the extension pre-flight with `resolve_extension(skill="maintain",
mode="sync")` (or `mode="gaps"`) and follow every loaded extension, under
maintain's review gates. Resolve each source with `resolve_capability`; an
unresolved capability skips its check with one degradation line (core →
"Degradation messaging convention").

## Checks

**Calendar gaps** (`calendar`). List events for the past seven days and look
for a meeting record of each: `search_by_tag(tag="tars/meeting",
frontmatter={"tars-date": "<date>"})`, matched on title or participants. A
meeting without a record is an "unprocessed meeting". If its transcript is in
`inbox/pending/`, propose routing it to the meeting workflow; otherwise list
it. Never write a placeholder record for a meeting nobody captured.

**Task drift** (`tasks`). Compare the provider's open tasks with
`search_by_tag(tag="tars/task", frontmatter={"tars-status": "open"})`:
workspace-only, provider-only, status mismatch, due-date mismatch. Every
mismatch is the owner's decision; the tasks skill applies it.

**People freshness.** People who appear in meeting records from the last 14
days but whose notes have not been touched within `staleness.fresh_days`
(`read_setting`). Propose a learn pass for each; never edit a profile without
showing the change.

**Context gaps** (gaps mode, or `--comprehensive`). `context_gaps` reports
disuse, overdue tasks, sparse transcripts and inbox backlog. Report each with
the workflow that closes it.

"Run maintenance" runs calendar gaps and task drift only.

## Variants

Attended: one numbered list of drift and gaps, each with the proposed action;
apply nothing until the owner picks. Unattended (core → "Unattended runs"):
produce the same list as open questions and stop. Report gaps even when no
action is taken.
