"""away_plan — Turn the owner's away periods into per-day facts for planning.

The ``availability`` capability is optional: an extension that knows when the
owner travels or is out (booking mail, calendar blocks) provides away periods.
Briefing, weekly review and task review pass them here and get deterministic
facts back, so every workspace reads them the same way. Nothing is
rescheduled: the result only flags and suggests.

Arguments:
  vault:   required.
  periods: required list of {kind, start, end, zone?, destination?, confidence?}.
           ``kind`` is free text (travel, out-of-office, leave); start/end are
           ISO dates, inclusive; ``zone`` is the IANA zone the owner will be in.
  start, end: optional ISO dates for the window (default: today and 6 days on).
  items:   optional list of {id, title?, due} (tasks, deadlines) to check.

Returns {status: ok, header, days: [{date, weekday, work_day, away, kind, zone,
zone_change, capacity, role}], due_while_away, prepare_by, catch_up_on,
timezone}. ``capacity`` is full, half (departure and return days) or none (away
on a work day, or not a work day); ``role`` is depart, away, return or home.
Work days come from the ``availability.work_days`` setting.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .. import _common, settings

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def away_plan(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    vault_p = _common.resolve_vault_path(vault)
    raw_periods = kwargs.get("periods")
    if not isinstance(raw_periods, list):
        return _common.error("'periods' must be a list of {kind, start, end, zone?, confidence?}")
    home = str(settings.get(vault_p, "timezone").get("value") or settings.system_timezone())
    work_days = {str(d).lower()[:3] for d in (settings.get(vault_p, "availability.work_days").get("value") or [])}
    periods, problems = [], []
    for n, p in enumerate(raw_periods):
        s, e = _day((p or {}).get("start")), _day((p or {}).get("end"))
        if not isinstance(p, dict) or not s or not e or e < s:
            problems.append(f"periods[{n}]: needs start and end ISO dates, end not before start")
            continue
        periods.append({**p, "_s": s, "_e": e})
    start = _day(kwargs.get("start")) or date.today()
    end = _day(kwargs.get("end")) or start + timedelta(days=6)
    if end < start:
        return _common.error("'end' is before 'start'")

    def period_on(d: date) -> dict[str, Any] | None:
        return next((p for p in periods if p["_s"] <= d <= p["_e"]), None)

    days = []
    previous_zone = home
    cur = start - timedelta(days=1)
    before = period_on(cur)
    if before and before.get("zone"):
        previous_zone = str(before["zone"])
    while cur < end:
        cur += timedelta(days=1)
        p = period_on(cur)
        work_day = WEEKDAYS[cur.weekday()] in work_days
        zone = str(p.get("zone") or home) if p else home
        role = "home"
        if p:
            role = "depart" if cur == p["_s"] else "return" if cur == p["_e"] else "away"
        if not work_day:
            capacity = "none"
        elif role in ("depart", "return"):
            capacity = "half"
        elif role == "away":
            capacity = "none"
        else:
            capacity = "full"
        days.append({
            "date": cur.isoformat(), "weekday": WEEKDAYS[cur.weekday()], "work_day": work_day,
            "away": bool(p), "kind": (p or {}).get("kind"), "confidence": (p or {}).get("confidence"),
            "zone": zone, "zone_change": zone != previous_zone, "capacity": capacity, "role": role,
        })
        previous_zone = zone

    due_while_away = []
    for item in kwargs.get("items") or []:
        d = _day((item or {}).get("due")) if isinstance(item, dict) else None
        p = period_on(d) if d else None
        if p:
            due_while_away.append({**item, "period": f"{p['_s'].isoformat()} to {p['_e'].isoformat()}",
                                   "suggestion": "flag for the owner: move, delegate or finish before leaving"})

    prepare_by, catch_up_on = [], []
    for p in periods:
        d = p["_s"] - timedelta(days=1)
        while WEEKDAYS[d.weekday()] not in work_days or period_on(d):
            d -= timedelta(days=1)
            if (p["_s"] - d).days > 14:
                break
        prepare_by.append({"period_start": p["_s"].isoformat(), "last_work_day_before": d.isoformat()})
        d = p["_e"] + timedelta(days=1)
        while WEEKDAYS[d.weekday()] not in work_days or period_on(d):
            d += timedelta(days=1)
            if (d - p["_e"]).days > 14:
                break
        catch_up_on.append({"period_end": p["_e"].isoformat(), "first_work_day_after": d.isoformat()})

    today = days[0] if days else None
    header = ""
    if today and today["away"]:
        p = period_on(start)
        where = f" in {p.get('destination')}" if p.get("destination") else ""
        header = (f"Away{where} ({p.get('kind') or 'away'}, {p['_s'].isoformat()} to {p['_e'].isoformat()}"
                  f"{', ' + str(p['confidence']) if p.get('confidence') else ''}); times below in {today['zone']}.")
    else:
        upcoming = sorted((p for p in periods if start < p["_s"] <= end), key=lambda p: p["_s"])
        if upcoming:
            p = upcoming[0]
            header = f"Away from {p['_s'].isoformat()} to {p['_e'].isoformat()} ({p.get('kind') or 'away'})."
    for p in periods:
        p.pop("_s", None)
        p.pop("_e", None)
    return _common.ok(header=header, days=days, due_while_away=due_while_away, prepare_by=prepare_by,
                      catch_up_on=catch_up_on, timezone=home, problems=problems)
