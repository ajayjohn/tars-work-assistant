"""read_extension — Read an approved file from a registered workspace extension.

Supports paging with ``offset`` and ``max_chars``. ``complete`` is true when this
read reaches the end of the file. The hooks treat an extension as loaded only
when its instructions entrypoint has been read from offset 0 to the end in the
current session (contiguous pages count).
"""
from __future__ import annotations

from typing import Any

from .. import _common
from . import extension_common as ext


def read_extension(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    extension_id = kwargs.get("extension_id") or kwargs.get("id")
    file = kwargs.get("file")
    try:
        max_chars = int(kwargs.get("max_chars") or 100000)
        offset = int(kwargs.get("offset") or 0)
    except (TypeError, ValueError):
        return _common.error("offset and max_chars must be integers")
    if offset < 0 or max_chars <= 0:
        return _common.error("offset must be >= 0 and max_chars > 0")
    if not vault:
        return _common.error("missing 'vault'")
    if not extension_id:
        return _common.error("missing 'extension_id'")
    vault_p = _common.resolve_vault_path(vault)
    manifest, target, error = ext.read_entrypoint(vault_p, str(extension_id), str(file) if file else None)
    if error or target is None:
        return _common.error(error or "extension file unavailable")
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return _common.error(f"could not read extension file: {exc}")
    total = len(text)
    end = min(total, offset + max_chars)
    chunk = text[offset:end]
    entrypoints = manifest.get("entrypoints") if isinstance(manifest.get("entrypoints"), dict) else {}
    rel = target.relative_to(vault_p).as_posix()
    instructions = str(entrypoints.get("instructions") or "")
    is_instructions = (not file) or str(file).lstrip("./") == instructions.lstrip("./")
    complete = end >= total
    return _common.ok(
        id=manifest.get("id"),
        path=rel,
        entrypoint="instructions" if is_instructions else "other",
        content=chunk,
        offset=offset,
        end=end,
        total_chars=total,
        complete=complete,
        truncated=not complete,
        next_offset=None if complete else end,
    )
