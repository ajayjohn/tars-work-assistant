"""append_note — Append content to an existing note, chunked at 40KB boundaries.

Records only: living notes (memory/**, except decisions) are refused; use
update_section there. Resolves issue-obsidian-append-large-content by writing in 40_000-byte chunks
directly (no obsidian-cli dependency).

Arguments:
  vault:   required.
  file:    required. Vault-relative path.
  content: required. String to append.
  chunk_size: optional (default 40_000 bytes).

Returns:
  {status: ok, path, bytes_appended, chunks}
  {status: error, reason}
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import _common, knowledge, search_index
from ..telemetry import append_event
from ..validators import validate_no_bad_wikilinks
from . import extension_common as ext


DEFAULT_CHUNK = 40_000


def append_note(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    file_ = kwargs.get("file")
    content = kwargs.get("content")
    chunk_size = int(kwargs.get("chunk_size", DEFAULT_CHUNK))
    if chunk_size <= 0:
        return _common.error("chunk_size must be > 0")
    if not vault:
        return _common.error("missing 'vault'")
    if not file_:
        return _common.error("missing 'file'")
    if not isinstance(content, str):
        return _common.error("'content' must be a string")

    link_errors = validate_no_bad_wikilinks(content)
    if link_errors:
        return _common.error(
            "wikilink validation failed: " + "; ".join(link_errors)
        )

    try:
        vault_p = _common.resolve_vault_path(vault)
        note_p = _common.resolve_note_path(vault_p, file_)
    except ValueError as exc:
        return _common.error(str(exc))

    if not note_p.is_file():
        return _common.error(f"note not found: {note_p.relative_to(vault_p)}")

    try:
        fm, _body = _common.split_frontmatter(_common.read_note_text(note_p))
    except OSError as exc:
        return _common.error(f"read failed: {exc}")
    tags = (fm or {}).get("tags") or []
    if isinstance(tags, str):
        tags = [tags]
    if not isinstance(tags, list):
        tags = []
    rel_path = str(note_p.relative_to(vault_p)).replace("\\", "/")
    if knowledge.nature(rel_path, fm or {}) == knowledge.LIVING:
        return _common.error(
            f"{rel_path} is a living note: append_note is for records only. Use "
            "update_section (or replace_text) to rewrite the affected section so it states "
            "the current truth, and pass the source."
        )
    owner = ext.blocking_workspace_owner(
        vault_p,
        path=str(note_p.relative_to(vault_p)),
        tags=[str(tag) for tag in tags],
        operation="append_note",
    )
    if owner:
        return ext.owned_write_error(owner)

    payload = content.encode("utf-8")
    chunks = 0
    with note_p.open("a", encoding="utf-8") as handle:
        for start in range(0, len(payload), chunk_size):
            end = min(start + chunk_size, len(payload))
            slice_str = payload[start:end].decode("utf-8", errors="replace")
            handle.write(slice_str)
            handle.flush()
            chunks += 1

    rel = str(note_p.relative_to(vault_p))
    search_index.refresh_note(vault_p, note_p)
    append_event(
        Path(vault_p),
        {
            "event": "vault_write",
            "tool": "append_note",
            "file": rel,
            "bytes": len(payload),
            "chunks": chunks,
        },
    )
    return _common.ok(path=rel, bytes_appended=len(payload), chunks=chunks)
