"""Safe, automatic workspace repairs.

Each repair is deterministic and reversible (backups or seeds), so it runs
without asking: from SessionStart once a day (time-bounded) and from /doctor
(``runtime_info(repair=true)``). Anything that needs a judgement (keys with no
schema mapping) is counted here and resolved once through ``migrate_keys``.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

from . import _common, knowledge, search_index

PLUGIN_ROOT = Path(__file__).resolve().parents[4]
SCHEMA_SEED = PLUGIN_ROOT / "templates" / "system" / "schemas.yaml"
INDEXED_DIRS = ("memory", "journal", "contexts", "archive/transcripts")


def restore_schema(vault: Path) -> str | None:
    target = vault / "_system" / "schemas.yaml"
    if target.is_file() or not SCHEMA_SEED.is_file():
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SCHEMA_SEED, target)
    knowledge.log_change(vault, "_system/schemas.yaml", "repair", "restored missing schema from the plugin seed")
    return "restored _system/schemas.yaml"


def sweep_backups(vault: Path) -> str | None:
    moved = knowledge.sweep_all_stray_backups(vault)
    pruned = 0
    root = vault / knowledge.BACKUP_DIR
    if root.is_dir():
        for folder in {p.parent for p in root.rglob("*.md") if p.is_file() and "snapshots" not in p.relative_to(root).parts[:1]}:
            pruned += knowledge.prune_backups(folder)
    if not moved and not pruned:
        return None
    return f"moved {len(moved)} stray backup(s) into _system/backups/, pruned {pruned} past retention"


def refresh_index(vault: Path, *, budget_s: float = 2.0, cap: int = 400) -> str | None:
    """Re-index notes edited outside TARS and drop rows for deleted notes."""
    db = search_index.index_path(vault)
    if not db.is_file():
        return None
    start = time.monotonic()
    stamp = db.stat().st_mtime
    indexed: set[str] = set()
    try:
        conn, _vec = search_index.open_index(db, load_vec=False)
        try:
            indexed = {str(r[0]) for r in conn.execute("SELECT DISTINCT path FROM fts_notes")}
        finally:
            conn.close()
    except Exception:
        return None
    refreshed = removed = 0
    seen: set[str] = set()
    for rel_dir in INDEXED_DIRS:
        root = vault / rel_dir
        if not root.is_dir():
            continue
        for md in root.rglob("*.md"):
            rel = md.relative_to(vault).as_posix()
            seen.add(rel)
            if refreshed >= cap or time.monotonic() - start > budget_s:
                break
            try:
                stale = rel not in indexed or md.stat().st_mtime > stamp + 1
            except OSError:
                continue
            if stale and search_index.refresh_note(vault, md):
                refreshed += 1
    for rel in indexed - seen:
        if time.monotonic() - start > budget_s:
            break
        if not (vault / rel).exists() and search_index.remove_note(vault, rel):
            removed += 1
    if not refreshed and not removed:
        return None
    return f"search index: refreshed {refreshed} note(s), removed {removed} deleted"


def register_pointer(vault: Path) -> str | None:
    recorded = _common.read_install_pointer_workspace()
    here = vault.resolve()
    if recorded and Path(recorded).expanduser().resolve() == here:
        return None
    if recorded and (Path(recorded).expanduser() / "_system" / "install.yaml").is_file():
        return None  # it names another live workspace: the user decides (/doctor register_install)
    recorded_here = _common.read_install_workspace_path(vault)
    if not recorded_here or Path(recorded_here).expanduser().resolve() != here:
        return None  # only a workspace whose own install record names it
    try:
        from .tools.scaffold_workspace import _plugin_version
        _common.write_install_pointer(vault, _plugin_version())
    except Exception:
        return None
    return "registered the install pointer for this workspace"


def host_memory_setting(vault: Path) -> str | None:
    """Keep ``<workspace>/.claude/settings.json`` autoMemoryEnabled in line with
    the ``memory.host_auto_memory`` setting (default off), so requests to remember
    something land in TARS memory rather than the host's own memory files."""
    import json

    from . import settings as tars_settings
    wanted_on = str(tars_settings.get(vault, "memory.host_auto_memory").get("value") or "off") == "on"
    path = vault / ".claude" / "settings.json"
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            data = loaded if isinstance(loaded, dict) else {}
        except (OSError, ValueError):
            return None  # never overwrite a settings file we cannot parse
    if data.get("autoMemoryEnabled") is wanted_on:
        return None
    data["autoMemoryEnabled"] = wanted_on
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    knowledge.log_change(vault, ".claude/settings.json", "repair",
                         f"autoMemoryEnabled set to {str(wanted_on).lower()} (memory.host_auto_memory)")
    return f"host auto-memory {'on' if wanted_on else 'off'} in this workspace (memory.host_auto_memory)"


def keys_outside_schema(vault: Path) -> dict[str, Any]:
    from .tools.migrate_keys import migrate_keys
    plan = migrate_keys(vault=str(vault)).get("plan") or {}
    return {
        "notes": plan.get("notes_affected", 0),
        "automatic": sum((plan.get("renames") or {}).values()) + sum((plan.get("folds") or {}).values())
        + sum((plan.get("retired") or {}).values()),
        "need_decision": len(plan.get("unmapped") or []),
    }


def run(vault: Path, *, migrate_key_synonyms: bool = False, budget_s: float = 2.0) -> dict[str, Any]:
    """Run every safe repair. ``migrate_key_synonyms`` also applies the automatic
    key renames and folds (bulk note rewrite, snapshot first) — /doctor only."""
    actions: list[str] = []
    for fn in (restore_schema, register_pointer, sweep_backups, host_memory_setting):
        try:
            msg = fn(vault)
        except Exception as exc:  # repairs never break the caller
            msg = f"{fn.__name__} failed: {exc}"
        if msg:
            actions.append(msg)
    try:
        msg = refresh_index(vault, budget_s=budget_s)
        if msg:
            actions.append(msg)
    except Exception as exc:
        actions.append(f"refresh_index failed: {exc}")
    keys: dict[str, Any] = {}
    try:
        keys = keys_outside_schema(vault)
        if migrate_key_synonyms and keys.get("automatic"):
            from .tools.migrate_keys import migrate_keys
            out = migrate_keys(vault=str(vault), apply=True, approved=True)
            applied = out.get("applied") or {}
            actions.append(f"keys: renamed {applied.get('renamed', 0)}, folded {applied.get('folded', 0)}, "
                           f"retired {applied.get('retired', 0)} "
                           f"(snapshot {out.get('snapshot')})")
            keys = keys_outside_schema(vault)
    except Exception as exc:
        actions.append(f"key scan failed: {exc}")
    return {"actions": actions, "keys": keys}
