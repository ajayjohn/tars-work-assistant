# Harness Reference

TARS treats its AI layer as product code: instructions, skills, hooks, MCP
tools, schemas, telemetry, tests, and packaging.

## Budget rules

- `CLAUDE.md` and `skills/core/SKILL.md` are the always-loaded core.
- User-invocable `SKILL.md` files are router cards.
- Long procedures live in `references/` and load only by workflow mode.
- Subagents may explore but must return bounded JSON or concise summaries;
  every brief ends with "Return only" and a schema.

## Write discipline

- Per-user values are settings: read them with `read_setting`, never assume a
  constant.
- Managed frontmatter uses the `tars-` prefix. Never change a user's own
  properties (no `tars-` prefix; `tags` and `aliases` excepted) without
  permission.
- Never report a note or task as created until the helper call succeeded; read
  it back with `read_note` when the user will act on it.
- After three consecutive helper write errors, stop writing, report what was
  and was not saved, and let the user decide. Repeating a failing call can
  leave half-applied changes.
- A rejected write means the call was wrong (link, key, path or tier): fix the
  call, not the content, and never route around the helper.

## Session self-evaluation

The closing question names what happened in one sentence and asks: "Want me to
log this for a future improvement? [Yes / No / Tell me more]". "Tell me more"
gets one follow-up question, then log or drop. On No, or no answer, drop every
queued signal and do not ask again this session.

On Yes (each call passes `allow_protected_paths=true`, since `_system/` is
otherwise closed to writes):

- Error: `search_by_tag(tag="tars/issue", query=<error stem>)` first. A match
  gets `update_frontmatter` raising `tars-occurrence-count` by one and setting
  `tars-last-seen`; otherwise `create_note(template="backlog-item",
  path="_system/backlog/issues/<slug>.md")` with `tars-backlog-type: issue`,
  `tars-status: open`, `tars-issue-type`, `tars-severity`, and the originating
  skill and error stem in `tars-context`.
- Improvement or dissatisfaction: search `tars/idea` the same way, then
  `create_note(template="backlog-item", path="_system/backlog/ideas/<slug>.md")`
  with `tars-backlog-type: idea` and `tars-status: proposed`.
- Never create two notes for one root cause. Tell the owner where it was
  logged; the folder can be shared with the plugin's maintainers.

Weekly maintenance reads `_system/backlog/issues/` for the harness review.

## Harness review

Weekly maintenance surfaces review-only proposals for:

- repeated skill failures
- routing misses
- stale or unused workflow aliases
- bloated skill cards
- instructions contradicted by implementation
- memories or tasks created but never retrieved
- stale dynamic state capsules

Never auto-edit `CLAUDE.md`, skills, schemas, templates, or command wrappers.
