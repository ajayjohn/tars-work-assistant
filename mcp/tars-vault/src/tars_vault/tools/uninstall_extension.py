"""uninstall_extension — Remove a workspace extension, keeping its files.

Removes the extension's entry from ``_system/extensions.yaml``, moves its folder
to ``archive/extensions/<id>-<YYYY-MM-DD>/`` (nothing is deleted), removes
directories under ``extensions/`` that the move left empty, and drops the
extension's fail-closed tool patterns from the install pointer so its guard
stops applying at once. Uninstalling changes what TARS does: pass
``approved=true`` after the owner agreed.

Arguments: vault, id (required), approved (required true).
Returns {status: ok, id, archived_to, removed_dirs, guard_patterns_removed}.
"""
from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

from .. import _common, knowledge
from ..telemetry import append_event
from . import extension_common as ext


def uninstall_extension(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    extension_id = str(kwargs.get("id") or "").strip()
    if not vault:
        return _common.error("missing 'vault'")
    if not extension_id:
        return _common.error("missing 'id'")
    if kwargs.get("approved") is not True:
        return _common.error("uninstalling an extension changes what TARS does: pass approved=true after the owner agreed")
    vault_p = _common.resolve_vault_path(vault)
    registry = ext.load_registry(vault_p)
    entries = registry.get("extensions") or {}
    entry = entries.get(extension_id)
    if not isinstance(entry, dict):
        return _common.error(f"{extension_id} is not in _system/extensions.yaml",
                             installed=sorted(str(k) for k in entries))
    source = None
    rel = str(entry.get("path") or f"{ext.EXTENSION_ROOT}/{extension_id}")
    target, path_error = ext.safe_workspace_relative_path(vault_p, rel)
    if path_error:
        return _common.error(f"registry path for {extension_id} is unsafe: {path_error}")
    guard_patterns: list[str] = []
    if target is not None and target.is_dir():
        manifest = ext.load_yaml_file(target / "extension.yaml") if (target / "extension.yaml").is_file() else {}
        owns = manifest.get("owns") if isinstance(manifest.get("owns"), dict) else {}
        guard_patterns = [str(p) for p in owns.get("provider_tools") or []] if isinstance(owns.get("provider_tools"), list) else []
        source = target

    archived_to = None
    if source is not None:
        dest_root = vault_p / "archive" / "extensions"
        dest = dest_root / f"{extension_id}-{date.today().isoformat()}"
        n = 2
        while dest.exists():
            dest = dest_root / f"{extension_id}-{date.today().isoformat()}-{n}"
            n += 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(dest))
        archived_to = dest.relative_to(vault_p).as_posix()

    entries.pop(extension_id, None)
    registry["extensions"] = entries
    ext.write_registry(vault_p, registry)

    removed_dirs: list[str] = []
    root = ext.extension_root(vault_p)
    parent = source.parent if source is not None else None
    while parent is not None and parent != root and root in parent.parents and parent.is_dir():
        if any(parent.iterdir()):
            break
        parent.rmdir()
        removed_dirs.append(parent.relative_to(vault_p).as_posix())
        parent = parent.parent

    removed_guards = _drop_pointer_guards(vault_p, guard_patterns, entries)
    knowledge.log_change(vault_p, ext.REGISTRY_PATH, "uninstall_extension",
                         f"uninstalled {extension_id}" + (f"; files kept in {archived_to}" if archived_to else ""),
                         tier="confirmed")
    append_event(vault_p, {"event": "extension_uninstalled", "id": extension_id})
    return _common.ok(id=extension_id, archived_to=archived_to, removed_dirs=removed_dirs,
                      guard_patterns_removed=removed_guards)


def _drop_pointer_guards(vault: Path, patterns: list[str], remaining: dict[str, Any]) -> list[str]:
    """Remove patterns only this extension owned from the pointer's guard list."""
    if not patterns:
        return []
    pointer = _common.read_install_pointer()
    try:
        names_here = Path(str(pointer.get("workspace_path") or "")).expanduser().resolve() == vault.resolve()
    except (OSError, RuntimeError):
        names_here = False
    guards = pointer.get("fail_closed_tools")
    if not names_here or not isinstance(guards, list):
        return []
    still_owned: set[str] = set()
    for other_id, other in remaining.items():
        if not isinstance(other, dict) or not other.get("enabled", True):
            continue
        target, err = ext.safe_workspace_relative_path(vault, str(other.get("path") or f"{ext.EXTENSION_ROOT}/{other_id}"))
        if err or target is None or not (target / "extension.yaml").is_file():
            continue
        owns = ext.load_yaml_file(target / "extension.yaml").get("owns")
        if isinstance(owns, dict) and isinstance(owns.get("provider_tools"), list):
            still_owned.update(str(p) for p in owns["provider_tools"])
    drop = [p for p in patterns if p in guards and p not in still_owned]
    if not drop:
        return []
    pointer["fail_closed_tools"] = [g for g in guards if g not in drop]
    try:
        _common.install_pointer_path().write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8")
    except OSError:
        return []
    return drop
