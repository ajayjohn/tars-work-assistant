"""session_digest — Read Claude sessions once and record what was learned.

Hooks write one marker per session to ``inbox/sessions/<session_id>.json``
(session id, transcript pointer, working directory, whether TARS captured it
live). The sweep's built-in ``sessions`` source uses this tool:

  action=list    unread markers ready to digest. Sessions captured live, sessions
                 in ``sessions.excluded_projects``, sessions still running and
                 sessions whose transcript is gone are marked and skipped.
  action=read    the conversation text of one session (user and assistant text
                 only; tool output and system reminders dropped), paged by
                 ``offset``/``max_chars``.
  action=record  mark one session read and append a section to the day's
                 session-digest record (``journal/YYYY-MM/YYYY-MM-DD-session-digest.md``).

A session is read once: ``record`` sets ``read_at`` and ``list`` never returns
it again.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .. import _common, knowledge, settings, state

MARKER_DIR = "inbox/sessions"
RUNNING_GRACE = timedelta(hours=12)
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
OUTCOMES = {"digested", "nothing-durable", "skipped"}


def _markers(vault: Path) -> list[tuple[Path, dict[str, Any]]]:
    folder = vault / MARKER_DIR
    out = []
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            data = state.load(path)
            if isinstance(data, dict) and data.get("session_id"):
                out.append((path, data))
    return out


def _excluded(cwd: str, excluded: list[str]) -> bool:
    if not cwd:
        return False
    here = Path(cwd).expanduser()
    for item in excluded:
        try:
            base = Path(str(item)).expanduser()
            if here == base or base in here.parents:
                return True
        except (TypeError, ValueError):
            continue
    return False


def _parse_time(value: Any) -> datetime | None:
    try:
        stamp = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return stamp if stamp.tzinfo else stamp.astimezone()


def _close(path: Path, data: dict[str, Any], outcome: str) -> None:
    data["read_at"] = state.now_iso()
    data["outcome"] = outcome
    state.save(path, data)


def _list(vault: Path) -> dict[str, Any]:
    excluded = settings.get(vault, "sessions.excluded_projects").get("value") or []
    now = datetime.now().astimezone()
    ready, skipped = [], {"captured-live": 0, "excluded": 0, "running": 0, "missing-transcript": 0}
    for path, data in _markers(vault):
        if data.get("read_at"):
            continue
        if data.get("captured_live"):
            _close(path, data, "captured-live")
            skipped["captured-live"] += 1
            continue
        if _excluded(str(data.get("cwd") or ""), excluded):
            _close(path, data, "excluded")
            skipped["excluded"] += 1
            continue
        if not data.get("ended_at"):
            started = _parse_time(data.get("started_at"))
            if started is None or now - started < RUNNING_GRACE:
                skipped["running"] += 1
                continue
        transcript = Path(str(data.get("transcript_path") or "")).expanduser()
        if not transcript.is_file():
            _close(path, data, "missing-transcript")
            skipped["missing-transcript"] += 1
            continue
        ready.append({
            "session_id": data["session_id"],
            "cwd": data.get("cwd"),
            "started_at": data.get("started_at"),
            "ended_at": data.get("ended_at"),
            "transcript_bytes": transcript.stat().st_size,
        })
    return _common.ok(sessions=ready, skipped=skipped)


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    parts = []
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text") or ""))
    return "\n".join(parts)


def conversation_text(transcript: Path) -> str:
    lines = []
    try:
        handle = transcript.open(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    with handle:
        for raw in handle:
            try:
                event = json.loads(raw)
            except ValueError:
                continue
            kind = event.get("type")
            if kind not in ("user", "assistant") or event.get("isMeta") or event.get("isSidechain"):
                continue
            message = event.get("message") or {}
            text = REMINDER.sub("", _text_of(message.get("content"))).strip()
            if not text or text.startswith("<command-") or text.startswith("<local-command"):
                continue
            stamp = str(event.get("timestamp") or "")[:16].replace("T", " ")
            lines.append(f"[{stamp}] {kind.upper()}: {text}")
    return "\n\n".join(lines)


def _find(vault: Path, session_id: str) -> tuple[Path, dict[str, Any]] | None:
    for path, data in _markers(vault):
        if str(data.get("session_id")) == session_id:
            return path, data
    return None


def _read(vault: Path, session_id: str, offset: int, max_chars: int) -> dict[str, Any]:
    found = _find(vault, session_id)
    if not found:
        return _common.error(f"no session marker for {session_id}")
    _path, data = found
    transcript = Path(str(data.get("transcript_path") or "")).expanduser()
    if transcript.suffix != ".jsonl" or not transcript.is_file():
        return _common.error("transcript is not available")
    text = conversation_text(transcript)
    chunk = text[offset: offset + max_chars]
    end = offset + len(chunk)
    return _common.ok(session_id=session_id, cwd=data.get("cwd"), text=chunk, offset=offset,
                      next_offset=end if end < len(text) else None, complete=end >= len(text),
                      total_chars=len(text))


def _digest_path(day: str) -> str:
    return f"journal/{day[:7]}/{day}-session-digest.md"


def _record(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    session_id = str(kwargs.get("session_id") or "")
    found = _find(vault, session_id)
    if not found:
        return _common.error(f"no session marker for {session_id}")
    outcome = str(kwargs.get("outcome") or "digested")
    if outcome not in OUTCOMES:
        return _common.error("outcome must be digested, nothing-durable or skipped")
    path, data = found
    day = knowledge.today()
    rel = _digest_path(day)
    note = vault / rel
    summary = str(kwargs.get("summary") or "").strip()
    applied = [str(x) for x in (kwargs.get("applied") or []) if str(x).strip()]
    proposals = [str(x) for x in (kwargs.get("proposals") or []) if str(x).strip()]
    held = [str(x) for x in (kwargs.get("held") or []) if str(x).strip()]
    cwd = str(data.get("cwd") or "")
    lines = [f"## Session {session_id[:8]} ({Path(cwd).name or 'unknown folder'})", ""]
    lines.append(f"- Started: {data.get('started_at') or 'unknown'}")
    if summary:
        lines.append(f"- Summary: {summary}")
    for label, items in (("Applied", applied), ("Proposed", proposals), ("Held for confirmation", held)):
        if items:
            lines.append(f"- {label}:")
            lines.extend(f"  - {item}" for item in items)
    if outcome == "nothing-durable":
        lines.append("- Nothing durable.")
    block = "\n".join(lines) + "\n"
    if note.is_file():
        fm, body = _common.split_frontmatter(_common.read_note_text(note))
        body = body.rstrip() + "\n\n" + block
        _common.write_note_text(note, _common.build_note_text(fm, body), backup=False)
    else:
        fm = {
            "tags": ["tars/journal", "tars/session-digest"],
            "tars-date": day,
            "tars-as-of": day,
            "tars-nature": "record",
            "tars-created": day,
        }
        note.parent.mkdir(parents=True, exist_ok=True)
        _common.write_note_text(note, _common.build_note_text(fm, f"# Session digest {day}\n\n{block}"), backup=False)
    _close(path, data, outcome)
    knowledge.log_change(vault, rel, "session_digest", f"session {session_id[:8]}: {outcome}")
    try:
        from .. import search_index
        search_index.refresh_note(vault, note)
    except Exception:
        pass
    return _common.ok(session_id=session_id, record=rel, outcome=outcome)


def session_digest(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    action = str(kwargs.get("action") or "list")
    if action == "list":
        return _list(vault_p)
    if action == "read":
        session_id = str(kwargs.get("session_id") or "")
        if not session_id:
            return _common.error("missing 'session_id'")
        offset = max(0, int(kwargs.get("offset") or 0))
        max_chars = min(60000, max(2000, int(kwargs.get("max_chars") or 20000)))
        return _read(vault_p, session_id, offset, max_chars)
    if action == "record":
        return _record(vault_p, kwargs)
    return _common.error("action must be list, read or record")
