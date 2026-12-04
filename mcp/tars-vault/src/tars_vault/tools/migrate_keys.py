"""migrate_keys — Bring every typed note's frontmatter onto its schema, in bulk.

Plan (default) and apply in one tool, so out-of-schema keys are reconciled once
instead of piling up as lint findings.

Arguments:
  vault:     required.
  apply:     optional bool (default false = plan only).
  approved:  required true with ``apply``.
  decisions: optional map for keys with no automatic mapping, keyed by
             ``type.key`` or ``key``: ``keep`` (add the key to that type's
             ``optional_properties`` in ``_system/schemas.yaml``), ``drop``
             (remove; value kept in the snapshot, backups and changelog), or
             ``rename:<schema key>``.
  accept_recommended: optional bool; with ``apply``, use the recommendation for
             every unmapped key that has no explicit decision.

Automatic, on apply: retired keys dropped (``RETIRED_KEYS``), synonym renames (``tars-updated`` -> ``tars-modified`` ...),
``tars-name``/``tars-aliases`` folded into ``aliases``, ``tars-related`` folded into
the ``## Related`` section. A snapshot of every touched note is taken first.

Returns {status, plan: {renames, folds, unmapped: [{type, key, count, samples,
recommended}]}, applied?: {...}, snapshot?}.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from .. import _common, knowledge
from ..telemetry import append_event
from ..validators import (
    KEY_FOLDS,
    add_optional_properties,
    allowed_keys,
    is_retired,
    load_schemas,
    rename_target,
    schema_for_frontmatter,
)
from .snapshot_notes import snapshot_notes

SKIP_PREFIXES = ("_system/", ".obsidian/", ".git/", ".claude/", ".trash/", "extensions/", "templates/")
VERSIONED_KEY = re.compile(r"-v\d+(-|$)")


def _parse_day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def _as_list(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    return [s.strip() for s in str(value).split(",") if s.strip()]


def _recommend(key: str, count: int) -> str:
    if VERSIONED_KEY.search(key):
        return "drop"
    return "keep" if count >= 3 else "drop"


def _scan(vault: Path, schemas: dict[str, Any]) -> list[dict[str, Any]]:
    found = []
    for path in sorted(vault.rglob("*.md")):
        rel = path.relative_to(vault).as_posix()
        if rel.startswith(SKIP_PREFIXES) or "/." in rel:
            continue
        try:
            fm, body = _common.split_frontmatter(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        if not isinstance(fm, dict):
            continue
        type_name, schema = schema_for_frontmatter(fm, schemas)
        if not schema:
            continue
        allowed = allowed_keys(schema)
        extra = [k for k in fm if str(k).startswith("tars-") and k not in allowed]
        if extra:
            found.append({"path": path, "rel": rel, "fm": fm, "body": body, "type": type_name,
                          "schema": schema, "extra": extra})
    return found


def _decision(decisions: dict[str, Any], type_name: str, key: str) -> str | None:
    value = decisions.get(f"{type_name}.{key}", decisions.get(key))
    return str(value).strip() if value else None


def migrate_keys(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    if not load_schemas(vault_p):
        return _common.error("_system/schemas.yaml is missing; run /doctor to restore it first")
    decisions = kwargs.get("decisions") or {}
    if not isinstance(decisions, dict):
        return _common.error("'decisions' must be a mapping")
    apply = bool(kwargs.get("apply"))
    if apply and kwargs.get("approved") is not True:
        return _common.error("applying key migration rewrites notes in bulk: pass approved=true after the user agreed")
    # Plan and apply against the schema the installed plugin ships, so the plan
    # is the same whether or not the schema upgrade ran first. Apply performs the
    # (safe, backed-up) upgrade before touching notes; plan only reads.
    from .. import repair
    from ..validators import _parse_schemas_yaml

    schema_upgrade = None
    if apply:
        schema_upgrade = repair.upgrade_schema(vault_p)
        schemas = load_schemas(vault_p)
    else:
        pending = repair.pending_schema(vault_p)
        schemas = _parse_schemas_yaml(pending[1]) if pending else load_schemas(vault_p)
        if pending:
            schema_upgrade = "pending: apply (or /doctor) upgrades the schema first"

    notes = _scan(vault_p, schemas)
    renames: dict[str, int] = {}
    folds: dict[str, int] = {}
    retired: dict[str, int] = {}
    unmapped: dict[tuple[str, str], dict[str, Any]] = {}
    for n in notes:
        for key in n["extra"]:
            target = rename_target(key, n["schema"])
            if target:
                renames[f"{key} -> {target}"] = renames.get(f"{key} -> {target}", 0) + 1
            elif key in KEY_FOLDS:
                folds[f"{key} -> {KEY_FOLDS[key]}"] = folds.get(f"{key} -> {KEY_FOLDS[key]}", 0) + 1
            elif is_retired(n["type"], key):
                retired[f"{n['type']}.{key}"] = retired.get(f"{n['type']}.{key}", 0) + 1
            else:
                row = unmapped.setdefault((n["type"], key), {"type": n["type"], "key": key, "count": 0, "samples": []})
                row["count"] += 1
                if len(row["samples"]) < 2:
                    row["samples"].append(str(n["fm"].get(key))[:60])
    for row in unmapped.values():
        row["recommended"] = _recommend(row["key"], row["count"])
    plan = {
        "notes_affected": len(notes),
        "renames": renames,
        "folds": folds,
        "retired": retired,
        "unmapped": sorted(unmapped.values(), key=lambda r: (-r["count"], r["type"], r["key"])),
    }
    if not apply:
        return _common.ok(plan=plan, schema_upgrade=schema_upgrade)

    accept = bool(kwargs.get("accept_recommended"))
    resolved: dict[tuple[str, str], str] = {}
    for (type_name, key), row in unmapped.items():
        choice = _decision(decisions, type_name, key) or (row["recommended"] if accept else None)
        if choice:
            if choice not in ("keep", "drop") and not choice.startswith("rename:"):
                return _common.error(f"decision for {type_name}.{key} must be keep, drop or rename:<key>")
            resolved[(type_name, key)] = choice

    snap = snapshot_notes(vault=str(vault_p), paths=[n["rel"] for n in notes], label="migrate-keys") if notes else {}
    if notes and snap.get("status") != "ok":
        return _common.error(f"snapshot failed, nothing changed: {snap.get('reason')}")

    keep: dict[str, list[str]] = {}
    for (type_name, key), choice in resolved.items():
        if choice == "keep":
            keep.setdefault(type_name, []).append(key)
    schema_added: list[str] = []
    if keep:
        schema_path = vault_p / "_system" / "schemas.yaml"
        knowledge.backup_note(schema_path, vault_p)
        text, schema_added = add_optional_properties(schema_path.read_text(encoding="utf-8"), keep)
        schema_path.write_text(text, encoding="utf-8")
        knowledge.log_change(vault_p, "_system/schemas.yaml", "migrate_keys", "kept keys: " + ", ".join(schema_added), tier="confirmed")

    counts = {"renamed": 0, "folded": 0, "retired": 0, "dropped": 0, "kept": len(schema_added), "left": 0, "notes_changed": 0}
    for n in notes:
        fm, body = dict(n["fm"]), n["body"]
        changes: list[str] = []
        for key in n["extra"]:
            if key not in fm:
                continue
            value = fm.get(key)
            target = rename_target(key, n["schema"])
            choice = resolved.get((n["type"], key))
            if choice and choice.startswith("rename:"):
                target = choice.split(":", 1)[1].strip()
            if target:
                fm.pop(key)
                current = fm.get(target)
                if current in (None, "", []):
                    fm[target] = value
                else:
                    a, b = _parse_day(current), _parse_day(value)
                    if a and b and b > a:
                        fm[target] = value
                    elif str(current) != str(value):
                        changes.append(f"{key}={value!s:.60} dropped ({target} kept {current!s:.30})")
                changes.append(f"{key} -> {target}")
                counts["renamed"] += 1
            elif key in KEY_FOLDS:
                fm.pop(key)
                dest = KEY_FOLDS[key]
                if dest == "aliases":
                    aliases = _as_list(fm.get("aliases"))
                    stem = n["path"].stem.lower()
                    for item in _as_list(value):
                        if item.lower() != stem and item not in aliases:
                            aliases.append(item)
                    if aliases:
                        fm["aliases"] = aliases
                else:
                    links = _as_list(value)
                    section = knowledge.get_section(body, "Related") or ""
                    new = [l for l in links if l not in section]
                    if new:
                        content = (section.rstrip() + "\n" if section.strip() else "") + "\n".join(f"- {l}" for l in new)
                        body, _ = knowledge.set_section(body, "Related", content)
                changes.append(f"{key} folded into {dest}")
                counts["folded"] += 1
            elif is_retired(n["type"], key):
                fm.pop(key)
                changes.append(f"retired {key}={value!s:.80}")
                counts["retired"] += 1
            elif choice == "drop":
                fm.pop(key)
                changes.append(f"dropped {key}={value!s:.80}")
                counts["dropped"] += 1
            elif choice == "keep":
                pass
            else:
                counts["left"] += 1
        if changes:
            _common.write_note_text(n["path"], _common.build_note_text(fm, body), backup=True)
            knowledge.log_change(vault_p, n["rel"], "migrate_keys", "; ".join(changes), tier="confirmed")
            counts["notes_changed"] += 1
    append_event(vault_p, {"event": "keys_migrated", **counts})
    remaining = _scan(vault_p, load_schemas(vault_p))
    return _common.ok(
        plan=plan, applied=counts, schema_keys_added=schema_added,
        snapshot=snap.get("snapshot"), notes_still_outside_schema=len(remaining), schema_upgrade=schema_upgrade,
    )
