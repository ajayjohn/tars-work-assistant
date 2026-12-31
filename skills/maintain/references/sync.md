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

**Calendar gaps** (`calendar`). Start no earlier than `capture_start` from
`context_gaps` (the `capture.start_date` setting, else the install date): a
meeting before TARS was installed is not a gap. When meeting recording is
unavailable (no `meetings` provider resolves), do not list each meeting:
report one line, "Calendar gaps: N meetings since DATE have no record;
meeting recording is not connected", as a `[waiting]` item. Otherwise list
events for the past seven days (from `capture_start` if later) and look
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
the workflow that closes it. Its `typed_gaps` are things TARS cannot see: pass
what this run already listed in `seen`, and ask only those with `may_ask: true`,
as `skills/core/references/context.md` describes.

"Run maintenance" runs calendar gaps and task drift only.

## Variants

Attended: one numbered list of drift and gaps, each with the proposed action;
apply nothing until the owner picks. Unattended (core → "Unattended runs"):
stage each entry as a queue question, with the proposed action as
`recommended`, and stop. Report gaps even when no
action is taken.
