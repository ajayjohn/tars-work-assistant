"""snapshot_notes — Copy notes into ``_system/backups/snapshots/<stamp>-<label>/``.

Take one before consolidation or migration. Arguments:
  vault: required.
  paths: optional list of vault-relative files or folders (default ``memory``).
  label: optional short label.
Returns {status: ok, snapshot, files}.
"""
from __future__ import annotations

import re
import shutil
from datetime import datetime, timezone
from typing import Any

from .. import _common


def snapshot_notes(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    vault_p = _common.resolve_vault_path(vault)
    paths = kwargs.get("paths") or ["memory"]
    if not isinstance(paths, list):
        return _common.error("'paths' must be a list")
    label = re.sub(r"[^A-Za-z0-9_-]+", "-", str(kwargs.get("label") or "snapshot")).strip("-")[:40] or "snapshot"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest_root = vault_p / "_system" / "backups" / "snapshots" / f"{stamp}-{label}"
    count = 0
    for raw in paths:
        try:
            src = (vault_p / str(raw)).resolve()
            src.relative_to(vault_p.resolve())
        except ValueError:
            return _common.error(f"path escapes the workspace: {raw}")
        if str(src.relative_to(vault_p.resolve())).startswith("_system"):
            return _common.error("snapshots cover notes, not _system/")
        files = [src] if src.is_file() else [p for p in src.rglob("*.md")] if src.is_dir() else []
        for f in files:
            rel = f.relative_to(vault_p.resolve())
            target = dest_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            count += 1
    return _common.ok(snapshot=dest_root.relative_to(vault_p).as_posix(), files=count)
