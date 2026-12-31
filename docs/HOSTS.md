# Host differences

TARS runs in any Claude host that loads plugins (skills, commands, hooks and a
local MCP server). Skills never test which host they are in; they ask for a
capability and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`).
This is the one place host differences are written down. If a skill needs a
host fact, it belongs here, stated by capability.

| Capability | What TARS needs | When the host does not provide it |
|---|---|---|
| Plugin root | `${CLAUDE_PLUGIN_ROOT}` in command wrappers, hook commands and the helper's MCP config | The helper resolves paths from its own file location; commands cannot load their skill card, so natural-language routing is used instead |
| Lifecycle hooks | SessionStart, PreToolUse, PostToolUse, PreCompact, SessionEnd, InstructionsLoaded (`hooks/hooks.json`) | No session digest or markers: extensions are still loaded by the pre-flight in every skill card, and sessions are not digested by the sweep |
| Hook context shown to the agent | SessionStart's `additionalContext` reaching the model | Claude Code (CLI) shows it. Some desktop sessions run the hook without showing its text. The helper covers this: its first successful reply in a session carries `session_digest` (the always-on extension lines), `resolve_extension` returns `always_on` every time, and `/doctor` reports what the hook last emitted so a session can tell whether it saw it |
| Local MCP server | A stdio server running `python3 -m tars_vault` | No workspace writes at all; `/doctor` explains the helper is missing |
| Connector tools | Tools from connected providers, possibly with opaque server prefixes | `refresh_integrations(session_tools=[...])` records what the session can see; capability resolution matches on the tool suffix |
| Private pages | Tools that publish a page only the owner can open, with a small database the page and TARS both read and write | No board. TARS says so once; everything still works by asking |
| A page that may start a run | The page may call the scheduler for the one refresh job, after the owner allowed it | Taps are saved on the page and applied by the next scheduled run, or when the owner says "apply my board taps" |
| `scheduler` | A provider that registers a prompt on a cron schedule (an extension declaring `provides.scheduler`, or a scheduler connector) | `scheduled_jobs` still generates every job's prompt; the owner runs them by hand, and SessionStart says once that nothing is scheduled |
| Subagents | Parallel bounded tasks for research fan-out and meeting sub-steps | Work runs sequentially in the main agent with the same budgets |
| Host memory | A setting that turns off the host's own auto-memory in a folder (`autoMemoryEnabled: false` in the workspace's `.claude/settings.json`) | `memory.host_auto_memory` has no effect; the core skill still routes "remember this" to TARS memory |
| Install pointer | A user-level file (`~/.tars/install.json`) readable by hooks and the helper | Hooks and scheduled runs fall back to `TARS_VAULT_PATH` and the working directory |
| Environment expansion in the MCP config | `${TARS_VAULT_PATH}` expanded before the helper starts | The helper treats the literal text as unset and uses the working directory, then the install pointer; the first call that passes `vault=` records the pointer when none exists |
| Scheduler time zone | Crons evaluated in a known zone | `scheduled_jobs` assumes the computer's zone and converts the owner's crons into it (`scheduler_cron`); pass `scheduler_timezone` when the scheduler uses another |
| Shell access to the plugin folder | A shell that can run `python3 <plugin>/scripts/*.py` | Claude Code (CLI) and interactive local sessions usually can. Scheduled and cloud runs in the desktop host may run in a shell sandbox that cannot read the plugin folder. Lint does not depend on it: `lint_scan` runs the scanners inside the helper, and `scan_secrets(path=".")` scans the workspace. Nor do the telemetry rollup (`telemetry_rollup`) or saved oversized results (`extract_text`). `/doctor`'s script still needs the shell |
| SessionEnd hook | SessionEnd firing when a session closes | Session markers stay open and `last_session_at` is not stamped, so the welcome-back notice may fire after a gap that was not one |

## Model choice

Skills describe the need, never a model name: setup and normal workflows need a
model that follows multi-step tool protocols reliably; bounded subagent reads
and single-turn extraction passes are fine on a fast model.

## Installing

Marketplace installation, local `--plugin-dir` loading and packaging are in
[BUILD.md](BUILD.md) and [GETTING-STARTED.md](GETTING-STARTED.md).
