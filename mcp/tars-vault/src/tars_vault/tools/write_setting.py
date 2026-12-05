"""write_setting — Set one installation setting in _system/settings.yaml.

Arguments:
  vault: required.
  key:   required dotted key from docs/SETTINGS.md (``timezone``,
         ``mail.read_budget.per_run``, ``schedule``) or ``extensions.<id>.<key>``.
  value: required; checked against the setting's type.
  set_by: optional run or session id. A number setting left above its shipped
         default is listed (with set_by) by sweep_state status and runtime_info
         until it is restored.

The file is edited in place: comments and every other key stay as written. A
missing file is created from the day-one template first. The old file goes to
``_system/backups/`` and the change is logged to the changelog. Settings change
what TARS does: set one only when the owner asked for it.

Returns {status: ok, key, value, created, read_back}.
"""
from __future__ import annotations

from typing import Any

from .. import _common, settings


def write_setting(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    if "value" not in kwargs:
        return _common.error("missing 'value'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    result = settings.write(vault_p, str(kwargs.get("key") or ""), kwargs.get("value"), str(kwargs.get("set_by") or ""))
    if "error" in result:
        return _common.error(result["error"])
    read_back = settings.get(vault_p, result["key"])
    return _common.ok(**result, read_back=read_back.get("value"), warnings=read_back.get("warnings", []))
