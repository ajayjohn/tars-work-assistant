"""runtime_info — deterministic TARS local helper health check.

This tool is intentionally light: if it can be called, the TARS local helper is
connected. It reports required runtime state and optional search enhancements
without mutating the workspace.

``register_install=true`` writes the user-level install pointer for a workspace
that already has ``_system/install.yaml`` recording this same folder. That is
the upgrade path for installs created before the pointer existed; the pointer
lives outside the workspace and holds only path, version and guard patterns.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from .. import _common


def runtime_info(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    checks: list[dict[str, Any]] = []

    if sys.version_info >= (3, 10):
        checks.append({"check": "python", "status": "ok", "message": sys.version.split()[0]})
    else:
        checks.append({
            "check": "python",
            "status": "error",
            "message": f"Python 3.10+ required; found {sys.version.split()[0]}",
        })

    checks.append({
        "check": "local_helper_transport",
        "status": "ok",
        "message": "Bundled stdlib MCP transport available",
    })

    register_install = bool(kwargs.get("register_install", False))
    pointer_written = None
    repaired: dict = {}

    if vault:
        workspace = _common.resolve_vault_path(vault)
        checks.append({"check": "workspace_path", "status": "ok", "message": str(workspace)})
        install_path = workspace / "_system" / "install.yaml"
        if install_path.is_file():
            checks.append({"check": "install_record", "status": "ok", "message": "_system/install.yaml found"})
        else:
            checks.append({"check": "install_record", "status": "warning", "message": "No _system/install.yaml found yet"})
        target = workspace if workspace.exists() else workspace.parent
        if target.exists() and os.access(target, os.W_OK):
            checks.append({"check": "write_permission", "status": "ok", "message": f"Writable: {target}"})
        else:
            checks.append({"check": "write_permission", "status": "error", "message": f"Not writable or missing: {target}"})
        repaired: dict = {}
        if kwargs.get("repair") and install_path.is_file():
            from .. import repair
            repaired = repair.run(workspace, migrate_key_synonyms=True, budget_s=20.0)
        if (workspace / "_system" / "schemas.yaml").is_file():
            checks.append({"check": "schemas", "status": "ok", "message": "_system/schemas.yaml found"})
        elif install_path.is_file():
            checks.append({"check": "schemas", "status": "error", "message": "_system/schemas.yaml is missing, so note validation cannot run. Run runtime_info with repair=true to restore it."})
        pointer_written = _pointer_check(workspace, install_path, register_install, checks)
        keys = repaired.get("keys") if repaired else None
        if keys is None and install_path.is_file() and (workspace / "_system" / "schemas.yaml").is_file():
            try:
                from .. import repair
                keys = repair.keys_outside_schema(workspace)
            except Exception:
                keys = None
        if keys:
            if keys.get("automatic"):
                checks.append({"check": "schema_keys", "status": "warning", "message": f"{keys['automatic']} key(s) have a schema synonym; repair=true renames them."})
            if keys.get("need_decision"):
                checks.append({"check": "schema_keys", "status": "warning", "message": f"{keys['need_decision']} key(s) outside the schema need one keep/drop decision: call migrate_keys for the plan."})
            if not keys.get("automatic") and not keys.get("need_decision"):
                checks.append({"check": "schema_keys", "status": "ok", "message": "All typed notes use schema keys"})
    else:
        checks.append({"check": "workspace_path", "status": "warning", "message": "No workspace path supplied"})

    errors = [c for c in checks if c["status"] == "error"]
    warnings = [c for c in checks if c["status"] == "warning"]
    return _common.ok(
        helper="connected",
        required_runtime="ok" if not errors else "error",
        optional_search="checked_by_search_tool",
        errors=len(errors),
        warnings=len(warnings),
        checks=checks,
        install_pointer=pointer_written,
        repairs=(repaired.get("actions") if vault and repaired else []),
    )


def _pointer_check(workspace: Path, install_path: Path, register: bool, checks: list[dict[str, Any]]) -> str | None:
    recorded = _common.read_install_pointer_workspace()
    here = str(workspace.resolve())
    if recorded and str(Path(recorded).expanduser().resolve()) == here:
        checks.append({"check": "install_pointer", "status": "ok", "message": "Install pointer records this workspace"})
        return None
    if not register:
        message = (
            f"Install pointer records another workspace ({recorded}). Ask the user which folder is their "
            "workspace; register_install=true points TARS here" if recorded
            else "No install pointer; scheduled runs and sessions started elsewhere cannot find this workspace. "
            "Re-run with repair=true to fix"
        )
        checks.append({"check": "install_pointer", "status": "warning", "message": message + "."})
        return None
    recorded_here = _common.read_install_workspace_path(workspace)
    if not install_path.is_file() or not recorded_here or str(Path(recorded_here).expanduser().resolve()) != here:
        checks.append({"check": "install_pointer", "status": "error", "message": "Not registered: this folder's install record does not name this folder. Run /welcome first."})
        return None
    try:
        from .scaffold_workspace import _plugin_version
        path = str(_common.write_install_pointer(workspace, _plugin_version()))
    except OSError as exc:
        checks.append({"check": "install_pointer", "status": "error", "message": f"Could not write the install pointer: {exc}"})
        return None
    checks.append({"check": "install_pointer", "status": "ok", "message": f"Install pointer written: {path}"})
    return path
