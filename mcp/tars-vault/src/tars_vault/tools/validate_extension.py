"""validate_extension — Validate a workspace extension, record its test, turn it on.

``test_result`` (passed or failed) stores when the connection was last tried and
how it went, never what was read. ``enable: true`` turns the extension on, and
needs a valid manifest and a passed test. A failed test is recorded but leaves a
connection that is already on as it is: the owner decides.
"""
from __future__ import annotations

from typing import Any

from .. import _common, state
from . import extension_common as ext


def validate_extension(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    extension_id = kwargs.get("extension_id") or kwargs.get("id")
    path = kwargs.get("path")
    if not vault:
        return _common.error("missing 'vault'")
    if not extension_id and not path:
        return _common.error("provide extension_id or path")
    vault_p = _common.resolve_vault_path(vault)

    target = None
    if extension_id:
        target = ext.registered_extension_dirs(vault_p).get(str(extension_id))
        if target is None:
            target = ext.scan_extension_dirs(vault_p).get(str(extension_id))
    if target is None and path:
        target, path_error = ext.safe_workspace_relative_path(vault_p, str(path))
        if path_error:
            return _common.error(path_error)
    if target is None:
        return _common.error("extension not found")

    manifest, errors, warnings = ext.validate_manifest(vault_p, target)
    result, enable = str(kwargs.get("test_result") or ""), kwargs.get("enable") is True
    if result and result not in ("passed", "failed"):
        return _common.error("test_result must be passed or failed")
    ident, extra = str(extension_id or manifest.get("id") or ""), {}
    if result or enable:
        registry = ext.load_registry(vault_p)
        entry = registry["extensions"].get(ident)
        if not isinstance(entry, dict):
            return _common.error("the extension is not registered; use scaffold_extension or install_extension first")
        if result:
            entry.update(last_test=result, last_test_at=state.now_iso())
        if enable and (errors or entry.get("last_test") != "passed"):
            if result:
                ext.write_registry(vault_p, registry)
            return _common.error("not turned on: " + ("; ".join(errors) if errors else "it needs a passed test first"), id=ident)
        if enable:
            entry["enabled"] = True
        ext.write_registry(vault_p, registry)
        extra = {"enabled": bool(entry.get("enabled")), "last_test": entry.get("last_test"), "last_test_at": entry.get("last_test_at")}
    return _common.ok(
        valid=not errors,
        id=manifest.get("id"),
        path=target.relative_to(vault_p).as_posix(),
        manifest=manifest,
        errors=errors,
        warnings=warnings,
        **extra,
    )

