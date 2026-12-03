# TARS v3.2 hooks

Claude Code lifecycle hooks. Wired in via `.claude/settings.json` (plugin-level)
and enforced by the Claude Code harness at the correct lifecycle events.

Status: active. Hooks read stdin events, enforce workspace-write guardrails,
emit telemetry where appropriate, route session transcripts into the inbox, and
exit 0 for observability-only lifecycle events.

| Hook | Lifecycle | Purpose |
|------|-----------|---------|
| `session-start.py` | SessionStart | session digest, safe auto-repair, unregistered schedules; writes this session's marker in `inbox/sessions/` and a `session_start` event |
| `pre-tool-use.py` | PreToolUse | block unsafe helper writes; enforce payload, wikilink, prefix, workspace-path, and extension provider-bypass guards |
| `post-tool-use.py` | PostToolUse | `vault_write` telemetry and the session's captured-live flag on successful helper writes; `skill_invoked` for TARS skills; `read_extension` acknowledgements |
| `pre-compact.py` | PreCompact | make sure the session marker exists before compaction; `session_compact` event |
| `session-end.py` | SessionEnd | close the session marker (ended time) for the sweep's `sessions` source; `session_end` event |
| `instructions-loaded.py` | InstructionsLoaded | append `skill_loaded` to telemetry jsonl and record active skill for extension enforcement |

All hooks follow one template. SessionStart and InstructionsLoaded
must never exit non-zero. PreToolUse may deny unsafe tool calls with a structured
permission decision.

Session markers are found through the install pointer, so a session started in
any folder on this machine is marked in the workspace unless its folder is listed
in `sessions.excluded_projects`. The sweep reads each unread session once.
