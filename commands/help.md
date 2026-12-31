---
description: Show available TARS commands grouped by what you want to do
argument-hint: "[topic, optional]"
---

# /help

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

## Protocol
Read `${CLAUDE_PLUGIN_ROOT}/skills/core/SKILL.md` with the Read tool and follow its "Help routing" section.

If an argument is supplied, scope the response to commands relevant to that topic.
Otherwise, list workflows first, not commands: open my board, prepare my day, catch me up,
process a meeting, remember this, draft a message, create an artifact, and
clean up my workspace. Include one "Recommended next step": call `mcp__tars_vault__setup_status`, and when
it returns a `next`, recommend that step with its exact phrase (`say`) and what it
gives. When setup is finished, recommend one workflow from what the workspace
already holds. When a board is connected, say that it
also takes questions, corrections and notes from calls ("open my board"). For "connect", "setup" or "what can TARS see", show each connection
as Working, Needs you or Not used.

End with: "Tip: slash commands are shortcuts. You can also type natural-language requests like 'process everything in my inbox' or 'what should I focus on today.'"
