"""resolve_extension — Match enabled workspace extensions for a core workflow.

Returns every matching extension, ordered by score, in ``matches`` and the ids
to load in ``load``. Skills must load every id in ``load`` before provider
calls. Invalid extensions are reported in ``invalid`` instead of being dropped.
"""
from __future__ import annotations

from typing import Any

from .. import _common
from . import extension_common as ext


def resolve_extension(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    vault_p = _common.resolve_vault_path(vault)
    skill = kwargs.get("skill")
    mode = kwargs.get("mode")
    capability = kwargs.get("capability")
    provider = kwargs.get("provider")
    tool_names = kwargs.get("tool_names") or []
    if isinstance(tool_names, str):
        tool_names = [tool_names]
    tool_names = [str(t) for t in tool_names]

    matches: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    for extension_id, entry in sorted(ext.registry_entries(vault_p).items()):
        if not isinstance(entry, dict) or not entry.get("enabled", False):
            continue
        path = entry.get("path")
        if not path:
            invalid.append({"id": extension_id, "errors": ["registry entry has no path"]})
            continue
        target, path_error = ext.safe_workspace_relative_path(vault_p, str(path))
        if path_error or target is None:
            invalid.append({"id": extension_id, "path": str(path), "errors": [path_error or "bad path"]})
            continue
        manifest, errors, warnings = ext.validate_manifest(vault_p, target)
        if errors:
            invalid.append({"id": extension_id, "path": str(path), "errors": errors})
            continue
        matched, score, reasons = ext.match_extension(
            manifest,
            skill=str(skill) if skill else None,
            mode=str(mode) if mode else None,
            capability=str(capability) if capability else None,
            provider=str(provider) if provider else None,
            tool_names=tool_names,
        )
        if not matched:
            continue
        entrypoints = manifest.get("entrypoints") if isinstance(manifest.get("entrypoints"), dict) else {}
        owns = manifest.get("owns") if isinstance(manifest.get("owns"), dict) else {}
        matches.append(
            {
                "id": extension_id,
                "score": score,
                "reasons": reasons,
                "root": "workspace",
                "path": target.relative_to(vault_p).as_posix(),
                "type": manifest.get("type"),
                "version": manifest.get("version"),
                "activation": str(manifest.get("activation") or "matched"),
                "summary": manifest.get("summary") or "",
                "capabilities": ext.provided_capabilities(manifest),
                "enforcement": str(owns.get("enforcement") or "advisory"),
                "entrypoints": entrypoints,
                "warnings": warnings,
            }
        )

    matches.sort(key=lambda item: (-int(item["score"]), str(item["id"])))
    # Every match in ``load`` is loaded, so several matches for a skill are
    # normal. ``ambiguous`` is only for a lookup that needs one answer: a
    # capability or provider request where the top two candidates tie.
    top_tied = bool(capability or provider) and len(matches) > 1 and matches[0]["score"] == matches[1]["score"]
    return _common.ok(
        matches=matches,
        load=[m["id"] for m in matches],
        selected=matches[0] if matches else None,
        ambiguous=top_tied,
        invalid=invalid,
        skill=ext.normalize_skill(skill) if skill else "",
        always_on=ext.always_on_digest(vault_p),
    )
