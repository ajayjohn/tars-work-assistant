"""scheduled_jobs — One source of truth for scheduled TARS runs.

Jobs and times live only in the ``schedule`` setting (``_system/settings.yaml``).
Each entry is a cron string, or ``{cron, run}`` for a custom job. Known jobs:

  sweep               /tars:maintain sweep
  briefing-prepare    /tars:briefing prepare
  weekly-prepare      /tars:briefing weekly prepare
  weekly-maintenance  /tars:maintain weekly (runs the lint check too)
  lint                /tars:lint
  board-refresh       /tars:board refresh (sweep, briefing and the board in one run;
                      give it several times: the first of the day is the
                      morning run, later ones are light updates)

``board-refresh`` and ``weekly-maintenance`` are the default pair for an owner
with a board. ``plan`` also returns ``overlaps`` (jobs the pair already covers)
and ``suggested``: what to add, change and remove, the resulting ``schedule``
value and a ready ``offer`` for the owner queue. Nothing here changes the
schedule: the skill writes ``suggested.schedule`` only after the owner's yes.

Times: crons in the ``schedule`` setting are in the owner's ``timezone``
setting. Host schedulers run crons in the computer's own zone, so ``plan``
converts each cron into the scheduler's zone (``scheduler_timezone``, default:
the computer's zone) and returns both, with a one-line ``title_note`` for the
job's title. Offsets change with daylight saving, so a converted cron carries
``valid_until``; after that date ``plan`` lists the job under ``update`` again.
A schedule that cannot be expressed in the other zone (a day-of-month job that
crosses midnight, or times that cross midnight differently) is reported in
``problems`` and left out of ``register``/``update``.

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
import re
from datetime import date, datetime, timedelta, timezone as dt_timezone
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
    "board-refresh": "/tars:board refresh",
}


WEEKLY_CRON = "0 18 * * 0"
WITHOUT_BOARD = {"briefing-prepare": "0 8 * * 1-5", "weekly-prepare": "0 7 * * 1", "weekly-maintenance": WEEKLY_CRON}
LATER_HOURS = ((11, 13, 12), (14, 16, 15))  # (from, to, hour to add when nothing runs between)
DAY_NAMES = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
# command -> the job of the pair that does the same work
COVERED = {"/tars:maintain sweep": "board-refresh", "/tars:briefing prepare": "board-refresh",
           "/tars:briefing daily prepare": "board-refresh", "/tars:briefing weekly prepare": "board-refresh",
           "/tars:lint": "weekly-maintenance"}
COVER_WHY = {"sweep": "each board run already reads your sources",
             "daily": "the morning board run already prepares the day",
             "weekly": "the first board run of the week already prepares the week",
             "lint": "the weekly job now includes the health check"}


def _template() -> str:
    try:
        return PROMPT_TEMPLATE.read_text(encoding="utf-8")
    except OSError:
        return ("# Scheduled run: {{job}}\n\nUnattended TARS run. Run the extension pre-flight first "
                "(resolve_extension, then read_extension for every id in load). Run `{{command}}` in its "
                "unattended variant. Do not ask questions. Stage every open question and held item with proposals(action=stage, "
                "kind=question or confirm). End with status, assumptions and one line: N added to your queue.\n")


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


# --- time zones ------------------------------------------------------------------

def _zone(name: str):
    from zoneinfo import ZoneInfo

    return ZoneInfo(name)


def _offset_minutes(zone, day: date) -> int:
    """UTC offset of ``zone`` at noon UTC on ``day``, in minutes."""
    instant = datetime(day.year, day.month, day.day, 12, tzinfo=dt_timezone.utc)
    return int(instant.astimezone(zone).utcoffset().total_seconds() // 60)


def _expand(field: str, lo: int, hi: int) -> list[int] | None:
    values: set[int] = set()
    for part in field.split(","):
        step = 1
        if "/" in part:
            part, step_s = part.split("/", 1)
            if not step_s.isdigit() or int(step_s) < 1:
                return None
            step = int(step_s)
        if part == "*":
            start, end = lo, hi
        elif "-" in part:
            a, b = part.split("-", 1)
            if not (a.isdigit() and b.isdigit()):
                return None
            start, end = int(a), int(b)
        elif part.isdigit():
            start = end = int(part)
            if "/" in field:
                end = hi
        else:
            return None
        if start < lo or end > hi or start > end:
            return None
        values.update(range(start, end + 1, step))
    return sorted(values)


def _compress(values: list[int], lo: int, hi: int) -> str:
    values = sorted(set(values))
    if values == list(range(lo, hi + 1)):
        return "*"
    out, run = [], [values[0]]
    for v in values[1:]:
        if v == run[-1] + 1:
            run.append(v)
            continue
        out.append(str(run[0]) if len(run) == 1 else f"{run[0]}-{run[-1]}")
        run = [v]
    out.append(str(run[0]) if len(run) == 1 else f"{run[0]}-{run[-1]}")
    return ",".join(out)


def convert_cron(cron: str, from_tz: str, to_tz: str, today: date | None = None) -> dict[str, Any]:
    """Express a cron written in ``from_tz`` in ``to_tz`` as of ``today``.

    Returns {cron, shift_minutes, valid_until} or {problem}. ``valid_until`` is
    the first date the offset between the zones changes (daylight saving), when
    that happens within a year.
    """
    today = today or date.today()
    if from_tz == to_tz:
        return {"cron": cron, "shift_minutes": 0, "valid_until": None}
    try:
        src, dst = _zone(from_tz), _zone(to_tz)
    except Exception:
        return {"problem": f"unknown time zone {from_tz!r} or {to_tz!r}; use IANA names such as Europe/London"}
    delta = _offset_minutes(dst, today) - _offset_minutes(src, today)
    valid_until = None
    for n in range(1, 400):
        day = today + timedelta(days=n)
        if _offset_minutes(dst, day) - _offset_minutes(src, day) != delta:
            valid_until = day.isoformat()
            break
    fields = cron.split()
    if delta == 0:
        return {"cron": cron, "shift_minutes": 0, "valid_until": valid_until}
    minute, hour, dom, month, dow = fields
    minutes, hours = _expand(minute, 0, 59), _expand(hour, 0, 23)
    if minutes is None or hours is None:
        return {"problem": f"cannot convert {cron!r}: unsupported minute or hour field"}
    pairs, shifts = set(), set()
    for h in hours:
        for m in minutes:
            total = h * 60 + m + delta
            shifts.add(total // 1440)
            total %= 1440
            pairs.add((total // 60, total % 60))
    if len(shifts) > 1:
        return {"problem": f"{cron!r} has times on both sides of midnight in {to_tz}; split it into two jobs"}
    new_hours = sorted({p[0] for p in pairs})
    new_minutes = sorted({p[1] for p in pairs})
    if len(pairs) != len(new_hours) * len(new_minutes):
        return {"problem": f"{cron!r} cannot be written as one cron in {to_tz}; split it into one job per time"}
    shift = shifts.pop()
    new_dow = dow
    if shift:
        if dom != "*" or month != "*":
            return {"problem": f"{cron!r} names days of the month and crosses midnight in {to_tz}; set it in that zone"}
        if dow != "*":
            days = _expand(dow.replace("7", "0") if dow == "7" else dow, 0, 7)
            if days is None:
                return {"problem": f"cannot convert {cron!r}: unsupported day-of-week field"}
            days = sorted({(d % 7 + shift) % 7 for d in days})
            new_dow = _compress(days, 0, 6)
    converted = " ".join([_compress(new_minutes, 0, 59), _compress(new_hours, 0, 23), dom, month, new_dow])
    return {"cron": converted, "shift_minutes": delta, "valid_until": valid_until}


def _describe(cron: str) -> str:
    parts = cron.split()
    if len(parts) == 5 and parts[0].isdigit() and parts[1].isdigit():
        return f"{int(parts[1]):02d}:{int(parts[0]):02d}"
    return cron


def _with_zones(vault: Path, jobs: list[dict[str, Any]], scheduler_tz: str | None,
                problems: list[str], today: date | None = None) -> list[dict[str, Any]]:
    owner_tz = str(settings.get(vault, "timezone").get("value") or settings.system_timezone())
    target_tz = scheduler_tz or settings.system_timezone()
    out = []
    for job in jobs:
        conv = convert_cron(job["cron"], owner_tz, target_tz, today)
        job = {**job, "timezone": owner_tz, "scheduler_timezone": target_tz}
        if "problem" in conv:
            problems.append(f"schedule.{job['job']}: {conv['problem']}")
            job.update(scheduler_cron=None, title_note=f"not scheduled: {conv['problem']}")
        else:
            job.update(scheduler_cron=conv["cron"], valid_until=conv["valid_until"])
            if conv["shift_minutes"]:
                note = (f"{_describe(job['cron'])} {owner_tz} = {_describe(conv['cron'])} {target_tz} "
                        f"(the scheduler runs in {target_tz})")
                if conv["valid_until"]:
                    note += f"; times shift on {conv['valid_until']}, TARS updates the job then"
            else:
                note = f"times in {owner_tz}"
            job["title_note"] = note
        out.append(job)
    return out


def _plan(vault: Path, scheduler_tz: str | None = None, today: date | None = None) -> dict[str, Any]:
    jobs, problems = jobs_from_settings(vault)
    jobs = _with_zones(vault, jobs, scheduler_tz, problems, today)
    registered = state.load(vault / STATE_REL).get("jobs", {})
    wanted = {j["job"] for j in jobs}
    ready = [j for j in jobs if j["scheduler_cron"]]
    register = [j for j in ready if j["job"] not in registered]
    update = [j for j in ready if j["job"] in registered and (
        registered[j["job"]].get("cron") != j["scheduler_cron"]
        or registered[j["job"]].get("prompt_hash") != j["prompt_hash"])]
    remove = [{"job": k, **v} for k, v in registered.items() if k not in wanted]
    return _common.ok(jobs=jobs, register=register, update=update, remove=remove, problems=problems,
                      **suggest(vault, jobs, problems),
                      source="schedule setting in _system/settings.yaml",
                      register_with="scheduler_cron (the cron in the scheduler's zone)")


# --- the default pair, and what it makes unnecessary ------------------------------

def _times(cron: str) -> tuple[list[int], list[int], set[int]] | None:
    """(minutes, hours, weekdays with Sunday 0), or None for a cron the plan leaves alone."""
    minute, hour, dom, month, dow = cron.split()
    minutes, hours, days = _expand(minute, 0, 59), _expand(hour, 0, 23), _expand(dow, 0, 7)
    if minutes is None or hours is None or days is None or (dom, month) != ("*", "*"):
        return None
    return minutes, hours, {d % 7 for d in days}


def _plain(cron: str) -> str:
    """A cron in words: "07:30, 12:30 and 15:30, Monday to Friday"."""
    found = _times(cron)
    if not found:
        return cron
    minutes, hours, days = found
    clock = [f"{h:02d}:{m:02d}" for h in hours for m in minutes]
    when = f"{len(clock)} times between {clock[0]} and {clock[-1]}" if len(clock) > 4 else _join(clock)
    if len(days) == 7:
        return f"{when}, every day"
    if days == {1, 2, 3, 4, 5}:
        return f"{when}, Monday to Friday"
    return f"{when}, {_days(days)}"


def _join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}" if words else ""


def _days(days: set[int]) -> str:
    return _join([DAY_NAMES[d] for d in sorted(days, key=lambda d: d or 7)])


def _covers(command: str) -> list[str]:
    """The kinds of work in a command, when the pair does all of them; else []."""
    parts = re.findall(r"/tars:[a-z]+(?: (?:sweep|daily|weekly|prepare)\b)*", command)
    rest = command
    for part in parts:
        rest = rest.replace(part, " ", 1)
    if not parts or any(p not in COVERED for p in parts) or re.sub(r"\b(?:then|and)\b|[,;.\s]", "", rest):
        return []
    return ["lint" if "lint" in p else "sweep" if "sweep" in p else "weekly" if "weekly" in p else "daily" for p in parts]


def _has_board(vault: Path) -> bool:
    data = state.load(vault / "_system" / "board.json")
    return isinstance(data, dict) and bool((data.get("page") or {}).get("slug"))


def _board_cron(vault: Path, jobs: list[dict[str, Any]]) -> str:
    """Morning, midday and mid-afternoon on work days, starting when the owner's briefing starts now."""
    names = [str(d).lower()[:3] for d in settings.get(vault, "availability.work_days").get("value") or []]
    days = [n for n, name in enumerate(DAY_NAMES) if name.lower()[:3] in names] or [1, 2, 3, 4, 5]
    hour, minute = 7, 30
    for job in jobs:
        found = _times(job["cron"])
        if "daily" in _covers(job["command"]) and found and found[1][0] < 11:
            hour, minute = found[1][0], found[0][0]
            break
    return f"{minute} {hour},12,15 * * {_compress(days, 0, 6)}"


def _more_times(cron: str) -> str:
    """The same cron with a midday and a mid-afternoon run, or unchanged when it has them."""
    found = _times(cron)
    if not found or len(found[0]) != 1:
        return cron
    hours = found[1] + [add for lo, hi, add in LATER_HOURS if not any(lo <= h <= hi for h in found[1])]
    fields = cron.split()
    return cron if len(hours) == len(found[1]) else " ".join([fields[0], ",".join(map(str, sorted(hours))), *fields[2:]])


def suggest(vault: Path, jobs: list[dict[str, Any]], problems: list[str] | None = None) -> dict[str, Any]:
    """{overlaps, suggested}. Reads only: the owner decides, and the skill writes."""
    by_name, board = {j["job"]: j for j in jobs}, _has_board(vault)
    add, change, remove, overlaps = [], [], [], []

    def wanted(name: str, cron: str, why: str) -> None:
        add.append({"job": name, "cron": cron, "when": _plain(cron), "command": KNOWN[name], "why": why})

    main = next((j for j in jobs if j["command"] == KNOWN["board-refresh"]), None)
    weekly = next((j for j in jobs if j["command"] == KNOWN["weekly-maintenance"]), None)
    if board:
        cron = _more_times(main["cron"]) if main else _board_cron(vault, jobs)
        if not main:
            wanted("board-refresh", cron, "the first run of the day prepares it; later ones only pick up what is new")
        elif cron != main["cron"]:
            change.append({"job": main["job"], "from": main["cron"], "to": cron, "when": _plain(cron),
                           "why": "later runs of the day are light: they stop when nothing is new"})
    elif not jobs:
        for name in ("briefing-prepare", "weekly-prepare"):
            wanted(name, WITHOUT_BOARD[name], "you have no board yet, so the briefing is prepared on its own")
    if not weekly and (board or not jobs or any("lint" in _covers(j["command"]) for j in jobs)):
        wanted("weekly-maintenance", WEEKLY_CRON, "weekly upkeep, with the health check in the same run")
    for job in jobs:
        kinds = _covers(job["command"])
        if job in (main, weekly) or not kinds or (not board and set(kinds) != {"lint"}):
            continue  # without a board nothing replaces the sweep and the briefing
        by = sorted({"weekly-maintenance" if k == "lint" else "board-refresh" for k in kinds})
        row = {"job": job["job"], "cron": job["cron"], "when": _plain(job["cron"]), "covered_by": by,
               "why": _join([COVER_WHY[k] for k in dict.fromkeys(kinds)])}
        mine, pair = _times(job["cron"]), _times(cron) if board else None
        if mine and pair and "board-refresh" in by:
            lost = [f"it also runs on {_days(mine[2] - pair[2])}, when the board job does not"] if mine[2] - pair[2] else []
            often, then = len(mine[0]) * len(mine[1]), len(pair[0]) * len(pair[1])
            if often > then:
                lost.append(f"it runs {often} times a day now, the board job {then}")
            if lost:
                row["lost"] = "; ".join(lost)
        overlaps.append(row)
        remove.append(row)
    result = dict(settings.get(vault, "schedule").get("value") or {})
    for row in remove:
        result.pop(row["job"], None)
    for row in change:
        old = result.get(row["job"])
        result[row["job"]] = {**old, "cron": row["to"]} if isinstance(old, dict) else row["to"]
    for row in add:
        result[row["job"]] = row["cron"]
    needed = bool(add or change or remove)
    said = [f"Add {r['job']}: {r['when']} ({r['why']})." for r in add]
    said += [f"Change {r['job']} to {r['when']} ({r['why']})." for r in change]
    said += [f"Remove {r['job']}: {r['why']}{'; ' + r['lost'] if r.get('lost') else ''}." for r in remove]
    out: dict[str, Any] = {"needed": needed, "add": add, "change": change, "remove": remove, "schedule": result,
                           "summary": " ".join(said) or "Your schedule already fits. Nothing to change.",
                           "needs_yes": needed}
    if needed and jobs:
        # A fixed source: once answered, the queue refuses the same offer from a later run.
        out["offer"] = {"kind": "question", "title": "Change your scheduled TARS runs to the simpler set?",
                        "context": "\n".join(f"- {line}" for line in said), "source": "your schedule setting",
                        "source_item": "schedule-pair", "options": ["Yes, change them", "Keep my schedule"],
                        "recommended": "Yes, change them", "skill": "welcome",
                        "on_answer": "On yes, write the suggested schedule and register it. On no, leave every job as it is"}
    if problems and jobs:
        out["note"] = "entries listed under problems are kept as they are"
    return {"overlaps": overlaps, "suggested": out}


def _record(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    job = str(kwargs.get("job") or "")
    if not job:
        return _common.error("missing 'job'")
    data = state.load(vault / STATE_REL)
    data.setdefault("jobs", {})
    if kwargs.get("remove"):
        data["jobs"].pop(job, None)
    else:
        jobs, problems = jobs_from_settings(vault)
        jobs = _with_zones(vault, jobs, kwargs.get("scheduler_timezone"), problems)
        match = next((j for j in jobs if j["job"] == job), None)
        if not match:
            return _common.error(f"{job} is not in the schedule setting")
        if not match["scheduler_cron"]:
            return _common.error(match["title_note"])
        data["jobs"][job] = {
            "scheduler": str(kwargs.get("scheduler") or ""), "id": str(kwargs.get("id") or ""),
            "cron": match["scheduler_cron"], "owner_cron": match["cron"], "timezone": match["timezone"],
            "scheduler_timezone": match["scheduler_timezone"], "valid_until": match.get("valid_until"),
            "prompt_hash": match["prompt_hash"], "registered_at": state.now_iso(),
        }
    state.save(vault / STATE_REL, data)
    return _common.ok(job=job, removed=bool(kwargs.get("remove")))


def pending(vault: Path) -> dict[str, int]:
    """What the scheduler does not know yet: ``new`` jobs, ``changed`` ones (time or
    stored prompt) and ``removed`` ones that still run (SessionStart)."""
    jobs, problems = jobs_from_settings(vault)
    jobs = [j for j in _with_zones(vault, jobs, None, problems) if j["scheduler_cron"]]
    registered = state.load(vault / STATE_REL).get("jobs", {})
    known = [j for j in jobs if j["job"] in registered]
    wanted = set(settings.get(vault, "schedule").get("value") or {})
    return {"new": len(jobs) - len(known),
            "changed": sum(1 for j in known if registered[j["job"]].get("prompt_hash") != j["prompt_hash"]
                           or registered[j["job"]].get("cron") != j["scheduler_cron"]),
            "removed": sum(1 for name in registered if name not in wanted)}


def pending_count(vault: Path) -> int:
    return sum(pending(vault).values())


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
        return _plan(vault_p, kwargs.get("scheduler_timezone") or None)
    if action == "record":
        return _record(vault_p, kwargs)
    return _common.error("action must be plan or record")
