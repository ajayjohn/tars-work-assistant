#!/usr/bin/env python3
"""SessionEnd hook.

Closes this session's marker in ``inbox/sessions/`` (ended time, transcript
pointer) so the sweep's ``sessions`` source can digest it once, and records a
``session_end`` telemetry event. The workspace is resolved through the install
pointer, so sessions started outside the workspace are marked too.

Recursion-guarded. Never fails the session.
"""
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from _common import append_telemetry, in_recursion, read_event, record_hook_error, session_marker, vault_path, write_output


def main() -> int:
    event = read_event()
    if in_recursion():
        write_output({})
        return 0
    vault = vault_path()
    if not vault:
        write_output({})
        return 0
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    session_marker(vault, event, ended_at=now, end_reason=str(event.get("reason") or ""))
    append_telemetry(vault, {"event": "session_end", "session_id": event.get("session_id", ""),
                             "reason": event.get("reason", "")})
    write_output({})
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    except Exception as exc:  # pragma: no cover
        sys.stderr.write(f"session-end hook error: {exc}\n")
        record_hook_error("session-end", exc)
        rc = 0
    sys.exit(rc)
