"""Installation settings: ``_system/settings.yaml``.

Per-user values live here, never as constants in skills, hooks or the helper.
Precedence for a key: workspace ``_system/settings.yaml`` > an enabled
extension's ``settings.defaults.yaml`` > the schema default below. No default
may reveal anyone's environment: the time zone comes from the system, names and
domains default to empty.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any

from .tools import extension_common as ext

SETTINGS_REL = "_system/settings.yaml"

# key -> (type, default, description). Types: str, int, list, map, enum:<a|b>.
SCHEMA: dict[str, tuple[str, Any, str]] = {
    "timezone": ("str", None, "IANA time zone; defaults to the system time zone"),
    "user.name": ("str", "", "How TARS addresses the owner"),
    "user.role": ("str", "", "Owner's role, used to frame briefings and drafts"),
    "org.internal_domains": ("list", [], "Email domains treated as internal (a priority signal, never a filter)"),
    "org.manager": ("str", "", "Name of the owner's manager (a people note title)"),
    "people.one_on_one": ("list", [], "People the owner meets one-to-one, or a pointer to where that list lives"),
    "mail.read_budget.per_run": ("int", 15, "Maximum message bodies read per sweep run"),
    "mail.read_budget.per_day": ("int", 40, "Maximum message bodies read per day"),
    "sweep.caps.per_item": ("int", 3, "Maximum proposals staged from one source item"),
    "sweep.caps.per_run": ("int", 15, "Maximum proposals staged per sweep run"),
    "sessions.excluded_projects": ("list", [], "Working directories whose sessions are never digested"),
    "staleness.fresh_days": ("int", 30, "Items active within this many days are fresh"),
    "staleness.aging_days": ("int", 60, "Items idle beyond fresh and up to this many days are aging"),
    "staleness.stale_days": ("int", 90, "Items idle up to this many days are stale; beyond is expired"),
    "schedule": ("map", {}, "Scheduled jobs and times; empty means no schedules"),
    "thinking.default_stance": ("enum:facilitator|partner|do-it-for-me", "partner", "Default stance for think and ideate"),
    "thinking.favorite_methods": ("list", [], "Critique or ideation methods to offer first"),
    "thinking.additional_methods": ("list", [], "User-defined methods (name, category, description)"),
    "thinking.personas": ("list", [], "Room voices: generic roles or user-defined personas"),
    "thinking.reader_lenses": ("list", [], "Reader lenses for document review (e.g. executive, finance)"),
    "thinking.idea_targets": ("map", {"quick": 10, "deep": 30}, "Idea-count targets per ideation depth"),
    "research.query_budget": ("int", 3, "Queries per evidence source per question"),
    "research.freshness_windows": ("map", {"status": 14, "metrics": 30, "org": 90}, "Days a fact of each kind stays fresh"),
    "memory.host_auto_memory": ("enum:off|on", "off", "Claude Code's own auto-memory inside the workspace; off sends remember requests to TARS"),
    "handoffs.on_complete": ("enum:offer|continue|stop", "offer", "What a skill does at a checkpoint when the next step is known"),
}

TOP_LEVEL_KEYS = sorted({k.split(".")[0] for k in SCHEMA})


def system_timezone() -> str:
    tz = os.environ.get("TZ", "").strip()
    if tz and "/" in tz:
        return tz.lstrip(":")
    try:
        target = os.path.realpath("/etc/localtime")
        marker = "zoneinfo/"
        if marker in target:
            return target.split(marker, 1)[1]
    except OSError:
        pass
    offset = datetime.now().astimezone().strftime("%z")
    return f"UTC{offset[:3]}:{offset[3:]}" if offset else "UTC"


def _flatten(data: Any, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    if not isinstance(data, dict):
        return out
    for key, value in data.items():
        full = f"{prefix}{key}"
        if full in SCHEMA or not isinstance(value, dict):
            out[full] = value
        else:
            nested = _flatten(value, full + ".")
            out.update(nested if nested else {full: value})
    return out


def _default(key: str) -> Any:
    if key == "timezone":
        return system_timezone()
    return SCHEMA[key][1]


def load(vault: Path) -> tuple[dict[str, tuple[Any, str]], list[str]]:
    """Return ({key: (value, source)}, warnings)."""
    warnings: list[str] = []
    values: dict[str, tuple[Any, str]] = {k: (_default(k), "default") for k in SCHEMA}
    for manifest in ext.enabled_extension_manifests(vault):
        rel = manifest.get("_extension_path")
        if not rel:
            continue
        defaults_path = vault / str(rel) / "settings.defaults.yaml"
        if defaults_path.is_file():
            for key, value in _flatten(ext.load_yaml_file(defaults_path)).items():
                values[key] = (value, f"extension:{manifest.get('_extension_id')}")
    path = vault / SETTINGS_REL
    if path.is_file():
        for key, value in _flatten(ext.load_yaml_file(path)).items():
            if key not in SCHEMA and not key.startswith("extensions."):
                warnings.append(f"unknown setting {key!r} (kept, but no skill reads it)")
            problem = _type_error(key, value)
            if problem:
                warnings.append(problem)
                continue
            values[key] = (value, "workspace")
    return values, warnings


def _type_error(key: str, value: Any) -> str | None:
    if key not in SCHEMA or value is None:
        return None
    kind = SCHEMA[key][0]
    ok = {
        "str": isinstance(value, str),
        "int": isinstance(value, int) and not isinstance(value, bool),
        "list": isinstance(value, list),
        "map": isinstance(value, dict),
    }.get(kind)
    if kind.startswith("enum:"):
        ok = str(value) in kind[5:].split("|")
    return None if ok else f"setting {key!r} should be {kind}; using the default"


def get(vault: Path, key: str | None = None) -> dict[str, Any]:
    values, warnings = load(vault)
    if key:
        exact = {k: v for k, v in values.items() if k == key}
        prefixed = {k: v for k, v in values.items() if k.startswith(key + ".")}
        found = exact or prefixed
        if not found:
            return {"found": False, "key": key, "warnings": warnings}
        if exact:
            value, source = exact[key]
            return {"found": True, "key": key, "value": value, "source": source, "warnings": warnings}
        return {
            "found": True,
            "key": key,
            "value": {k[len(key) + 1:]: v for k, (v, _s) in prefixed.items()},
            "sources": {k: s for k, (_v, s) in prefixed.items()},
            "warnings": warnings,
        }
    return {
        "found": True,
        "value": {k: v for k, (v, _s) in values.items()},
        "sources": {k: s for k, (_v, s) in values.items()},
        "warnings": warnings,
    }


def render_initial(user_name: str = "", user_role: str = "", timezone: str | None = None) -> str:
    """Settings file written by /welcome: only the values that matter on day one."""
    def q(text: str) -> str:
        return '"' + str(text).replace('"', '\\"') + '"'

    return (
        "# TARS installation settings. Edit freely; unset keys use defaults.\n"
        "# Read with the read_setting helper tool. Full key list: docs/SETTINGS.md.\n"
        f"timezone: {q(timezone or system_timezone())}\n"
        "user:\n"
        f"  name: {q(user_name)}\n"
        f"  role: {q(user_role)}\n"
        "org:\n"
        "  internal_domains: []\n"
        '  manager: ""\n'
        "people:\n"
        "  one_on_one: []\n"
    )
