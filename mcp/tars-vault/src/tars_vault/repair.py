"""Safe, automatic workspace repairs.

Each repair is deterministic and reversible (backups or seeds) and none rewrites
a user note, so they run without asking: from SessionStart once a day
(time-bounded) and from /doctor (``runtime_info(repair=true)``). Key migration
rewrites notes, so it is only counted here; the owner approves it through
``migrate_keys``.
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


def _type_blocks(text: str) -> dict[str, str]:
    """Top-level type name -> its block of text (key line through the last
    indented line), without leading comments."""
    lines = text.split("\n")
    blocks: dict[str, str] = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        if line and not line[0].isspace() and not line.startswith("#") and line.rstrip().endswith(":"):
            name = line.rstrip()[:-1]
            j = i + 1
            while j < len(lines) and (not lines[j] or lines[j][0].isspace()):
                j += 1
            while j > i + 1 and not lines[j - 1].strip():
                j -= 1
            blocks[name] = "\n".join(lines[i:j])
            i = j
        else:
            i += 1
    return blocks


def _extend_enum(text: str, type_name: str, prop: str, values: list[str]) -> str:
    """Append values to ``type_name.property_rules.prop.enum`` in place."""
    lines = text.split("\n")
    start = next((i for i, l in enumerate(lines) if l.rstrip() == f"{type_name}:"), None)
    if start is None:
        return text
    end = next((i for i in range(start + 1, len(lines)) if lines[i] and not lines[i][0].isspace()
                and not lines[i].lstrip().startswith("#")), len(lines))
    rule = next((i for i in range(start + 1, end) if lines[i].rstrip() == f"    {prop}:"), None)
    if rule is None:
        return text
    for i in range(rule + 1, end):
        if not lines[i].startswith("      "):
            break
        stripped = lines[i].strip()
        if stripped.startswith("enum:") and stripped.endswith("]"):
            inner = stripped[len("enum:"):].strip()[1:-1]
            current = [v.strip() for v in inner.split(",") if v.strip()]
            lines[i] = "      enum: [" + ", ".join(current + values) + "]"
            return "\n".join(lines)
    return text


SCHEMA_HISTORY = Path(__file__).resolve().parent / "data" / "schema-history.txt"


def _shipped_entries() -> set[str]:
    """Every ``type.property`` and ``type.property=value`` a shipped seed has had."""
    try:
        text = SCHEMA_HISTORY.read_text(encoding="utf-8")
    except OSError:
        return set()
    return {l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")}


def merge_schema_text(seed_text: str, workspace_text: str, shipped: set[str] | None = None) -> tuple[str, list[str]]:
    """The plugin seed, plus what this workspace added on top of it: extra
    properties (as optional), extra enum values, and whole types the seed does
    not define. The seed wins on everything it defines (required properties,
    tags, sections). Anything an earlier seed shipped and this one dropped
    (``shipped``) is retired, not kept, so the key migration can retire it from
    notes; only the workspace's own additions survive."""
    from .validators import _parse_schemas_yaml, add_optional_properties

    shipped = _shipped_entries() if shipped is None else shipped
    seed = _parse_schemas_yaml(seed_text)
    mine = _parse_schemas_yaml(workspace_text)
    kept: list[str] = []
    text = seed_text.rstrip("\n") + "\n"
    extra_keys: dict[str, list[str]] = {}
    for name, schema in mine.items():
        if name not in seed:
            continue
        seed_schema = seed[name]
        seed_keys = set(seed_schema.get("required_properties") or []) | set(seed_schema.get("optional_properties") or [])
        for key in list(schema.get("required_properties") or []) + list(schema.get("optional_properties") or []):
            if key not in seed_keys and f"{name}.{key}" not in shipped and key not in extra_keys.get(name, []):
                extra_keys.setdefault(name, []).append(key)
        seed_rules = seed_schema.get("property_rules") or {}
        for prop, rule in (schema.get("property_rules") or {}).items():
            theirs = rule.get("enum") if isinstance(rule, dict) else None
            ours = (seed_rules.get(prop) or {}).get("enum")
            if isinstance(theirs, list) and isinstance(ours, list):
                extra = [v for v in theirs if v not in ours and f"{name}.{prop}={v}" not in shipped]
                if extra:
                    text = _extend_enum(text, name, prop, extra)
                    kept += [f"{name}.{prop}={v}" for v in extra]
    if extra_keys:
        text, added = add_optional_properties(text, extra_keys)
        kept += added
    blocks = _type_blocks(workspace_text)
    for name in mine:
        if name not in seed and name in blocks:
            text = text.rstrip("\n") + "\n\n# Kept from this workspace (not in the plugin seed).\n" + blocks[name] + "\n"
            kept.append(name)
    return text, kept


def pending_schema(vault: Path) -> tuple[str, str, list[str]] | None:
    """(current text, upgraded text, kept) when the schema upgrade would change
    the workspace's schema; None when it is current. Reads only."""
    from .validators import _parse_schemas_yaml

    target = vault / "_system" / "schemas.yaml"
    if not target.is_file() or not SCHEMA_SEED.is_file():
        return None
    current = target.read_text(encoding="utf-8")
    merged, kept = merge_schema_text(SCHEMA_SEED.read_text(encoding="utf-8"), current)
    if _parse_schemas_yaml(merged) == _parse_schemas_yaml(current):
        return None
    return current, merged, kept


def upgrade_schema(vault: Path) -> str | None:
    """Bring an existing workspace's schema up to the installed plugin's seed,
    keeping the workspace's own additions. Writes only when the parsed schema
    would change, after a backup."""
    from .validators import _parse_schemas_yaml

    pending = pending_schema(vault)
    if pending is None:
        return None
    current, merged, kept = pending
    target = vault / "_system" / "schemas.yaml"
    knowledge.backup_note(target, vault)
    target.write_text(merged, encoding="utf-8")
    added_types = sorted(set(_parse_schemas_yaml(merged)) - set(_parse_schemas_yaml(current)))
    summary = "upgraded to the plugin schema"
    if added_types:
        summary += "; new types: " + ", ".join(added_types)
    if kept:
        summary += "; kept from this workspace: " + ", ".join(kept)
    knowledge.log_change(vault, "_system/schemas.yaml", "repair", summary)
    return "schema " + summary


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


VERSION_FILES = ("_system/install.yaml", "_system/extensions.yaml", "_system/housekeeping-state.yaml")


def record_version(vault: Path) -> str | None:
    """Record the installed plugin version in the workspace once its schema is
    current, so nothing keeps treating an upgraded workspace as old.

    Updates the top-level ``plugin_version`` line (and ``plugin_version_updated``,
    an absolute date) in each of ``VERSION_FILES`` that records one, keeping the
    rest of each file as written, plus the version in the install pointer when
    it names this workspace. Runs after the other repairs; skipped while a
    schema upgrade is still pending.
    """
    import re
    from datetime import date

    from .tools.scaffold_workspace import _plugin_version

    installed = _plugin_version()
    if not installed or pending_schema(vault) is not None:
        return None
    today = date.today().isoformat()
    changed: list[str] = []
    for rel in VERSION_FILES:
        path = vault / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        match = re.search(r'^plugin_version:\s*["\']?([^"\'\n]*?)["\']?\s*$', text, re.M)
        if not match or match.group(1) == installed:
            continue
        new_text = text[:match.start()] + f'plugin_version: "{installed}"' + text[match.end():]
        stamp = f'plugin_version_updated: "{today}"'
        if re.search(r"^plugin_version_updated:.*$", new_text, re.M):
            new_text = re.sub(r"^plugin_version_updated:.*$", stamp, new_text, count=1, flags=re.M)
        else:
            end = new_text.index(f'plugin_version: "{installed}"') + len(f'plugin_version: "{installed}"')
            new_text = new_text[:end] + "\n" + stamp + new_text[end:]
        knowledge.backup_note(path, vault)
        path.write_text(new_text, encoding="utf-8")
        knowledge.log_change(vault, rel, "repair", f"plugin_version {match.group(1) or 'unset'} -> {installed}")
        changed.append(rel)
    pointer = _common.read_install_pointer()
    try:
        here = str(vault.resolve())
        names_here = pointer.get("workspace_path") and str(Path(pointer["workspace_path"]).expanduser().resolve()) == here
    except (OSError, RuntimeError):
        names_here = False
    if names_here and pointer.get("plugin_version") != installed:
        try:
            _common.write_install_pointer(vault, installed)
            changed.append("install pointer")
        except OSError:
            pass
    if not changed:
        return None
    return f"recorded plugin version {installed} in " + ", ".join(changed)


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


SAFE_REPAIRS = ("restore_schema", "upgrade_schema", "register_pointer", "sweep_backups", "host_memory_setting")


def run(vault: Path, *, migrate_key_synonyms: bool = False, budget_s: float = 2.0) -> dict[str, Any]:
    """Run every safe repair, then record the installed version.

    None of these rewrites a user note. ``migrate_key_synonyms`` additionally
    applies the automatic key renames (a bulk note rewrite after a snapshot); it
    is off by default and only used after the owner agreed (``migrate_keys``
    with ``apply`` and ``approved`` is the usual path)."""
    actions: list[str] = []
    for fn in (restore_schema, upgrade_schema, register_pointer, sweep_backups, host_memory_setting):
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
    if not any(" failed: " in a for a in actions):
        try:
            msg = record_version(vault)
            if msg:
                actions.append(msg)
        except Exception as exc:
            actions.append(f"record_version failed: {exc}")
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
