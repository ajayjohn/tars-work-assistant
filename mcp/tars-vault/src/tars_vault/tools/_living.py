"""Shared load/save for knowledge-model tools (not an MCP tool itself)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import _common, knowledge
from ..telemetry import append_event
from ..validators import _infer_schema, load_schemas
from . import extension_common as ext


class NoteError(Exception):
    pass


def load(vault: Any, file_: Any, operation: str, *, allow_protected: bool = False) -> dict[str, Any]:
    if not vault:
        raise NoteError("missing 'vault'")
    if not file_:
        raise NoteError("missing 'file'")
    try:
        vault_p = _common.resolve_vault_path(vault)
        note_p = _common.resolve_note_path(vault_p, str(file_))
    except ValueError as exc:
        raise NoteError(str(exc)) from exc
    if not note_p.is_file():
        raise NoteError(f"note not found: {note_p.relative_to(vault_p)}")
    if _common.is_protected_path(vault_p, note_p) and not allow_protected:
        raise NoteError(_common.protected_path_reason(vault_p, note_p))
    fm, body = knowledge.read_fm(note_p)
    rel = note_p.relative_to(vault_p).as_posix()
    tags = fm.get("tags") or []
    tags = [tags] if isinstance(tags, str) else [str(t) for t in tags] if isinstance(tags, list) else []
    owner = ext.blocking_workspace_owner(vault_p, path=rel, tags=tags, operation=operation)
    if owner:
        raise NoteError(ext.owned_write_error(owner).get("reason", "owned by an extension"))
    return {
        "vault": vault_p, "path": note_p, "rel": rel, "fm": fm, "body": body,
        "nature": knowledge.nature(rel, fm), "tags": tags,
    }


def schema_for(vault: Path, tags: list[str]) -> tuple[str | None, dict[str, Any]]:
    schemas = load_schemas(vault)
    name, schema = _infer_schema(list(tags), schemas)
    if schema:
        return name, schema
    for tag in tags:
        if tag.startswith("tars/"):
            alt = tag.split("/", 1)[1].replace("-", "_")
            if isinstance(schemas.get(alt), dict):
                return alt, schemas[alt]
    return None, {}


def section_order(vault: Path, tags: list[str]) -> list[str]:
    _name, schema = schema_for(vault, tags)
    order = schema.get("sections") or []
    return [str(s) for s in order] if isinstance(order, list) else []


def save(note: dict[str, Any], fm: dict[str, Any], body: str, *, tool: str, summary: str,
         confirm: bool = True, tier: str = "silent") -> dict[str, Any]:
    """Write with backup; stamp living notes; log to the changelog and telemetry."""
    fm = dict(fm)
    if note["nature"] == knowledge.LIVING and confirm:
        fm["tars-last-confirmed"] = knowledge.today()
    if "tars-modified" in fm or note["nature"] == knowledge.LIVING:
        fm["tars-modified"] = knowledge.today()
    text = _common.build_note_text(fm, body)
    _common.write_note_text(note["path"], text, backup=True)
    knowledge.log_change(note["vault"], note["rel"], tool, summary, tier=tier)
    append_event(note["vault"], {"event": "vault_write", "tool": tool, "file": note["rel"]})
    return fm
