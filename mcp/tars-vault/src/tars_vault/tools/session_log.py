"""session_log — Append-only log of a thinking session (ideas, decisions, cracks...).

Arguments:
  vault:   required.
  action:  ``start`` | ``append`` | ``read`` | ``list`` | ``close``.
  topic:   ``start``: what the session is about (one line).
  skill:   ``start``: the skill running it (think, ideate, create, initiative...).
  kind:    ``start``: optional (refine, room, forge, review, ideation,
           requirements, options, correct-course, retrospective, analysis).
  log:     ``append``/``read``/``close``: the path ``start`` returned.
  entries: ``append``: [{type, text}]; ``type`` one of TYPES. ``type`` and
           ``text`` may also be passed directly for a single entry.
  status:  ``list``: ``open`` (default), ``closed`` or ``all``.
  query:   ``list``: optional text matched against the topic.
  skill:   ``list``: optional skill filter.
  limit:   ``list``: default 10.
  outcome: ``close``: one of OUTCOMES.
  summary: ``close``: optional one line.

The log is a record (``journal/YYYY-MM/YYYY-MM-DD-<slug>-log.md``). Entries are
one line each and only ever appended; every write replaces the file atomically,
so an interrupted session leaves a whole log that can be resumed. Whatever is
not in the log is lost at context compaction. Entries that match a guardrail
``block`` pattern are refused.
"""
from __future__ import annotations

import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .. import _common, knowledge
from ..telemetry import append_event
from . import extension_common as ext

TYPES = ("idea", "decision", "assumption", "crack", "direction", "technique", "question", "finding", "note")
OUTCOMES = ("hardened", "killed", "clearer", "complete", "abandoned")
ENTRY_RE = re.compile(r"^- (\S+) \[([a-z]+)\] (.*)$")
LOG_HEADING = "## Log"


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:48].rstrip("-") or "session"


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _blocked(vault: Path, text: str) -> bool:
    from .scan_secrets import scan_secrets

    result = scan_secrets(vault=str(vault), content=text)
    return result.get("classification") == "block"


def _load(vault: Path, log: Any) -> tuple[Path, dict[str, Any], str]:
    if not log:
        raise ValueError("missing 'log'")
    path = _common.resolve_note_path(vault, str(log))
    rel = path.relative_to(vault).as_posix()
    if not path.is_file():
        raise ValueError(f"log not found: {rel}")
    fm, body = knowledge.read_fm(path)
    if "tars/session-log" not in (fm.get("tags") or []):
        raise ValueError(f"{rel} is not a session log")
    return path, fm, body


def _entries(body: str) -> list[dict[str, str]]:
    out = []
    for line in body.splitlines():
        m = ENTRY_RE.match(line)
        if m:
            out.append({"at": m.group(1), "type": m.group(2), "text": m.group(3)})
    return out


def _owner_check(vault: Path, rel: str, operation: str) -> str | None:
    owner = ext.blocking_workspace_owner(vault, path=rel, tags=["tars/journal", "tars/session-log"], operation=operation)
    return ext.owned_write_error(owner).get("reason", "owned by an extension") if owner else None


def _start(vault: Path, kwargs: dict[str, Any]) -> dict:
    topic = " ".join(str(kwargs.get("topic") or "").split())
    skill = str(kwargs.get("skill") or "").strip()
    if not topic or not skill:
        return _common.error("start needs 'topic' and 'skill'")
    day = knowledge.today()
    rel = f"journal/{day[:7]}/{day}-{_slug(topic)}-log.md"
    path = vault / rel
    n = 2
    while path.exists():
        rel = f"journal/{day[:7]}/{day}-{_slug(topic)}-{n}-log.md"
        path = vault / rel
        n += 1
    problem = _owner_check(vault, rel, "session_log")
    if problem:
        return _common.error(problem)
    if _blocked(vault, topic):
        return _common.error("the topic matches a guardrail block pattern; restate it without the sensitive value")
    fm = {
        "tags": ["tars/journal", "tars/session-log"],
        "tars-date": day,
        "tars-created": day,
        "tars-skill": skill,
        "tars-kind": str(kwargs.get("kind") or "").strip() or "analysis",
        "tars-status": "open",
        "tars-topic": topic,
    }
    _atomic_write(path, _common.build_note_text(fm, f"# {topic}\n\n{LOG_HEADING}\n"))
    append_event(vault, {"event": "vault_write", "tool": "session_log", "file": rel})
    return _common.ok(action="start", log=rel)


def _append(vault: Path, kwargs: dict[str, Any]) -> dict:
    path, fm, body = _load(vault, kwargs.get("log"))
    rel = path.relative_to(vault).as_posix()
    if fm.get("tars-status") != "open":
        return _common.error(f"{rel} is closed; start a new log to continue")
    raw = kwargs.get("entries")
    if raw is None and kwargs.get("text"):
        raw = [{"type": kwargs.get("type") or "note", "text": kwargs.get("text")}]
    if not isinstance(raw, list) or not raw:
        return _common.error("append needs 'entries' (a list of {type, text})")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    lines = []
    for item in raw:
        if not isinstance(item, dict):
            return _common.error("each entry must be {type, text}")
        kind = str(item.get("type") or "").strip().lower()
        text = " ".join(str(item.get("text") or "").split())
        if kind not in TYPES:
            return _common.error(f"entry type must be one of {', '.join(TYPES)}")
        if not text:
            return _common.error("entry text is empty")
        lines.append(f"- {stamp} [{kind}] {text}")
    if _blocked(vault, "\n".join(lines)):
        return _common.error("an entry matches a guardrail block pattern; nothing was written")
    problem = _owner_check(vault, rel, "session_log")
    if problem:
        return _common.error(problem)
    text = path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    _atomic_write(path, text + "\n".join(lines) + "\n")
    return _common.ok(action="append", log=rel, appended=len(lines), total=len(_entries(body)) + len(lines))


def _read(vault: Path, kwargs: dict[str, Any]) -> dict:
    path, fm, body = _load(vault, kwargs.get("log"))
    return _common.ok(action="read", log=path.relative_to(vault).as_posix(), frontmatter=fm, entries=_entries(body))


def _list(vault: Path, kwargs: dict[str, Any]) -> dict:
    status = str(kwargs.get("status") or "open")
    limit = int(kwargs.get("limit") or 10)
    query = " ".join(str(kwargs.get("query") or "").lower().split())
    skill = str(kwargs.get("skill") or "").strip().lower()
    rows = []
    root = vault / "journal"
    for path in sorted(root.rglob("*-log.md"), reverse=True) if root.is_dir() else []:
        fm, body = knowledge.read_fm(path)
        if "tars/session-log" not in (fm.get("tags") or []):
            continue
        if status != "all" and fm.get("tars-status") != status:
            continue
        if query and query not in str(fm.get("tars-topic") or "").lower():
            continue
        if skill and skill != str(fm.get("tars-skill") or "").lower():
            continue
        entries = _entries(body)
        rows.append({
            "log": path.relative_to(vault).as_posix(), "topic": fm.get("tars-topic"),
            "skill": fm.get("tars-skill"), "kind": fm.get("tars-kind"), "status": fm.get("tars-status"),
            "outcome": fm.get("tars-outcome"), "entries": len(entries),
            "last_entry": entries[-1]["at"] if entries else fm.get("tars-created"),
        })
    rows.sort(key=lambda r: str(r["last_entry"]), reverse=True)
    return _common.ok(action="list", status=status, logs=rows[:limit])


def _close(vault: Path, kwargs: dict[str, Any]) -> dict:
    path, fm, body = _load(vault, kwargs.get("log"))
    rel = path.relative_to(vault).as_posix()
    outcome = str(kwargs.get("outcome") or "").strip().lower()
    if outcome not in OUTCOMES:
        return _common.error(f"outcome must be one of {', '.join(OUTCOMES)}")
    fm = dict(fm)
    fm["tars-status"] = "closed"
    fm["tars-outcome"] = outcome
    fm["tars-closed"] = knowledge.today()
    summary = " ".join(str(kwargs.get("summary") or "").split())
    if summary:
        fm["tars-summary"] = summary
    _atomic_write(path, _common.build_note_text(fm, body))
    append_event(vault, {"event": "vault_write", "tool": "session_log", "file": rel})
    return _common.ok(action="close", log=rel, outcome=outcome)


def session_log(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    handlers = {"start": _start, "append": _append, "read": _read, "list": _list, "close": _close}
    handler = handlers.get(str(kwargs.get("action") or ""))
    if handler is None:
        return _common.error("action must be start, append, read, list or close")
    try:
        return handler(vault_p, kwargs)
    except ValueError as exc:
        return _common.error(str(exc))
