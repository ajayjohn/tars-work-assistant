"""Runs behind the day board: which kind of run this is, and whether it has work.

``board(action="begin")`` and ``board(action="decide")`` live here. A run asks
``begin`` once for everything the workspace knows, lists its sources, and hands
the listings to ``decide``. When nothing is new the run ends there, before any
message is read or any text is written.

Listings are remembered only when the run ends (``finish``), so a run that stops
halfway leaves its items new for the next one.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .. import _common, settings, state
from . import board_review as review

FULL_STEPS = ["Applying your taps", "Checking your calendar", "Reading mail and messages",
              "Closing what is finished", "Writing briefs and drafts"]
MODES = {
    "morning": FULL_STEPS,
    "rebuild": FULL_STEPS,
    "light": ["Applying your taps", "Checking what is new", "Writing what changed"],
    "taps": ["Applying your taps", "Updating your board"],
    "check": ["Checking this item", "Updating your board"],
}
SOURCE_MODES = {"morning", "light", "rebuild"}  # these list the owner's sources
EVERY_ITEM = {"morning", "rebuild"}             # these look at each open item again
RUN_TTL_MINUTES = 30
RUNS_KEPT, LISTED_KEPT = 60, 2000


def fingerprint(value: Any) -> str:
    if value in (None, "", [], {}):
        return ""
    return hashlib.sha1(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:12]


def steps(data: dict[str, Any]) -> list[str]:
    return MODES.get(str((data.get("refresh") or {}).get("mode")), FULL_STEPS)


def _when(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _today_runs(data: dict[str, Any]) -> list[dict[str, Any]]:
    today = date.today().isoformat()
    return [r for r in data["runs"] if str(r.get("started_at"))[:10] == today]


def auto_view(vault: Path, data: dict[str, Any]) -> dict[str, Any]:
    """What the page needs to decide whether it may start a run by itself."""
    limit = int(settings.get(vault, "board.auto_runs_per_day").get("value") or 0)
    used = sum(1 for r in _today_runs(data) if r.get("auto"))
    good = [r for r in data["runs"] if r.get("state") in ("done", "partial") and r.get("mode") in SOURCE_MODES]
    took = {}
    for mode in ("morning", "light"):
        times = sorted(r["seconds"] for r in good[-20:] if r.get("mode") == mode and r.get("seconds"))
        if times:
            took[mode] = times[len(times) // 2]
    from .board import _runs_ahead

    # Runs still to come today keep their place: questions wait for them, catch-ups for both.
    left = sum(1 for t in _runs_ahead(vault) if t[:10] == date.today().isoformat())
    return {"day": date.today().isoformat(), "limit": limit, "used": used, "scheduled": left, "away": away_today(data), "took": took,
            "last_ok": good[-1].get("finished_at", "") if good else ""}


def opening_hours(data: dict[str, Any], opened: Any, planned: list[int]) -> dict[str, Any] | None:
    """After two weeks, offer once to run just before the owner usually looks."""
    seen = [str(o)[:13] for o in opened if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d.*", str(o))] if isinstance(opened, list) else []
    if seen:
        data["opened"] = sorted(set(data["opened"]) | set(seen))[-200:]
    days: dict[str, list[int]] = {}
    for stamp in data["opened"]:
        days.setdefault(stamp[:10], []).append(int(stamp[11:13]))
    if data["offered"].get("times") or not planned or len(days) < 8 or \
            (date.fromisoformat(max(days)) - date.fromisoformat(min(days))).days < 14:
        return None
    firsts = sorted(min(h) for h in days.values())
    first = firsts[len(firsts) // 2]
    again = sorted(h for hours in days.values() for h in hours if h >= first + 3)
    usual = [first] + ([again[len(again) // 2]] if len(again) >= len(days) // 2 else [])
    if all(any(0 <= u - p <= 1 for p in planned) for u in usual):
        return None  # already well placed
    data["offered"]["times"] = date.today().isoformat()
    opens, better = [f"{h:02d}:00" for h in usual], [f"{max(0, h - 1):02d}:40" for h in usual]
    return {"kind": "question", "title": "Run TARS just before you usually open the board?", "source": "when you open the board",
            "source_item": "board-times", "skill": "welcome", "options": ["Yes, change the times", "Keep them"],
            "context": f"You usually open it around {' and '.join(opens)}. The runs start in the hours {', '.join(str(h) for h in planned)}.",
            "recommended": "Yes, change the times",
            "on_answer": f"On yes, move the board-refresh times to {' and '.join(better)} and register the job again"}


def _offers(vault: Path, data: dict[str, Any], opened: Any) -> list[str]:
    """Put a better schedule to the owner once, as an ordinary question."""
    from . import board as page
    from .proposals import _run as queue
    from .scheduled_jobs import _plan

    rows = [opening_hours(data, opened, page._run_hours(vault))]
    if not data["offered"].get("schedule") and (data.get("page") or {}).get("slug"):
        offer = (_plan(vault).get("suggested") or {}).get("offer")
        if offer:
            data["offered"]["schedule"] = date.today().isoformat()
            rows.append(offer)
    return [i for row in rows if row for i in queue(vault, {"action": "stage", "items": [row], "source_item": row["source_item"]}).get("staged") or []]


def away_today(data: dict[str, Any]) -> bool:
    today = date.today().isoformat()
    return any(str(p.get("start"))[:10] <= today <= str(p.get("end"))[:10] for p in data["away"])


def is_running(data: dict[str, Any]) -> bool:
    current = data.get("refresh") or {}
    heard = _when(current.get("updated_at"))
    return current.get("state") == "running" and heard is not None and \
        datetime.now().astimezone() - heard < timedelta(minutes=RUN_TTL_MINUTES)


def _pick_mode(data: dict[str, Any]) -> str:
    done = [r for r in _today_runs(data) if r.get("mode") in EVERY_ITEM and r.get("state") in ("done", "partial")]
    return "light" if done else "morning"


def _extensions(vault: Path) -> list[str]:
    from .resolve_extension import resolve_extension

    ids: list[str] = []
    for skill in ("board", "maintain", "briefing"):
        found = resolve_extension(vault=str(vault), skill=skill)
        ids += [i for i in found.get("load") or [] if i not in ids]
    return ids


def begin(vault: Path, data: dict[str, Any], kwargs: dict[str, Any]) -> dict[str, Any]:
    from . import board as page
    from .sweep_state import sweep_state

    mode, auto, item, ask = str(kwargs.get("mode") or ""), kwargs.get("auto") is True, "", kwargs.get("request")
    from_page = False
    if isinstance(ask, dict):  # the page's refresh/request document, as read
        asked = _when(str(ask.get("at") or "").replace("Z", "+00:00"))
        last = data.get("refresh") or {}
        fresh = asked is not None and asked.tzinfo is not None and ask.get("id") and str(ask["id"]) != last.get("request") \
            and datetime.now().astimezone() - asked < timedelta(hours=12)
        from_page = bool(fresh and ask.get("auto") is True)
        if fresh:
            mode = mode or (str(ask.get("mode") or "") if ask.get("mode") in MODES else "")
            item, auto = str(ask.get("item") or ""), ask.get("auto") is True
            kwargs = {**kwargs, "again": kwargs.get("again") is True or ask.get("again") is True}
        kwargs = {**kwargs, "request": str(ask.get("id") or "") if fresh else ""}
    if mode and mode not in MODES:
        return _common.error(f"mode must be one of {', '.join(MODES)}")
    mode = mode or _pick_mode(data)
    view = auto_view(vault, data)
    stop = ""
    if is_running(data) and kwargs.get("again") is not True:
        stop = "running"
    elif auto and away_today(data):
        stop = "away"
    elif auto and view["limit"] - view["used"] < 1 + (view["scheduled"] if from_page else 0) + (from_page and mode in SOURCE_MODES):
        stop = "daily_limit"  # scheduled runs come first, then the owner's questions, then catching up
    if stop:
        return _common.ok(started=False, reason=stop, mode=mode, auto=view,
                          next="end the run here: write nothing and read no source")
    started = page._refresh(vault, data, {"state": "start", "request": kwargs.get("request"), "mode": mode, "auto": auto})
    data["listing"] = {}
    items = page._collect(vault, data)
    prepared = data["prepared"].get("items") or {}
    out: dict[str, Any] = {
        "mode": mode, "steps": MODES[mode], "files": started["files"], "refresh": started["refresh"], "auto": view,
        "today": date.today().isoformat(), "routes": data["routes"],
        "slug": (data.get("page") or {}).get("slug", ""), "extensions": _extensions(vault),
        "open": [{"id": i["id"], "title": i["title"], "kind": i["kind"], "who": i["who"], "due": i["due"],
                  **({"key": i["key"]} if i.get("key") else {}),
                  **({"print": prepared[i["key"]]["print"]} if (prepared.get(i.get("key")) or {}).get("print") else {})}
                 for i in items.values()]}
    if mode in SOURCE_MODES:
        out["offered"] = _offers(vault, data, kwargs.get("opened"))
    if mode == "check":
        wanted = data["alias"].get(item, item)
        out["item"] = next((i for i in items.values() if wanted == i["id"] or wanted in i.get("names", ())), None)
        if out["item"]:
            out["item"] = {k: sorted(v) if isinstance(v, set) else v for k, v in out["item"].items()}
    if mode in SOURCE_MODES:
        found = settings.get(vault).get("value") or {}
        out["settings"] = {k: found.get(k) for k in ("timezone", "user.name", "org.manager", "org.internal_domains",
                                                     "people.one_on_one", "availability.work_days", "sweep.light_reads")}
        out["sweep"] = {k: v for k, v in sweep_state(vault=str(vault), action="start", mode="unattended",
                                                     sources=kwargs.get("sources") or []).items() if k != "status"}
        out["next"] = "apply the taps, list each source without opening anything, then board(action=decide, listings)"
    else:
        out["next"] = "apply the taps and work through the routes, then build"
    page._save(vault, data)
    return _common.ok(started=True, **out)


def decide(vault: Path, data: dict[str, Any], kwargs: dict[str, Any]) -> dict[str, Any]:
    from . import board as page

    listings = kwargs.get("listings")
    if not isinstance(listings, dict) or not all(isinstance(v, dict) and isinstance(v.get("items"), list)
                                                 for v in listings.values()):
        return _common.error("'listings' maps each source to {items: [{id, at?, state?}], complete: true|false, whole?}")
    current = data.get("refresh") or {}
    if current.get("state") != "running":
        return _common.error("no run is open: call board(action=begin) first")
    mode = str(current.get("mode") or "morning")
    today = date.today().isoformat()
    new: dict[str, list[str]] = {}
    changed: dict[str, list[str]] = {}
    gone: dict[str, list[str]] = {}
    partial: list[str] = []
    for source, listing in listings.items():
        before = data["listed"].get(source) or {}
        now: dict[str, dict[str, str]] = {}
        for item in listing["items"]:
            if not isinstance(item, dict) or not str(item.get("id") or "").strip():
                partial.append(source)
                continue
            ident = str(item["id"])
            now[ident] = {"print": fingerprint({k: v for k, v in item.items() if k != "id"}) or "-",
                          "at": str(item.get("at") or "")[:10]}
            if ident not in before:
                new.setdefault(source, []).append(ident)
            elif before[ident]["print"] != now[ident]["print"]:
                changed.setdefault(source, []).append(ident)
        if listing.get("complete") is not True:
            partial.append(source)
        elif listing.get("whole") is True:
            # Past entries leave a listing by themselves; a future one was cancelled.
            left = [i for i, row in before.items() if i not in now and row.get("at", "") >= today]
            if left:
                gone[source] = left
        review.note_source(data, source, "partial" if source in partial else "ok", "Not everything could be listed" if source in partial else "")
        data["listing"][source] = {"items": now, "gone": gone.get(source, [])}
    partial = sorted(set(partial))
    work = bool(new or changed or gone or data["routes"])
    nothing_new = not work and mode not in EVERY_ITEM
    if nothing_new:
        current["quiet"] = True  # the page says "nothing new" instead of "updated"
    page._save(vault, data)
    ending = "partial" if partial else "done"
    return _common.ok(
        mode=mode, nothing_new=nothing_new, new=new, changed=changed, gone=gone, partial=partial,
        next=(f"finish the sweep run, then board(action=refresh, state={ending}); read and write nothing else" if nothing_new
              else "work only on these ids" + (" and look at every open item again" if mode in EVERY_ITEM else "")
              + "; pass what you did not get to as carried when the run ends"))


def finish(data: dict[str, Any], current: dict[str, Any], kwargs: dict[str, Any]) -> None:
    """Remember what this run dealt with, and how long it took."""
    ended, carried = str(current.get("state")), kwargs.get("carried")
    known = isinstance(carried, dict)
    # A partial run that does not say what it left keeps everything new.
    if ended == "done" or (ended == "partial" and known):
        for source, listing in data["listing"].items():
            skip = {str(i) for i in (carried.get(source) or [])} if known else set()
            rows = data["listed"].setdefault(source, {})
            for ident in listing["gone"]:
                if ident not in skip:
                    rows.pop(ident, None)
            for ident, row in listing["items"].items():
                if ident not in skip:
                    rows.pop(ident, None)
                    rows[ident] = row
            for old in list(rows)[:-LISTED_KEPT]:
                del rows[old]
    data["listing"] = {}
    began, over = _when(current.get("started_at")), _when(current.get("finished_at"))
    data["runs"] = (data["runs"] + [{
        "mode": current.get("mode") or "morning", "auto": current.get("auto") is True, "state": ended,
        "started_at": current.get("started_at"), "finished_at": current.get("finished_at"),
        "seconds": int((over - began).total_seconds()) if began and over else None}])[-RUNS_KEPT:]
