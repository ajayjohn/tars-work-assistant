# Extension pre-flight (canonical text)

Every `skills/*/SKILL.md`, every `commands/*.md` and the scheduled-run prompt
template (`templates/scheduled-run-prompt.md`) carry the block below verbatim.
`tests/validate-preflight.py` fails the build when a copy is missing or differs.
Edit it here, then run `python3 tests/validate-preflight.py --sync`.

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->
