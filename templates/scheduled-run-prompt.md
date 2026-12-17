# Scheduled run: {{job}}

This is an unattended TARS run started by a scheduler. Workspace: resolve it
from `TARS_VAULT_PATH`, the working directory, or the install pointer written by
`/welcome`; stop with status `blocked` if none resolves.

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

Run `{{command}}` in its unattended variant. Do not ask questions.

Owner queue (required): stage every open question and every held item (a fact
that replaces or contradicts a note, a decision, anything that judges a person)
with `proposals(action="stage", items=[{kind: "question" or "confirm", title,
context, source, source_link, on_answer, options, recommended, skill}],
run_id=<this run>)` before you finish. Never leave one only in your reply: the
owner answers the queue with `/pending`, not this session.

End with a status line (complete, partial or blocked) and the assumptions
made. The last line is only "N added to your queue" (N = staged plus repeats),
or "nothing added to your queue".
