#!/usr/bin/env python3
"""SessionEnd hook.

Closes this session's marker in ``inbox/sessions/`` (ended time, transcript
pointer) so the sweep's ``sessions`` source can digest it once, records a
``session_end`` telemetry event, and stamps ``last_session_at`` (date only) in
``_system/install.yaml``. Scheduled, unattended runs do not count as sessions,
so they leave ``last_session_at`` alone and welcome-back still works. The workspace is resolved through the install
pointer, so sessions started outside the workspace are marked too.

Recursion-guarded. Never fails the session.
"""
import json
import re
import sys
from datetime import date, datetime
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
    try:
        if not _scheduled_run(event.get("transcript_path")):
            _stamp_last_session(vault)
    except Exception as exc:
        record_hook_error("session-end", exc, vault)
    append_telemetry(vault, {"event": "session_end", "session_id": event.get("session_id", ""),
                             "reason": event.get("reason", "")})
    write_output({})
    return 0


SCHEDULED_MARKERS = ("# scheduled run:", "this is an unattended tars run")


def _scheduled_run(transcript_path: object) -> bool:
    """True when the session's first user prompt is a scheduled-run prompt."""
    if not transcript_path:
        return False
    try:
        with open(str(transcript_path), encoding="utf-8") as handle:
            for n, line in enumerate(handle):
                if n > 200:
                    break
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict) or entry.get("type") != "user":
                    continue
                content = (entry.get("message") or {}).get("content")
                if isinstance(content, list):
                    content = " ".join(str(c.get("text") or "") for c in content if isinstance(c, dict))
                text = str(content or "").strip().lower()
                if not text:
                    continue
                return any(marker in text for marker in SCHEDULED_MARKERS)
    except OSError:
        return False
    return False


def _stamp_last_session(vault: Path) -> None:
    target = Path(vault) / "_system" / "install.yaml"
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return
    today = date.today().isoformat()
    line = f'last_session_at: "{today}"'
    match = re.search(r"^last_session_at:.*$", text, re.M)
    if match:
        if today in match.group(0):
            return
        new_text = text[:match.start()] + line + text[match.end():]
    else:
        new_text = text.rstrip("\n") + "\n" + line + "\n"
    target.write_text(new_text, encoding="utf-8")


if __name__ == "__main__":
    try:
        rc = main()
    except Exception as exc:  # pragma: no cover
        sys.stderr.write(f"session-end hook error: {exc}\n")
        record_hook_error("session-end", exc)
        rc = 0
    sys.exit(rc)
