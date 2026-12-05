"""lint_scan — Run lint's scanners inside the helper.

Lint's scanners are scripts in the plugin's ``scripts/`` folder. Some hosts give
a run no shell that can read the plugin folder (scheduled and cloud runs in the
desktop host, for example), so lint calls them through this tool instead: the
helper runs on the host, next to the plugin, and needs no shell access.

Arguments:
  vault:     required.
  check:     ``all`` (default) or one of CHECKS below.
  apply:     only for ``wikilinks``, ``heal`` and ``hydration``: apply the repair
             tier. ``wikilinks`` and ``heal`` fix bracket artifacts and
             high-confidence link targets through the scripts' own ``--apply``
             modes, which back up and log every change; ``hydration`` writes the
             counts to the ``hydration`` block of ``_system/maturity.yaml``.
  timeout_s: per scanner, default 120.

Returns {status: ok, results: {check: {status: ok|error|unavailable, output | error}},
failed: [checks that did not run]}. Long lists in an output are cut to
``MAX_ITEMS`` entries with a ``<key>_truncated`` count. The ``secrets`` check
returns file, line, severity and pattern name only, never the matched text.
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .. import _common

PLUGIN_ROOT = Path(__file__).resolve().parents[5]
SCRIPTS = PLUGIN_ROOT / "scripts"
MAX_ITEMS = 100

# check -> (script, read-only args, apply args or None). ``{v}`` is the workspace.
CHECKS: dict[str, tuple[str, list[str], list[str] | None]] = {
    "knowledge": ("knowledge-lint.py", ["--vault", "{v}", "--json"], None),
    "schema": ("validate-schema.py", ["{v}"], None),
    "health": ("health-check.py", ["--vault", "{v}", "--json"], None),
    "wikilinks": ("fix-wikilinks.py", ["--vault", "{v}", "--json", "--dry-run", "--repair-broken"],
                  ["--vault", "{v}", "--json", "--apply", "--repair-broken"]),
    "heal": ("heal-wikilinks.py", ["--vault", "{v}", "--json", "--dry-run"], ["--vault", "{v}", "--json", "--apply"]),
    "hydration": ("sync.py", ["{v}", "--hydration"], ["{v}", "--hydration"]),
    "secrets": ("", [], None),  # in-process, see scan_secrets.scan_path
}


def _trim(value: Any) -> Any:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if isinstance(item, list) and len(item) > MAX_ITEMS:
                out[key] = [_trim(i) for i in item[:MAX_ITEMS]]
                out[f"{key}_truncated"] = len(item) - MAX_ITEMS
            else:
                out[key] = _trim(item)
        return out
    if isinstance(value, list):
        return [_trim(i) for i in value]
    return value


def _run(check: str, vault: Path, apply: bool, timeout_s: float) -> dict[str, Any]:
    if check == "secrets":
        from .scan_secrets import scan_path

        result = scan_path(vault, ".")
        return {"status": "ok", "output": _trim(result)}
    script, args, apply_args = CHECKS[check]
    result = run_script(script, [a.format(v=str(vault)) for a in (apply_args if apply else args)], vault, timeout_s)
    if result["status"] != "ok":
        return result
    output = result["output"]
    if check == "hydration" and apply and isinstance(output.get("hydration"), dict):
        result["written"] = _write_hydration(vault, output["hydration"])
    result["output"] = _trim(output)
    return result


def run_script(script: str, args: list[str], vault: Path, timeout_s: float, want_json: bool = True) -> dict[str, Any]:
    """Run one shipped script with the helper's own Python; parse its JSON."""
    path = SCRIPTS / script
    if not path.is_file():
        return {"status": "unavailable", "error": f"{script} is not in this plugin install"}
    argv = [sys.executable, str(path), *args]
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout_s, cwd=str(vault))
    except subprocess.TimeoutExpired:
        return {"status": "error", "error": f"{script} did not finish within {int(timeout_s)} s"}
    except OSError as exc:
        return {"status": "error", "error": f"{script} could not start: {exc}"}
    text = proc.stdout.strip()
    if not want_json:
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
            return {"status": "error", "error": f"{script} exited {proc.returncode}: " + " | ".join(tail)}
        return {"status": "ok", "exit_code": 0, "output": text}
    start = text.find("{")
    try:
        output = json.loads(text[start:]) if start >= 0 else None
    except ValueError:
        output = None
    if output is None:
        tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
        return {"status": "error", "error": f"{script} exited {proc.returncode}: " + " | ".join(tail)}
    # validate-schema and scan-style scripts exit non-zero when they find problems.
    return {"status": "ok", "exit_code": proc.returncode, "output": output}


def _write_hydration(vault: Path, counts: dict[str, Any]) -> str:
    from .. import settings

    path = vault / "_system" / "maturity.yaml"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    for key, value in counts.items():
        text = settings.set_in_text(text, f"hydration.{key}", value)
    if not text.endswith("\n"):
        text += "\n"
    _common.write_note_text(path, text, backup=False)
    return "_system/maturity.yaml"


def lint_scan(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    check = str(kwargs.get("check") or "all")
    apply = bool(kwargs.get("apply"))
    if check != "all" and check not in CHECKS:
        return _common.error(f"check must be all or one of: {', '.join(CHECKS)}")
    if apply and (check == "all" or CHECKS[check][2] is None):
        return _common.error("apply is only for check=wikilinks, heal or hydration (the repair tier)")
    try:
        timeout_s = float(kwargs.get("timeout_s") or 120)
    except (TypeError, ValueError):
        return _common.error("'timeout_s' must be a number")
    names = list(CHECKS) if check == "all" else [check]
    # heal runs after wikilinks has repaired bracket artifacts; read-only scans are independent.
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {name: pool.submit(_run, name, vault_p, apply, timeout_s) for name in names}
        results = {name: futures[name].result() for name in names}
    failed = [name for name, r in results.items() if r["status"] != "ok"]
    return _common.ok(check=check, applied=apply, results=results, failed=failed)
