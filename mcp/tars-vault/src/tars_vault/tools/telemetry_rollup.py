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

When Claude's transcripts of scheduled runs are on this computer, the output
also has ``scheduled_runs``: ``jobs`` (runs, average minutes and tokens per job)
and ``runs`` (each run). Tokens are what the transcript records, never an
estimate: a run without them is counted in ``runs_without_tokens``, and without
any transcript the key is left out. The session markers in ``inbox/sessions/``
say where the transcripts are; only times and token counts are taken from them.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .. import _common, settings
from .lint_scan import run_script
from .session_digest import REMINDER, _events, _markers, _parse_time, _text_of, is_scheduled_run

JOB = re.compile(r"#\s*scheduled run:\s*([A-Za-z0-9_.-]+)", re.I)
KINDS = {"input": "input_tokens", "output": "output_tokens", "cache_read": "cache_read_input_tokens",
         "cache_write": "cache_creation_input_tokens"}
RUNS_LISTED = 50


def _usage(events: list[dict[str, Any]]) -> dict[str, int]:
    """Tokens by kind. One reply spans several lines with one id, so each id counts once."""
    replies: dict[str, dict[str, Any]] = {}
    for n, event in enumerate(events):
        message = event.get("message") if event.get("type") == "assistant" else None
        if isinstance(message, dict) and isinstance(message.get("usage"), dict):
            replies[str(message.get("id") or n)] = message["usage"]
    if not replies:
        return {}
    out = {name: sum(int(u.get(key) or 0) for u in replies.values()) for name, key in KINDS.items()}
    return {**out, "total": sum(out.values())}


def read_run(transcript: Path) -> dict[str, Any] | None:
    """{job, started_at, seconds, tokens?} of one scheduled run, or None."""
    if not transcript.is_file() or not is_scheduled_run(transcript):
        return None
    events, job = [], ""
    for event in _events(transcript):
        if event.get("type") == "user" and not event.get("isMeta") and not event.get("isSidechain"):
            text = REMINDER.sub("", _text_of((event.get("message") or {}).get("content"))).strip()
            if text and job:
                break  # the owner opened the run later and wrote in it
            if text:
                found = JOB.search(text)
                job = found.group(1) if found else "unnamed"
        events.append(event)
    times = [t for t in (_parse_time(str(e.get("timestamp") or "").replace("Z", "+00:00")) for e in events) if t]
    if not times:
        return None
    helpers = transcript.with_suffix("") / "subagents"
    for path in sorted(helpers.glob("*.jsonl")) if helpers.is_dir() else []:
        events += list(_events(path))
    run = {"job": job, "started_at": min(times).isoformat(timespec="seconds"), "seconds": int((max(times) - min(times)).total_seconds())}
    tokens = _usage(events)
    return {**run, "tokens": tokens} if tokens else run


def scheduled_runs(vault: Path, since: date, until: date) -> dict[str, Any]:
    zone, runs = settings.owner_now(vault).tzinfo, []
    for _path, marker in _markers(vault):
        started = _parse_time(marker.get("started_at"))
        if started and not since <= started.astimezone(zone).date() <= until:
            continue
        run = read_run(Path(str(marker.get("transcript_path") or "")).expanduser())
        if run and since <= datetime.fromisoformat(run["started_at"]).astimezone(zone).date() <= until:
            runs.append(run)
    if not runs:
        return {}
    jobs = []
    for name in sorted({r["job"] for r in runs}):
        mine = [r for r in runs if r["job"] == name]
        counted = [r["tokens"] for r in mine if r.get("tokens")]
        row: dict[str, Any] = {"job": name, "runs": len(mine), "average_minutes": round(sum(r["seconds"] for r in mine) / len(mine) / 60, 1)}
        if counted:
            row["tokens"] = {k: sum(t[k] for t in counted) for k in counted[0]}
            row["average_tokens"] = row["tokens"]["total"] // len(counted)
        if len(counted) < len(mine):
            row["runs_without_tokens"] = len(mine) - len(counted)
        jobs.append(row)
    return {"jobs": jobs, "runs": sorted(runs, key=lambda r: r["started_at"])[-RUNS_LISTED:]}


def _runs_text(found: dict[str, Any]) -> str:
    lines = ["  scheduled runs:"]
    for row in found["jobs"]:
        line = f"    {row['job']}: {row['runs']} run{'' if row['runs'] == 1 else 's'}, {row['average_minutes']} min on average"
        if row.get("tokens"):
            line += (f", {row['tokens']['total']:,} tokens ({row['average_tokens']:,} a run; "
                     f"{row['tokens']['cache_read']:,} read from cache)")
        if row.get("runs_without_tokens"):
            line += f", no token record for {row['runs_without_tokens']}"
        lines.append(line)
    return "\n".join(lines)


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
    output = result["output"]
    until = date.fromisoformat(str(kwargs["until"])) if kwargs.get("until") else settings.owner_now(vault_p).date()
    since = date.fromisoformat(str(kwargs["since"])) if kwargs.get("since") else until - timedelta(days=max(1, days) - 1)
    found = scheduled_runs(vault_p, since, until)
    if found and isinstance(output, dict):
        output["scheduled_runs"] = found
    elif found and isinstance(output, str):
        output = output.rstrip() + "\n" + _runs_text(found)
    return _common.ok(format=fmt, output=output)
