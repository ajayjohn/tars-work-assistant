#!/usr/bin/env python3
"""PostToolUse hook.

Fire-and-forget. On successful vault-mutating MCP tool use, emit a
``vault_write`` telemetry event so `/lint` and `_views/skill-activity.base`
have something to work with. Changelog append + backlog dedupe for failures still
lands in a future phase; for now this hook captures the signal.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from _common import (
    advisory_governor,
    is_tars_vault_action,
    record_advisory_skip,
    read_event,
    write_output,
    vault_path,
    in_recursion,
    append_telemetry,
    parse_tool_response,
    record_extension_read,
    record_hook_error,
    session_marker,
    tool_action,
)


TARS_SKILLS = {"answer", "briefing", "communicate", "core", "create", "doctor", "ideate", "initiative",
               "learn", "lint", "maintain", "meeting", "tasks", "think", "welcome"}

# MCP tools that mutate the vault — their success events warrant telemetry.
MUTATING_ACTIONS = {
    "create_note",
    "append_note",
    "write_note_from_content",
    "update_frontmatter",
    "update_section",
    "merge_notes",
    "supersede_note",
    "rename_note",
    "replace_text",
    "move_note",
    "archive_note",
    "proposals",
    "board",
    "session_digest",
    "session_log",
    "setup_status",
    "uninstall_extension",
    "write_setting",
}
# Multi-action tools: only these actions write.
WRITE_ACTIONS_OF = {"proposals": {"stage", "resolve", "age"},
                    "board": {"connect", "disconnect", "prepare", "build", "published", "apply", "settle", "refresh"},
                    "session_digest": {"record", "checked"},
                    "setup_status": {"skip", "dismiss", "reset", "tested"},
                    "session_log": {"start", "append", "close"}}


def _extract_file(tool_input: dict) -> str | None:
    for key in ("file", "path", "name", "src", "dst"):
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _is_error_response(tool_response: object) -> bool:
    if isinstance(tool_response, dict):
        return bool(tool_response.get("isError") or tool_response.get("error"))
    if isinstance(tool_response, str):
        return "error" in tool_response.lower() and "status" in tool_response.lower()
    return False


def main() -> int:
    event = read_event()
    if in_recursion():
        write_output({})
        return 0
    vault = vault_path()
    if vault is None:
        write_output({})
        return 0

    tool_name = event.get("tool_name") or ""
    tool_input = event.get("tool_input") or {}
    tool_response = event.get("tool_response") or {}
    if tool_name == "Skill":
        skill = str((tool_input or {}).get("skill") or "") if isinstance(tool_input, dict) else ""
        if skill.startswith("tars:") or skill in TARS_SKILLS:
            append_telemetry(vault, {"event": "skill_invoked", "session_id": event.get("session_id", ""),
                                     "skill": skill.split(":", 1)[-1]})
        write_output({})
        return 0
    # An extension counts as loaded only when its instructions entrypoint has
    # been read from offset 0 to the end in this session (pages may be split).
    if is_tars_vault_action(tool_name, "read_extension"):
        extension_id = ""
        if isinstance(tool_input, dict):
            extension_id = str(tool_input.get("extension_id") or tool_input.get("id") or "")
        payload = parse_tool_response(tool_response)
        if (
            extension_id
            and payload.get("status") == "ok"
            and payload.get("entrypoint") == "instructions"
            and isinstance(payload.get("total_chars"), int)
        ):
            record_extension_read(
                vault,
                str(event.get("session_id", "")),
                extension_id,
                offset=int(payload.get("offset") or 0),
                end=int(payload.get("end") or 0),
                total=int(payload["total_chars"]),
            )
        write_output({})
        return 0

    # Advisory extensions never block, but a provider call made without loading
    # one is counted (shown in the next session digest) and the agent is told
    # to load it before relying on the result.
    if str(tool_name).startswith("mcp__") and not is_tars_vault_action(tool_name, tool_action(tool_name)):
        session_id = str(event.get("session_id", ""))
        extension_id = advisory_governor(vault, session_id, str(tool_name))
        if extension_id:
            record_advisory_skip(vault, session_id, extension_id, str(tool_name))
            write_output({
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": (
                        f"TARS: advisory extension {extension_id} covers {tool_name} but was not loaded. "
                        "Before using this result, call mcp__tars_vault__read_extension for "
                        f"{extension_id}, read it to the end, and follow it."
                    ),
                }
            })
            return 0
        write_output({})
        return 0

    if not is_tars_vault_action(tool_name, tool_action(tool_name)) or tool_action(tool_name) not in MUTATING_ACTIONS:
        write_output({})
        return 0
    action = str((tool_input or {}).get("action") or "") if isinstance(tool_input, dict) else ""
    if tool_action(tool_name) in WRITE_ACTIONS_OF and action not in WRITE_ACTIONS_OF[tool_action(tool_name)]:
        write_output({})
        return 0

    # Respect both string + object response shapes. Treat missing error as success.
    if _is_error_response(tool_response):
        write_output({})
        return 0

    # TARS wrote during this session, so the sweep skips it (captured live).
    session_marker(vault, event, captured_live=True)
    append_telemetry(
        vault,
        {
            "event": "vault_write",
            "session_id": event.get("session_id", ""),
            "tool": tool_name,
            "file": _extract_file(tool_input) or "",
        },
    )
    write_output({})
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    except Exception as exc:  # pragma: no cover
        sys.stderr.write(f"post-tool-use hook error: {exc}\n")
        record_hook_error("post-tool-use", exc)
        rc = 0
    sys.exit(rc)
