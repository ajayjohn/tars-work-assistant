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

Scheduled runs (first prompt is a scheduled-run prompt) are the owner-queue
safety net: they usually write through the helper, so they count as captured
live, but ``list`` still returns them, flagged ``scheduled: true`` with
``check: "unstaged"``, their ``final_message``, the ``candidates`` it lists
under an open-questions or held heading, and ``queue_line`` (the "N added to
your queue" line). The sweep stages any candidate not already in the queue
(``proposals`` de-duplicates) and records the session; it does not digest the
whole run again.

  action=unstaged {days?: 30} the backfill: scheduled runs from the last
                 ``days`` (read or not) whose queue has not been checked yet,
                 with ``final_message``, ``candidates`` and ``queue_line``.
                 Sessions that are not scheduled runs are marked checked as
                 they are scanned, so each marker is scanned once.
  action=checked {session_ids} marks those scheduled runs checked after their
                 candidates were staged. ``record`` marks a session checked too.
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
SCHEDULED_MARKERS = ("# scheduled run:", "this is an unattended tars run")
HEADING = re.compile(r"^\s*(?:#{1,6}\s*|\*\*|__)?\s*(?:\d+\.\s*)?([A-Za-z][A-Za-z ,'/()-]{2,60}?)\s*(?:\*\*|__)?\s*:?\s*(?:\*\*)?\s*$")
QUEUE_HEADINGS = re.compile(r"open questions?|questions? for (?:the |you|owner)|held(?: items?| for confirmation)?|"
                            r"needs? (?:your|the owner's) (?:answer|decision|confirmation)|for your confirmation|"
                            r"awaiting (?:your )?(?:answer|confirmation)", re.I)
ITEM = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+(.+\S)\s*$")
QUEUE_LINE = re.compile(r"(?:\b\d+\b|\bno\b|\bnothing\b)[^\n]{0,40}\badded to (?:your|the owner's?) queue", re.I)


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


def _events(transcript: Path):
    try:
        handle = transcript.open(encoding="utf-8", errors="replace")
    except OSError:
        return
    with handle:
        for raw in handle:
            try:
                event = json.loads(raw)
            except ValueError:
                continue
            if isinstance(event, dict):
                yield event


def is_scheduled_run(transcript: Path) -> bool:
    """True when the session's first user prompt is a scheduled-run prompt."""
    for n, event in enumerate(_events(transcript)):
        if n > 200:
            break
        if event.get("type") != "user" or event.get("isMeta"):
            continue
        text = REMINDER.sub("", _text_of((event.get("message") or {}).get("content"))).strip().lower()
        if text:
            return any(marker in text for marker in SCHEDULED_MARKERS)
    return False


def final_message(transcript: Path) -> str:
    last = ""
    for event in _events(transcript):
        if event.get("type") == "assistant" and not event.get("isSidechain"):
            text = _text_of((event.get("message") or {}).get("content")).strip()
            if text:
                last = text
    return last


def unstaged_candidates(text: str) -> list[str]:
    """Items listed under an open-questions or held heading of a run's final message."""
    out, inside = [], False
    for line in text.splitlines():
        if not line.strip():
            continue
        item = ITEM.match(line)
        if item and inside:
            out.append(re.sub(r"\s+", " ", item.group(1)).strip()[:400])
            continue
        heading = HEADING.match(line)
        if heading and not item:
            inside = bool(QUEUE_HEADINGS.search(heading.group(1)))
            continue
        label, _, rest = line.partition(":")
        if not item and QUEUE_HEADINGS.search(label) and len(label) < 60:
            inside = True
            if rest.strip() and rest.strip().lower() not in ("none", "none.", "n/a"):
                out.append(rest.strip()[:400])
            continue
        if not item:
            inside = False
    return out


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
        transcript = Path(str(data.get("transcript_path") or "")).expanduser()
        scheduled = transcript.is_file() and is_scheduled_run(transcript)
        if data.get("captured_live") and not scheduled:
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
        if not transcript.is_file():
            _close(path, data, "missing-transcript")
            skipped["missing-transcript"] += 1
            continue
        entry = {
            "session_id": data["session_id"],
            "cwd": data.get("cwd"),
            "started_at": data.get("started_at"),
            "ended_at": data.get("ended_at"),
            "transcript_bytes": transcript.stat().st_size,
        }
        if scheduled:
            view = _scheduled_view(data, transcript)
            entry.update(scheduled=True, check="unstaged" if data.get("captured_live") else "digest",
                         final_message=view["final_message"], candidates=view["candidates"],
                         queue_line=view["queue_line"])
        ready.append(entry)
    return _common.ok(sessions=ready, skipped=skipped,
                      note=("scheduled runs: stage each candidate not already in the queue with "
                            "proposals(action=stage, kind=question or confirm, run_id=<session_id>), then record"))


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
    data["queue_checked_at"] = state.now_iso()
    _close(path, data, outcome)
    knowledge.log_change(vault, rel, "session_digest", f"session {session_id[:8]}: {outcome}")
    try:
        from .. import search_index
        search_index.refresh_note(vault, note)
    except Exception:
        pass
    return _common.ok(session_id=session_id, record=rel, outcome=outcome)


def _scheduled_view(data: dict[str, Any], transcript: Path) -> dict[str, Any]:
    final = REMINDER.sub("", final_message(transcript)).strip()
    line = QUEUE_LINE.search(final)
    return {"session_id": data["session_id"], "started_at": data.get("started_at"),
            "ended_at": data.get("ended_at"), "final_message": final[-4000:],
            "candidates": unstaged_candidates(final), "queue_line": line.group(0) if line else ""}


def _unstaged(vault: Path, days: int) -> dict[str, Any]:
    cutoff = datetime.now().astimezone() - timedelta(days=days)
    runs, scanned, gone = [], 0, 0
    for path, data in _markers(vault):
        if data.get("queue_checked_at"):
            continue
        started = _parse_time(data.get("started_at"))
        if started is not None and started < cutoff:
            continue
        if not data.get("ended_at") and not data.get("read_at"):
            continue  # still running: the next call sees it
        transcript = Path(str(data.get("transcript_path") or "")).expanduser()
        scanned += 1
        if not transcript.is_file():
            gone += 1
            data["queue_checked_at"] = state.now_iso()
            state.save(path, data)
            continue
        if not is_scheduled_run(transcript):
            data["queue_checked_at"] = state.now_iso()
            state.save(path, data)
            continue
        runs.append(_scheduled_view(data, transcript))
    return _common.ok(runs=runs, scanned=scanned, transcripts_missing=gone, days=days,
                      note=("stage each candidate not already in the queue with proposals(action=stage, "
                            "kind=question or confirm, run_id=<session_id>), then checked(session_ids)"))


def _checked(vault: Path, ids: list[str]) -> dict[str, Any]:
    done = []
    for path, data in _markers(vault):
        if str(data.get("session_id")) in ids:
            data["queue_checked_at"] = state.now_iso()
            state.save(path, data)
            done.append(data["session_id"])
    return _common.ok(checked=done, unknown=[i for i in ids if i not in done])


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
    if action == "unstaged":
        return _unstaged(vault_p, max(1, int(kwargs.get("days") or 30)))
    if action == "checked":
        ids = [str(i) for i in (kwargs.get("session_ids") or []) if str(i).strip()]
        if not ids:
            return _common.error("pass session_ids")
        return _checked(vault_p, ids)
    return _common.error("action must be list, read, record, unstaged or checked")
