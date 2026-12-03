#!/usr/bin/env python3
"""PreCompact hook.

Makes sure this session has a marker in ``inbox/sessions/`` before context is
compacted (the transcript stays on disk; the sweep digests it once the session
ends) and records a ``session_compact`` telemetry event. Cheap and synchronous.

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
    session_marker(vault, event, compacted_at=now)
    append_telemetry(vault, {"event": "session_compact", "session_id": event.get("session_id", ""),
                             "trigger": event.get("trigger", "")})
    write_output({})
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    except Exception as exc:  # pragma: no cover
        sys.stderr.write(f"pre-compact hook error: {exc}\n")
        record_hook_error("pre-compact", exc)
        rc = 0
    sys.exit(rc)
