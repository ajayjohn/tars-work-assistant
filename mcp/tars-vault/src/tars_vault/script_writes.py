"""The helper write path for maintenance scripts (not an MCP tool).

Scripts in ``scripts/`` that repair notes in bulk (wikilink repair, key
prefixes) import this module instead of writing files themselves, so their
writes get the same treatment as every helper write: protected paths and
extension-owned notes are refused, the prior version goes to
``_system/backups/``, the keyword index is refreshed, and the change is logged
in ``_system/changelog/`` and telemetry.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from . import _common, knowledge
from .telemetry import append_event
from .tools import extension_common as ext


def rewrite_note(vault: Path | str, path: Path | str, text: str, *, tool: str, summary: str) -> dict[str, Any]:
    """Replace a note's whole text. Returns {status, path} or {status: error, reason}."""
    try:
        vault_p = _common.resolve_vault_path(vault)
        note_p = _common.resolve_note_path(vault_p, str(path))
    except ValueError as exc:
        return _common.error(str(exc))
    if not note_p.is_file():
        return _common.error(f"note not found: {path}")
    rel = note_p.relative_to(vault_p).as_posix()
    if _common.is_protected_path(vault_p, note_p):
        return _common.error(_common.protected_path_reason(vault_p, note_p))
    for fm in (knowledge.read_fm(note_p)[0], _common.split_frontmatter(text)[0] or {}):
        tags = fm.get("tags") or []
        tags = [tags] if isinstance(tags, str) else [str(t) for t in tags] if isinstance(tags, list) else []
        owner = ext.blocking_workspace_owner(vault_p, path=rel, tags=tags, operation=tool)
        if owner:
            return _common.error(ext.owned_write_error(owner).get("reason", "owned by an extension"))
    if note_p.read_text(encoding="utf-8") == text:
        return _common.ok(path=rel, changed=False)
    _common.write_note_text(note_p, text, backup=True)
    knowledge.log_change(vault_p, rel, tool, summary)
    append_event(vault_p, {"event": "vault_write", "tool": tool, "file": rel})
    return _common.ok(path=rel, changed=True)

