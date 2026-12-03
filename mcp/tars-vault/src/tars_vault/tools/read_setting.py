"""read_setting — Read installation settings from _system/settings.yaml.

Arguments:
  vault: required.
  key:   optional dotted key (``timezone``, ``mail.read_budget.per_run``) or a
         prefix (``thinking``). Omit to return every setting.

Returns {status: ok, found, key, value, source|sources, warnings}. ``source`` is
``workspace``, ``extension:<id>`` or ``default``.
"""
from __future__ import annotations

from typing import Any

from .. import _common
from .. import settings


def read_setting(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    key = kwargs.get("key")
    return _common.ok(**settings.get(vault_p, str(key) if key else None))
