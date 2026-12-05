"""housekeeping_state — Read and record lint's and maintain's run state.

``_system/housekeeping-state.yaml`` is protected from the generic note tools.
This tool is the one write path into it, and only for the sections the
workflows own; ``plugin_version`` stays with the repair.

Arguments:
  vault:   required.
  action:  ``status`` (default) or ``record``.
  section: for record, one of SECTIONS.
  values:  for record, a mapping of that section's fields. A ``date`` (or
           ``last_*``) field set to "today", or a ``date`` left out, is written
           as today's date. Counts must be whole numbers.

Returns {status: ok, state} for status, {status: ok, section, written} for record.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from .. import _common, settings

REL = "_system/housekeeping-state.yaml"
# section -> {field: type}; type is "date", "int", "str" or "bool". The owning
# workflow is noted for the docs.
SECTIONS: dict[str, dict[str, str]] = {
    "last_health_check": {"date": "date", "schema_errors": "int", "broken_links": "int",  # lint
                          "alias_issues": "int", "stale_content": "int", "plugin_version": "str", "note": "str"},
    "last_maintenance": {"date": "date", "result": "str", "issues_found": "int", "issues_fixed": "int",  # maintain
                         "note": "str"},
    "last_sync": {"date": "date", "calendar_gaps": "int", "task_drift": "int", "memory_stale": "int",  # maintain
                  "calendar_window": "str", "note": "str"},
    "inbox": {"last_processed": "date", "pending_count": "int", "last_items_processed": "int",  # maintain
              "last_batch_id": "str", "note": "str"},
    "archive": {"last_sweep": "date", "items_archived": "int", "note": "str"},  # maintain
    "last_run": {"archive_check": "date", "persona_drift_check": "date", "pattern_scan": "date",  # maintain, learn
                 "weekly_review": "date", "weekly_review_items": "int", "weekly_review_path": "str", "note": "str"},
    "tasknotes_title_backfill_done": {"": "bool"},  # lint, one-time migration gate
}
# Recorded automatically on the section, so later readers can tell which plugin
# version produced the result (a finding from an older version may be stale).
AUTO_VERSION = {"last_health_check"}


def _coerce(kind: str, value: Any) -> tuple[Any, str | None]:
    if kind == "date":
        if value in (None, "", "today"):
            return date.today().isoformat(), None
        text = str(value).strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}([T ][\d:.+\-Z]*)?$", text):
            return None, f"{value!r} is not an ISO date"
        return text, None
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            return None, f"{value!r} is not a whole number"
        return value, None
    if kind == "bool":
        if not isinstance(value, bool):
            return None, f"{value!r} is not true or false"
        return value, None
    return str(value), None


def _record(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    section = str(kwargs.get("section") or "")
    if section not in SECTIONS:
        return _common.error(f"section must be one of: {', '.join(SECTIONS)}")
    fields = SECTIONS[section]
    raw = kwargs.get("values")
    if section == "tasknotes_title_backfill_done":
        value, problem = _coerce("bool", raw)
        if problem:
            return _common.error(problem)
        updates: dict[str, Any] = {section: value}
    else:
        if raw is None:
            raw = {}
        if not isinstance(raw, dict):
            return _common.error("'values' must be a mapping of the section's fields")
        unknown = sorted(k for k in raw if k not in fields)
        if unknown:
            return _common.error(f"unknown field(s) for {section}: {', '.join(unknown)}; allowed: {', '.join(fields)}")
        if "date" in fields and "date" not in raw:
            raw = {**raw, "date": "today"}
        if section in AUTO_VERSION and "plugin_version" not in raw:
            from .scaffold_workspace import _plugin_version

            raw = {**raw, "plugin_version": _plugin_version()}
        updates = {}
        for key, val in raw.items():
            value, problem = _coerce(fields[key], val)
            if problem:
                return _common.error(f"{section}.{key}: {problem}")
            updates[f"{section}.{key}"] = value
    path = vault / REL
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    for key, value in updates.items():
        text = settings.set_in_text(text, key, value)
    if not text.endswith("\n"):
        text += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    _common.write_note_text(path, text, backup=False)
    return _common.ok(section=section, written=updates)


def housekeeping_state(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    action = str(kwargs.get("action") or "status")
    if action == "record":
        return _record(vault_p, kwargs)
    if action != "status":
        return _common.error("action must be status or record")
    path = vault_p / REL
    data = _common.parse_simple_yaml(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return _common.ok(state=data if isinstance(data, dict) else {})
