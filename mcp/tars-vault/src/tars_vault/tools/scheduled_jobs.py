"""scheduled_jobs — One source of truth for scheduled TARS runs.

Jobs and times live only in the ``schedule`` setting (``_system/settings.yaml``).
Each entry is a cron string, or ``{cron, run}`` for a custom job. Known jobs:

  sweep               /tars:maintain sweep
  briefing-prepare    /tars:briefing prepare
  weekly-prepare      /tars:briefing weekly prepare
  weekly-maintenance  /tars:maintain weekly
  lint                /tars:lint

Actions:
  plan    -> every job with its cron, a stable name and the generated prompt
             (from ``templates/scheduled-run-prompt.md``, which carries the
             extension pre-flight), plus what to register, update or remove
             compared with ``_system/schedule-state.json``.
  record  {job, scheduler, id?, cron, remove?} -> remember a registration (or
             its removal) after the scheduler call succeeded.

The skill registers through the provider that ``resolve_capability("scheduler")``
returns. There is no expiry or re-registration timer.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .. import _common, settings, state

STATE_REL = "_system/schedule-state.json"
PLUGIN_ROOT = Path(__file__).resolve().parents[5]
PROMPT_TEMPLATE = PLUGIN_ROOT / "templates" / "scheduled-run-prompt.md"
KNOWN = {
    "sweep": "/tars:maintain sweep",
    "briefing-prepare": "/tars:briefing prepare",
    "weekly-prepare": "/tars:briefing weekly prepare",
    "weekly-maintenance": "/tars:maintain weekly",
    "lint": "/tars:lint",
}


def _template() -> str:
    try:
        return PROMPT_TEMPLATE.read_text(encoding="utf-8")
    except OSError:
        return ("# Scheduled run: {{job}}\n\nUnattended TARS run. Run the extension pre-flight first "
                "(resolve_extension, then read_extension for every id in load). Run `{{command}}` in its "
                "unattended variant. Do not ask questions. End with status, assumptions and open questions.\n")


def jobs_from_settings(vault: Path) -> tuple[list[dict[str, Any]], list[str]]:
    raw = settings.get(vault, "schedule").get("value") or {}
    jobs, problems = [], []
    template = _template()
    for name, spec in (raw.items() if isinstance(raw, dict) else []):
        cron, command = None, KNOWN.get(str(name))
        if isinstance(spec, str):
            cron = spec.strip()
        elif isinstance(spec, dict):
            cron = str(spec.get("cron") or "").strip()
            command = str(spec.get("run") or command or "").strip() or None
        if not cron or len(cron.split()) != 5:
            problems.append(f"schedule.{name}: needs a five-field cron string")
            continue
        if not command:
            problems.append(f"schedule.{name}: unknown job; give it a 'run' command")
            continue
        prompt = template.replace("{{job}}", str(name)).replace("{{command}}", command)
        jobs.append({
            "job": str(name), "name": f"tars-{name}", "cron": cron, "command": command, "prompt": prompt,
            "prompt_hash": hashlib.sha1(prompt.encode()).hexdigest()[:10],
        })
    return jobs, problems


def _plan(vault: Path) -> dict[str, Any]:
    jobs, problems = jobs_from_settings(vault)
    registered = state.load(vault / STATE_REL).get("jobs", {})
    wanted = {j["job"] for j in jobs}
    register = [j for j in jobs if j["job"] not in registered]
    update = [j for j in jobs if j["job"] in registered and (
        registered[j["job"]].get("cron") != j["cron"] or registered[j["job"]].get("prompt_hash") != j["prompt_hash"])]
    remove = [{"job": k, **v} for k, v in registered.items() if k not in wanted]
    return _common.ok(jobs=jobs, register=register, update=update, remove=remove, problems=problems,
                      source="schedule setting in _system/settings.yaml")


def _record(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    job = str(kwargs.get("job") or "")
    if not job:
        return _common.error("missing 'job'")
    data = state.load(vault / STATE_REL)
    data.setdefault("jobs", {})
    if kwargs.get("remove"):
        data["jobs"].pop(job, None)
    else:
        jobs, _ = jobs_from_settings(vault)
        match = next((j for j in jobs if j["job"] == job), None)
        if not match:
            return _common.error(f"{job} is not in the schedule setting")
        data["jobs"][job] = {
            "scheduler": str(kwargs.get("scheduler") or ""), "id": str(kwargs.get("id") or ""),
            "cron": match["cron"], "prompt_hash": match["prompt_hash"], "registered_at": state.now_iso(),
        }
    state.save(vault / STATE_REL, data)
    return _common.ok(job=job, removed=bool(kwargs.get("remove")))


def pending_count(vault: Path) -> int:
    """Jobs in settings that are not registered or are out of date (SessionStart)."""
    jobs, _ = jobs_from_settings(vault)
    registered = state.load(vault / STATE_REL).get("jobs", {})
    return sum(1 for j in jobs if j["job"] not in registered
               or registered[j["job"]].get("prompt_hash") != j["prompt_hash"]
               or registered[j["job"]].get("cron") != j["cron"])


def scheduled_jobs(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    action = str(kwargs.get("action") or "plan")
    if action == "plan":
        return _plan(vault_p)
    if action == "record":
        return _record(vault_p, kwargs)
    return _common.error("action must be plan or record")
