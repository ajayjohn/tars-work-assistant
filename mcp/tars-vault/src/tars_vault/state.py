"""Small JSON state files under ``_system/`` with atomic writes.

Used by the sweep (watermarks, read budget, health), the proposal queue and
session markers. State is plumbing: deterministic, owner-local, never indexed.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # not available on Windows: saves stay atomic, runs are not serialised
    fcntl = None  # type: ignore[assignment]


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {} if default is None else default


def save(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


# --- guarded state ---------------------------------------------------------------
# ``load`` reads a damaged file as empty, which is fine for state TARS can work out
# again. The owner's queue cannot be: reading it as empty and saving would lose it.
# The guarded pair keeps copies, restores the newest good one, and never discards
# a file it could not read.

BACKUP_DIR = "_system/backups/state"
BACKUP_DAYS = 14


@contextmanager
def locked(vault: Path, rel: str) -> Iterator[None]:
    """One load-change-save of ``rel`` at a time, across processes."""
    path = vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.parent / f".{path.stem}.lock", "a", encoding="utf-8") as handle:
        if fcntl is not None:
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield  # closing the file releases the lock


def _read_valid(path: Path, required: str) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get(required), list) else None


def _backups(vault: Path, rel: str) -> list[Path]:
    """Copies of ``rel``, newest first."""
    stem = Path(rel).stem
    folder = vault / BACKUP_DIR
    daily = sorted(folder.glob(f"{stem}-????-??-??.json"), reverse=True)
    latest = folder / f"{stem}-latest.json"
    return ([latest] if latest.is_file() else []) + daily


def load_guarded(vault: Path, rel: str, required: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """(data, recovery). ``required`` is the list key a good file always has.

    A missing or unreadable file is restored from the newest good copy. An
    unreadable one is first set aside next to the copies, never deleted.
    """
    path = vault / rel
    data = _read_valid(path, required)
    if data is not None:
        return data, None
    exists = path.exists()
    copies = _backups(vault, rel)
    if not exists and not copies:
        return {required: []}, None
    set_aside = ""
    if exists:
        folder = vault / BACKUP_DIR
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%dT%H%M%S%f")
        kept = folder / f"{path.stem}.damaged-{stamp}.json"
        shutil.copy2(path, kept)
        set_aside = str(kept.relative_to(vault))
    for copy in copies:
        data = _read_valid(copy, required)
        if data is not None:
            save(path, data)
            return data, {"problem": "damaged" if exists else "missing", "restored_from": copy.name,
                          "copy_time": datetime.fromtimestamp(copy.stat().st_mtime).astimezone()
                          .isoformat(timespec="seconds"), "set_aside": set_aside}
    data = {required: []}
    save(path, data)
    return data, {"problem": "damaged" if exists else "missing", "restored_from": "", "set_aside": set_aside}


def save_guarded(vault: Path, rel: str, data: dict[str, Any], required: str) -> None:
    """Save ``rel``, keep a copy of what was just written, and one copy per day."""
    path = vault / rel
    if _read_valid(path, required) == data:
        return
    save(path, data)
    folder = vault / BACKUP_DIR
    save(folder / f"{path.stem}-latest.json", data)
    daily = folder / f"{path.stem}-{datetime.now().date().isoformat()}.json"
    save(daily, data)
    for old in sorted(folder.glob(f"{path.stem}-????-??-??.json"), reverse=True)[BACKUP_DAYS:]:
        old.unlink(missing_ok=True)
