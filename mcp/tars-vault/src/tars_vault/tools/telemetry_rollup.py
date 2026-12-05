"""telemetry_rollup — Summarise workspace telemetry inside the helper.

Runs ``scripts/telemetry-rollup.py`` with the helper's own Python, so the
weekly review, the pattern review and the briefing need no shell access to the
plugin folder (scheduled runs often have none). Read-only.

Arguments:
  vault:  required.
  days:   window length, default 7 (ignored when ``since`` is given).
  since, until: optional ISO dates for the window.
  format: ``json`` (default; ``output`` is the parsed rollup, including
          ``skills_loaded``) or ``text`` (``output`` is the printed summary).

Returns {status: ok, format, output} or an error naming the script problem.
"""
from __future__ import annotations

import re
from typing import Any

from .. import _common
from .lint_scan import run_script


def telemetry_rollup(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    fmt = str(kwargs.get("format") or "json")
    if fmt not in ("json", "text"):
        return _common.error("format must be json or text")
    try:
        days = int(kwargs.get("days") or 7)
    except (TypeError, ValueError):
        return _common.error("'days' must be a whole number")
    args = ["--vault", str(vault_p), "--days", str(max(1, days)), "--format", fmt]
    for key in ("since", "until"):
        value = kwargs.get(key)
        if value:
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(value)):
                return _common.error(f"'{key}' must be an ISO date (YYYY-MM-DD)")
            args += [f"--{key}", str(value)]
    result = run_script("telemetry-rollup.py", args, vault_p, 120.0, want_json=(fmt == "json"))
    if result["status"] != "ok":
        return _common.error(result["error"])
    return _common.ok(format=fmt, output=result["output"])
