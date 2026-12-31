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
    "people.direct_reports": ("list", [], "People who report to the owner (people note titles)"),
    "messages.scope": ("list", [], "Chats TARS may read, added to those an enabled extension declares; none in either place means no chats are read"),
    "mail.read_budget.per_run": ("int", 15, "Maximum message bodies read per sweep run"),
    "mail.read_budget.per_day": ("int", 40, "Maximum message bodies read per day"),
    "mail.read_budget.reserve": ("int", 0, "Reads per day kept for sweeps: a read that is not part of a sweep cannot take the last N"),
    "mail.read_budget.override_max": ("int", 0, "Extra reads per day a logged override (with a reason) may take beyond the limits"),
    "sweep.caps.per_item": ("int", 3, "Maximum proposals staged from one source item"),
    "sweep.caps.per_run": ("int", 15, "Maximum proposals staged per sweep run"),
    "sweep.run_ttl_minutes": ("int", 60, "An unfinished sweep run younger than this still claims its sources"),
    "sweep.default_window_days": ("int", 7, "Days a source with no watermark is listed back on its first run"),
    "tasks.tracking": ("enum:auto|ask", "auto", "auto: items that are clearly the owner's are tracked without asking; ask: every item waits for a yes"),
    "queue.stale_days": ("int", 30, "Days an open question or confirmation waits before it is asked again once, then closed as no answer; 0 turns aging off"),
    "queue.caps.per_run": ("int", 10, "New questions and confirmations one run may add to the owner queue"),
    "queue.caps.open": ("int", 50, "Open questions and confirmations the owner queue holds; 0 means no limit"),
    "questions.per_day": ("int", 3, "Questions a day about things TARS cannot see; 0 asks none"),
    "insights.per_day": ("int", 2, "\"Worth knowing\" notes a day; 0 shows none"),
    "questions.ask_at": ("str", "16:00", "Time of day (HH:MM, owner's zone) from which the end-of-day questions are shown"),
    "questions.outside": ("str", "", "Where things happen that never get written down, in the owner's words"),
    "capture.start_date": ("str", "", "First day calendar-gap checks look at (ISO date); empty means the install date"),
    "sessions.excluded_projects": ("list", [], "Working directories whose sessions are never digested"),
    "staleness.fresh_days": ("int", 30, "Items active within this many days are fresh"),
    "staleness.aging_days": ("int", 60, "Items idle beyond fresh and up to this many days are aging"),
    "staleness.stale_days": ("int", 90, "Items idle up to this many days are stale; beyond is expired"),
    "sweep.light_reads": ("int", 5, "Maximum message bodies read in one light board run, within the sweep budget"),
    "board.review_limit": ("int", 7, "Items in the board's review of what needs the owner; the rest waits below it"),
    "board.auto_runs_per_day": ("int", 6, "Runs a schedule or the page may start in a day; Refresh by the owner is never limited"),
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
    "availability.work_days": ("list", ["mon", "tue", "wed", "thu", "fri"], "Days the owner normally works (away planning and weekly capacity)"),
    "handoffs.on_complete": ("enum:offer|continue|stop", "offer", "What a skill does at a checkpoint when the next step is known"),
}

TOP_LEVEL_KEYS = sorted({k.split(".")[0] for k in SCHEMA})


def system_timezone() -> str:
    from zoneinfo import ZoneInfo

    tz = os.environ.get("TZ", "").strip().lstrip(":")
    try:
        if tz and not tz.startswith("/"):
            ZoneInfo(tz)  # the clock follows TZ, so a short name such as UTC counts too
            return tz
    except (KeyError, ValueError, OSError):
        pass
    try:
        target = os.path.realpath("/etc/localtime")
        marker = "zoneinfo/"
        if marker in target:
            return target.split(marker, 1)[1]
    except OSError:
        pass
    offset = datetime.now().astimezone().strftime("%z")
    return f"UTC{offset[:3]}:{offset[3:]}" if offset else "UTC"


def owner_now(vault: Path) -> datetime:
    """The time where the owner is (the ``timezone`` setting), else this computer's."""
    from zoneinfo import ZoneInfo

    now = datetime.now().astimezone()
    try:
        return now.astimezone(ZoneInfo(str(get(vault, "timezone").get("value") or "")))
    except (KeyError, ValueError, OSError):
        return now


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


# --- writing -------------------------------------------------------------------
# write_setting edits one key in place: comments, key order and every other line
# of the file stay as the owner wrote them.

def _render_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = " ".join(str(value).splitlines())  # settings are one line each
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _render_value(value: Any, indent: int) -> tuple[str, list[str]]:
    """(inline text after ``key:``, block lines below it)."""
    pad = " " * indent
    if isinstance(value, dict):
        if not value:
            return " {}", []
        lines: list[str] = []
        for k, v in value.items():
            inline, block = _render_value(v, indent + 2)
            lines.append(f"{pad}{k}:{inline}")
            lines.extend(block)
        return "", lines
    if isinstance(value, list):
        if all(not isinstance(v, (dict, list)) for v in value):
            return " [" + ", ".join(_render_scalar(v) for v in value) + "]", []
        lines = []
        for item in value:
            if isinstance(item, dict) and item:
                first = True
                for k, v in item.items():
                    inline, block = _render_value(v, indent + 4)
                    lines.append(f"{pad}{'- ' if first else '  '}{k}:{inline}")
                    lines.extend(block)
                    first = False
            else:
                inline, block = _render_value(item, indent + 2)
                lines.append(f"{pad}-{inline if inline.strip() else ''}")
                lines.extend(block)
        return "", lines
    return " " + _render_scalar(value), []


def _block_end(lines: list[str], start: int, indent: int) -> int:
    """Index after the block owned by the key on line ``start``."""
    j = start + 1
    last = start
    while j < len(lines):
        raw = lines[j]
        if raw.strip() and not raw.strip().startswith("#"):
            if len(raw) - len(raw.lstrip(" ")) <= indent:
                break
            last = j
        j += 1
    return last + 1


def set_in_text(text: str, key: str, value: Any) -> str:
    import re

    lines = text.split("\n")
    parts = key.split(".")
    lo, hi, indent = 0, len(lines), 0
    for depth, part in enumerate(parts):
        pattern = re.compile(r"^" + " " * indent + re.escape(part) + r"\s*:(\s|$)")
        found = None
        i = lo
        while i < hi:
            raw = lines[i]
            if raw.strip() and not raw.strip().startswith("#"):
                cur = len(raw) - len(raw.lstrip(" "))
                if cur == indent and pattern.match(raw):
                    found = i
                    break
            i += 1
        if found is None:
            # Insert the rest of the path at the end of the enclosing block.
            nested: Any = value
            for missing in reversed(parts[depth + 1:]):
                nested = {missing: nested}
            inline, block = _render_value(nested, indent + 2)
            new = [" " * indent + f"{part}:{inline}"] + block
            insert_at = hi
            while insert_at > lo and not lines[insert_at - 1].strip():
                insert_at -= 1
            lines[insert_at:insert_at] = new
            return "\n".join(lines)
        end = _block_end(lines, found, indent)
        if depth == len(parts) - 1:
            inline, block = _render_value(value, indent + 2)
            comment = ""
            m = re.search(r"\s+#[^\"']*$", lines[found])
            if m and not block:
                comment = m.group(0)
            lines[found:end] = [" " * indent + f"{part}:{inline}{comment}"] + block
            return "\n".join(lines)
        # Descend: a flow or scalar value on the line is replaced by a block.
        head = lines[found]
        if not re.match(r"^\s*" + re.escape(part) + r"\s*:\s*(#.*)?$", head):
            lines[found:end] = [" " * indent + f"{part}:"]
            end = found + 1
        lo, hi = found + 1, end
        indent += 2
        # Use the block's real indent when it has children.
        for j in range(lo, hi):
            raw = lines[j]
            if raw.strip() and not raw.strip().startswith("#"):
                indent = len(raw) - len(raw.lstrip(" "))
                break
    return "\n".join(lines)


RAISED_REL = "_system/settings-raised.json"


def raised(vault: Path) -> dict[str, Any]:
    """Number settings left above their shipped default, with who raised them."""
    from . import state

    data = state.load(vault / RAISED_REL)
    return data if isinstance(data, dict) else {}


def _track_raise(vault: Path, key: str, value: Any, set_by: str) -> None:
    from . import state

    spec = SCHEMA.get(key)
    if not spec or spec[0] != "int" or isinstance(value, bool):
        return
    data = raised(vault)
    baseline = spec[1]
    if isinstance(value, int) and isinstance(baseline, int) and value > baseline:
        data[key] = {"value": value, "baseline": baseline, "set_by": set_by or "unknown", "set_at": state.now_iso()}
    else:
        data.pop(key, None)
    state.save(vault / RAISED_REL, data)


def write(vault: Path, key: str, value: Any, set_by: str = "") -> dict[str, Any]:
    """Validate and write one setting; returns the read-back result."""
    from . import _common, knowledge

    key = str(key or "").strip()
    if not key:
        return {"error": "missing 'key'"}
    if key not in SCHEMA and not key.startswith("extensions."):
        near = [k for k in SCHEMA if k.startswith(key + ".")]
        hint = f"; set one of {', '.join(near)}" if near else f"; known keys: {', '.join(sorted(SCHEMA))}"
        return {"error": f"unknown setting {key!r}{hint}"}
    problem = _type_error(key, value)
    if problem:
        return {"error": problem.replace("; using the default", "")}
    path = vault / SETTINGS_REL
    created = not path.is_file()
    text = path.read_text(encoding="utf-8") if not created else render_initial()
    new_text = set_in_text(text, key, value)
    if not new_text.endswith("\n"):
        new_text += "\n"
    check = _flatten(ext.parse_yaml_subset(new_text))
    got = check.get(key, {k[len(key) + 1:]: v for k, v in check.items() if k.startswith(key + ".")} or None)
    if got != value and not (isinstance(value, dict) and not value and got in ({}, None)):
        return {"error": f"could not write {key!r} without changing other settings; edit {SETTINGS_REL} by hand"}
    if not created:
        knowledge.backup_note(path, vault)
    path.parent.mkdir(parents=True, exist_ok=True)
    _common.write_note_text(path, new_text, backup=False)
    knowledge.log_change(vault, SETTINGS_REL, "write_setting", f"{key} set" + (" (file created)" if created else "")
                         + (f" by {set_by}" if set_by else ""), tier="confirmed")
    _track_raise(vault, key, value, set_by)
    return {"key": key, "value": value, "created": created}
