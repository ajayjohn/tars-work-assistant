"""board — The owner's day board: what the page shows, and what the owner taps.

The board is one private page with four views (Day, People, Work, TARS). The page
holds no data of its own: TARS writes a handful of small documents to the page's
database, and the page writes the owner's taps back. This tool composes those
documents from the workspace and applies the taps. It makes no network calls;
the ``board`` skill moves the files.

Sources: the owner queue (``proposals``), open task notes, focus-area notes and
what a run prepared (``_system/board.json``). Without a prepared day the board
still works: headline and lists are computed.

Actions:
  status     {} -> whether a page is connected, its address, whether the shipped
             page is newer than the published one, setup stage, open routes.
  connect    {url | slug, trigger?, page_hash?} -> remember the page. ``trigger``
             ({server, tool, args: [input, ...]}) lets the page start the
             refresh job itself. ``disconnect`` forgets it.
  begin      {mode?, request?, auto?, again?, sources?} -> open a run and return all it
             needs from the workspace. ``started: false`` means stop here (another
             run, a day away, the daily limit). Modes: morning, light, taps, check,
             rebuild; without one, the first run of the day is morning, later light.
  decide     {listings} -> what is new since the last finished run, or ``nothing_new``.
  prepare    {day?, items?, people?, work?, log?, remove?} -> save what a run
             wrote: headline, meetings, briefs, drafts, people lines, suggestions.
             What the owner closed stays closed whatever a run writes about it;
             it comes back in ``skipped``. ``asked_again: true`` on an item is the
             only thing that reopens it. ``remove`` takes keys, refs or item ids.
             ``evidence`` on an item says what it rests on: while that stays the
             same the text stays too (``unchanged``), except in a rebuild.
  build      {} -> compose the documents and return only the changed ones as
             ``files`` for the page database, each with ``ifVersion``.
  published  {versions: {"board/day": 3}} -> record what was written, so the
             next build can skip what did not change.
  apply      {taps: [...]} -> apply the owner's taps. Each tap counts once. A
             choice made on an older version of an item is refused, not guessed.
             What needs a skill comes back in ``routes`` and stays there until
             ``settle``.
  settle     {ids?: [...], failed?: {id: note}} -> the skill finished these
             routes. A failed one stays open, and the owner sees why.
  refresh    {state: start|step|done|partial|failed, step?, note?, carried?} -> progress
             for the page. Times come from this computer's clock.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .. import _common, knowledge, settings, state
from ..telemetry import append_event
from . import board_runs as runs
from .proposals import ACTIVE, CONTEXT_LIMIT, QUEUE_KINDS, REASONS, SETTLED, STORE_REL as QUEUE_REL, _run as _queue, _similar, _words, clip

STORE_REL = "_system/board.json"
OUT_REL = "_system/board/out"
DOCS = ("day", "people", "work", "tars", "items", "meta")
PAGE = Path(__file__).resolve().parents[5] / "templates" / "board" / "index.html"
KINDS = {"clash", "reply", "decision", "question", "document", "meeting", "personal", "task", "person"}
SECTIONS = {"first", "later", "ahead", "meeting"}
AREA_STATES = {"on-track", "at-risk", "off-track", "paused", "clear"}
# act -> (needs an item, needs a value)
ACTS = {"handled": (True, False), "done": (True, False), "drop": (True, False), "undo": (True, False),
        "track": (True, False), "keep": (True, False), "discussed": (True, False), "next": (True, False),
        "answer": (True, True), "choose": (True, True), "move": (True, True), "tell": (False, True),
        "paste": (False, True), "area_status": (True, True), "area_new": (False, True), "area_take": (True, False),
        "area_skip": (True, False), "area_merge": (True, True), "area_drop": (True, False)}
VERSIONED = {"answer", "choose"}
DAY_LIMIT, ITEM_LIMIT, ROUTE_LIMIT, CLOSED_LIMIT = 8, 400, 200, 1000
KEY_LIMIT = 300  # a note path must fit whole, or two notes share one slot
TAP_ID = re.compile(r"^[A-Za-z0-9_-]{4,64}$")
QUEUE_ID = re.compile(r"^[0-9a-f]{12}$")
REMOVED = "[removed by TARS]"


# --- small helpers -----------------------------------------------------------------

def _hash(value: Any) -> str:
    return hashlib.sha1(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def _text(value: Any, limit: int = 300) -> str:
    return " ".join(str(value or "").split())[:limit]


def _prose(value: Any, limit: int = 6000) -> str:
    return clip(value, limit)


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value or "").strip()[:10])
    except ValueError:
        return None


def _name(value: Any) -> str:
    text = _text(value, 80).strip("\"'")
    match = re.fullmatch(r"\[\[([^\]|#]+)(?:[|#]([^\]]*))?\]\]", text)
    return (match.group(2) or match.group(1)).split("/")[-1].strip() if match else text


def _who(name: str) -> dict[str, Any]:
    parts = [p for p in re.split(r"[\s-]+", name) if p[:1].isalnum()]
    initials = "".join(p[0] for p in (parts[:1] + parts[-1:] if len(parts) > 1 else parts)).upper()
    return {"name": name, "initials": initials or "?",
            "hue": int(hashlib.sha1(name.lower().encode()).hexdigest(), 16) % 7}


def _links(raw: Any) -> list[dict[str, str]]:
    """Only web addresses reach the page."""
    out = []
    for link in raw if isinstance(raw, list) else []:
        url = str((link.get("url") if isinstance(link, dict) else link) or "").strip()
        if re.match(r"^https://[^\s\"'<>]+$", url):
            out.append({"label": _text(link.get("label") if isinstance(link, dict) else "", 60) or "Open the original",
                        "url": url})
    return out[:6]


def _load(vault: Path) -> dict[str, Any]:
    data = state.load(vault / STORE_REL)
    if not isinstance(data, dict):
        data = {}
    for key, empty in (("prepared", {}), ("versions", {}), ("published", {}), ("built", {}), ("taps", {}), ("closed", {}),
                       ("areas", {}), ("links", {}), ("skipped", {}), ("routes", []), ("kept", []),
                       ("chosen", {}), ("later", {}), ("dropped", {}), ("alias", {}),
                       ("runs", []), ("listed", {}), ("listing", {}), ("away", [])):
        if not isinstance(data.get(key), type(empty)):
            data[key] = empty
    return data


def _save(vault: Path, data: dict[str, Any]) -> None:
    state.save(vault / STORE_REL, data)


def _page_hash() -> str:
    try:
        return hashlib.sha1(PAGE.read_bytes()).hexdigest()[:12]
    except OSError:
        return ""


def _redactor(vault: Path):
    """Replace anything the guardrails block (keys, card numbers, tax ids)."""
    from .scan_secrets import _matches, _rules

    rules = [r for r in _rules(vault) if r["severity"] == "block"]
    count = [0]

    def clean(value: Any) -> Any:
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()}
        if isinstance(value, list):
            return [clean(v) for v in value]
        if not isinstance(value, str) or len(value) < 6:
            return value
        for rule in rules:
            for match in reversed(list(_matches(rule, value))):
                value = value[:match.start()] + REMOVED + value[match.end():]
                count[0] += 1
        return value

    return clean, count


def _blocked(vault: Path, text: str) -> bool:
    from .scan_secrets import _matches, _rules

    return any(True for r in _rules(vault) if r["severity"] == "block" for _ in _matches(r, text))


# --- what a run prepared -----------------------------------------------------------

def _clean_item(raw: dict[str, Any]) -> dict[str, Any]:
    kind = str(raw.get("kind") or "task")
    out: dict[str, Any] = {"kind": kind if kind in KINDS else "task", "title": _text(raw.get("title"), 160)}
    for key, limit in (("who", 80), ("sub", 200), ("why", 120), ("time", 20), ("due", 40), ("until", 10),
                       ("draft_kind", 12), ("area", 200), ("ref", 300)):
        if raw.get(key):
            out[key] = _name(raw[key]) if key == "who" else _text(raw[key], limit)
    if raw.get("section") in SECTIONS:
        out["section"] = raw["section"]
    out["body"] = [_prose(p, CONTEXT_LIMIT) for p in (raw.get("body") or []) if str(p).strip()][:6] \
        if isinstance(raw.get("body"), list) else ([_prose(raw["body"], CONTEXT_LIMIT)] if raw.get("body") else [])
    out["facts"] = [[_text(f[0], 60), _prose(f[1], 600)] for f in (raw.get("facts") or [])
                    if isinstance(f, (list, tuple)) and len(f) == 2][:8]
    options = []
    for opt in raw.get("options") or []:
        opt = opt if isinstance(opt, dict) else {"label": opt}
        if str(opt.get("label") or "").strip():
            options.append({"label": _text(opt["label"], 120), "note": _text(opt.get("note"), 200),
                            "suggested": opt.get("suggested") is True})
    out["options"] = options[:6]
    if raw.get("draft"):
        out["draft"] = _prose(raw["draft"])
    out["links"] = _links(raw.get("links"))
    out["people"] = [_name(p) for p in (raw.get("people") or [])][:6]
    if runs.fingerprint(raw.get("evidence")):
        out["print"] = runs.fingerprint(raw["evidence"])
    return out


def _same_thing(data: dict[str, Any], key: str, item: dict[str, Any], taken: set[str]) -> str:
    """The key this item already has when a run gives it a new one, or ""."""
    rows = [(k, v, str(v.get("at"))[:10], False) for k, v in (data["prepared"].get("items") or {}).items()]
    for k, extra, _, _ in rows:
        if key in (extra.get("also") or []) and k not in taken:
            return k
    if item.get("ref") or item["kind"] == "meeting":
        return ""  # a ref says what it is; meetings repeat under one title
    rows += [(c["key"], c, str(c.get("at"))[:10], True) for c in data["closed"].values() if c.get("key") and c.get("title")]
    dated = re.findall(r"\d{4}-\d\d-\d\d", key)
    today = date.today()
    for k, old, at, was_closed in rows:
        if k in taken or old.get("ref") or old.get("kind") != item["kind"] or old.get("who", "") != item.get("who", ""):
            continue
        other = re.findall(r"\d{4}-\d\d-\d\d", k)
        if (dated and other and dated != other) or not _words(item["title"]) or _words(old["title"]) != _words(item["title"]):
            continue
        # Clashes and errands repeat from day to day under the same words.
        days = 0 if item["kind"] in ("clash", "personal") else 7
        if (_day(at) or date.min) >= today - timedelta(days=days):
            return k
    return ""


def _prepare_items(vault: Path, data: dict[str, Any], raws: list[Any], rejected: list[dict[str, Any]]) -> dict[str, Any]:
    items = data["prepared"].setdefault("items", {})
    taken = {_text(r.get("key") or r.get("ref"), KEY_LIMIT) for r in raws if isinstance(r, dict)}
    known, reused, skipped, unchanged = _known(vault), {}, [], []
    rebuild = (data.get("refresh") or {}).get("mode") == "rebuild" and runs.is_running(data)
    for raw in raws:
        key = _text(raw.get("key") or raw.get("ref"), KEY_LIMIT) if isinstance(raw, dict) else ""
        if not key or not str(raw.get("title") or "").strip():
            rejected.append({"key": key, "reason": "an item needs a title and a stable key (or ref: a queue id or note path)"})
            continue
        item = _clean_item(raw)
        same = "" if key in items else _same_thing(data, key, item, taken)
        also = list((items.get(same or key) or {}).get("also") or [])
        if same:
            reused[key] = same
            also = [a for a in also if a != key][-9:] + [key]
            key = same
        old = items.get(key) or {}
        if item.get("print") and item["print"] == old.get("print") and not rebuild and raw.get("asked_again") is not True:
            # Same evidence: the words stay, only the place on the day may move.
            items[key] = {**old, **{k: item[k] for k in ("section", "time", "due", "until") if item.get(k)},
                          "seen_at": state.now_iso(), **({"also": also} if also else {})}
            unchanged.append(key)
        else:
            data["order"] = int(data.get("order") or 0) + 1
            again = state.now_iso() if raw.get("asked_again") is True else old.get("again")
            items[key] = {**item, "at": state.now_iso(), "n": data["order"],
                          **({"also": also} if also else {}), **({"again": again} if again else {})}
        place, ident = _place(key, items[key], known)
        if raw.get("asked_again") is True:
            for old in _closed_as(data, key, items[key], ident):
                del data["closed"][old]
            for name in (ident, _run_id(key)):
                data["chosen"].pop(name, None)
                data["later"].pop(name, None)
        closed = _closed_as(data, key, items[key], ident) if place == "free" else []
        if place == "gone" or closed:
            entry = known["queue"].get(ident) or {}
            record = data["closed"][closed[0]] if closed else {}
            skipped.append({"key": key, "title": item["title"], "closed": record.get("act") or entry.get("status") or "closed",
                            "at": str(record.get("at") or entry.get("resolved_at") or "")[:10]})
    # Free-standing items end with their day unless a run says how long they matter.
    today = date.today()
    for key, item in list(items.items()):
        last = _day(item.get("until")) or (_day(item.get("seen_at") or item.get("at")) or today) + timedelta(days=1 if item.get("time") else 14)
        if last < today:
            del items[key]
    return {"reused": reused, "skipped": skipped, "unchanged": unchanged}


def _remove(data: dict[str, Any], names: list[Any]) -> list[str]:
    """Take prepared items back. Nothing else about the item changes."""
    wanted, items, out = {str(n) for n in names}, data["prepared"].get("items") or {}, []
    for key, extra in list(items.items()):
        ref = extra.get("ref") or ""
        if wanted & {key, ref, _run_id(key), _run_id(ref), _rel_key(ref), *(extra.get("also") or [])}:
            del items[key]
            out.append(key)
    return out


def _refused_area(data: dict[str, Any], key: str, name: str) -> str:
    """The skipped suggestion this one repeats, however a run words it."""
    if key in data["skipped"]:
        return key
    return next((k for k, s in data["skipped"].items() if s.get("name") and _similar(s["name"], name)), "")


def _prepare(vault: Path, data: dict[str, Any], kwargs: dict[str, Any]) -> dict[str, Any]:
    prepared, saved, rejected = data["prepared"], [], []
    today = date.today()
    extra: dict[str, Any] = {"reused": {}, "skipped": []}
    if isinstance(kwargs.get("remove"), list):
        extra["removed"] = _remove(data, kwargs["remove"])
        saved.append("remove")
    if isinstance(kwargs.get("day"), dict):
        raw = kwargs["day"]
        events = []
        for ev in raw.get("events") or []:
            if isinstance(ev, dict) and re.fullmatch(r"\d{1,2}:\d{2}", str(ev.get("start") or "")):
                events.append({"start": ev["start"], "end": _text(ev.get("end"), 5) or ev["start"],
                               "title": _text(ev.get("title"), 60), "item": _text(ev.get("item"), KEY_LIMIT),
                               "clash": ev.get("clash") is True})
        prepared["day"] = {
            "date": str(_day(raw.get("date")) or today), "title": _text(raw.get("title"), 90),
            "sub": _text(raw.get("sub"), 160),
            "sources": [{"name": _text(s.get("name"), 40), "state": s.get("state") if s.get("state") in
                         ("ok", "partial", "missing") else "ok", "note": _text(s.get("note"), 120)}
                        for s in raw.get("sources") or [] if isinstance(s, dict) and s.get("name")][:8],
            "events": sorted(events, key=lambda e: e["start"].zfill(5))[:16],
            "moved": [{"title": _text(m.get("title"), 90), "line": _text(m.get("line"), 240), "item": _text(m.get("item"), KEY_LIMIT)}
                      for m in raw.get("moved") or [] if isinstance(m, dict) and m.get("title")][:3],
            "ahead": [{"date": str(_day(a.get("date"))), "title": _text(a.get("title"), 90), "line": _text(a.get("line"), 200),
                       "item": _text(a.get("item"), KEY_LIMIT)}
                      for a in raw.get("ahead") or [] if isinstance(a, dict) and _day(a.get("date")) and a.get("title")][:6],
        }
        saved.append("day")
    if isinstance(kwargs.get("items"), list):
        extra.update(_prepare_items(vault, data, kwargs["items"], rejected))
        saved.append("items")
    if isinstance(kwargs.get("people"), list):
        prepared["people"] = [{"name": _name(p.get("name")), "line": _text(p.get("line"), 80),
                               "raise": [_text(t, 200) for t in p.get("raise") or []][:8]}
                              for p in kwargs["people"] if isinstance(p, dict) and _name(p.get("name"))][:24]
        saved.append("people")
    if isinstance(kwargs.get("work"), dict):
        raw = kwargs["work"]
        areas = [{"id": _text(a.get("id"), 200), "name": _text(a.get("name"), 90), "owner": _name(a.get("owner")),
                  "delegated": a.get("delegated") is True, "summary": _prose(a.get("summary"), 400),
                  "due": str(_day(a.get("due")) or "")}
                 for a in raw.get("areas") or [] if isinstance(a, dict) and a.get("id") and a.get("name")][:30]
        if "areas" in raw:  # the other system no longer lists it, so the drop is done
            listed = {a["id"] for a in areas}
            data["dropped"] = {k: v for k, v in data["dropped"].items() if k in listed}
        for s in raw.get("suggested") or []:
            if not isinstance(s, dict) or not s.get("name"):
                continue
            while old := _refused_area(data, _text(s.get("key"), 60) or _hash(s.get("name")), _text(s.get("name"), 90)):
                if s.get("asked_again") is not True:
                    extra["skipped"].append({"key": old, "title": _text(s.get("name"), 90),
                                             "closed": data["skipped"][old]["act"], "at": str(data["skipped"][old].get("at"))[:10]})
                    break
                del data["skipped"][old]
        prepared["work"] = {
            "areas": areas if "areas" in raw else (prepared.get("work") or {}).get("areas") or [],
            "suggested": [{"key": _text(s.get("key"), 60) or _hash(s.get("name")), "name": _text(s.get("name"), 90),
                           "why": _prose(s.get("why"), 600), "line": _text(s.get("line"), 100),
                           "items": [_text(i, 160) for i in s.get("items") or []][:8]}
                          for s in raw.get("suggested") or [] if isinstance(s, dict) and s.get("name")][:4],
            "left_out": [{"title": _text(s.get("title"), 90), "why": _text(s.get("why"), 240)}
                         for s in raw.get("left_out") or [] if isinstance(s, dict) and s.get("title")][:12],
            "sees": {str(k): [_text(x, 200) for x in v][:5] for k, v in (raw.get("sees") or {}).items()
                     if isinstance(v, list)} if isinstance(raw.get("sees") or {}, dict) else {}}
        saved.append("work")
    if isinstance(kwargs.get("log"), list):
        log = [{"at": state.now_iso(), "source": _text(x.get("source"), 40), "line": _text(x.get("line"), 240)}
               for x in kwargs["log"] if isinstance(x, dict) and x.get("line")]
        prepared["log"] = (log + (prepared.get("log") or []))[:40]
        saved.append("log")
    if isinstance(kwargs.get("away"), list):
        data["away"] = [{"start": str(_day(p.get("start"))), "end": str(_day(p.get("end")))} for p in kwargs["away"]
                        if isinstance(p, dict) and _day(p.get("start")) and _day(p.get("end"))][:20]
        saved.append("away")
    if not saved:
        return _common.error("prepare needs at least one of day, items, people, work, log, away or remove")
    _save(vault, data)
    if extra["skipped"]:
        extra["next"] = ("skipped: the owner closed these, so they stay off the board. Only if someone newly asked since, "
                         "prepare the item again with asked_again: true")
    return _common.ok(saved=saved, rejected=rejected, **extra)


# --- collecting --------------------------------------------------------------------

def _rel_key(rel: str) -> str:
    return "t-" + hashlib.sha1(rel.encode()).hexdigest()[:12]


def _run_id(key: str) -> str:
    return "x-" + hashlib.sha1(key.encode()).hexdigest()[:12]


def _own_ref(key: str, extra: dict[str, Any]) -> str:
    """What a prepared item points at; a bare key points at nothing unless it names a task."""
    return extra.get("ref") or (key if key.startswith("tasks:") else "")


def _open_notes(vault: Path) -> list[tuple[str, Path, dict[str, Any]]]:
    root, out = vault / "tasks", []
    for path in sorted(root.rglob("*.md")) if root.is_dir() else []:
        fm, _ = knowledge.read_fm(path)
        if fm and str(fm.get("tars-status") or "open") in ("open", "in-progress"):
            out.append((path.relative_to(vault).as_posix(), path, fm))
    return out


def _known(vault: Path) -> dict[str, Any]:
    """Every queue entry, open or not, and the open task notes: what a prepared item may point at."""
    entries = sorted(_queue(vault, {"action": "list", "status": "all"})["proposals"],
                     key=lambda e: (e.get("status") in ACTIVE, str(e.get("resolved_at") or "")))
    return {"entries": entries, "queue": {e["id"]: e for e in entries},  # the active one wins
            "external": {f"tasks:{e['external_id']}": e for e in entries if e.get("external_id")},
            "notes": _open_notes(vault)}


def _place(key: str, extra: dict[str, Any], known: dict[str, Any]) -> tuple[str, str]:
    """Where a prepared item belongs: (open, the item it enriches), (free, its own id) or (gone, what was closed)."""
    ref = _own_ref(key, extra)
    target, own = ref or key, _run_id(ref if ":" in ref else key)
    entry, direct = known["queue"].get(target), True
    if entry is None:
        entry, direct = known["external"].get(target), False
    if entry is not None:
        if entry["status"] in ACTIVE:
            return "open", entry["id"]
        # A promoted or orphaned entry says nothing about the item in the other system.
        if direct or entry["status"] in SETTLED:
            again = str(extra.get("again") or "")
            return ("free", own) if again and again > str(entry.get("resolved_at") or "") else ("gone", entry["id"])
    if any(target == rel for rel, _, _ in known["notes"]):
        return "open", _rel_key(target)
    if target.startswith("tasks/") or (ref and QUEUE_ID.match(ref)):
        return "gone", _rel_key(target) if "/" in target else target
    return "free", own


def _closed_as(data: dict[str, Any], key: str, extra: dict[str, Any], ident: str) -> list[str]:
    """The records that say the owner closed this free-standing item, under any id it had."""
    ref = _own_ref(key, extra)
    ids = {ident, _run_id(key)}
    return [i for i, c in data["closed"].items() if i in ids or (":" in ref and c.get("ref") == ref)]


def _focus_areas(vault: Path, data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Focus-area notes, plus those another system holds, as the last run read them."""
    root = vault / "memory" / "focus-areas"
    dropping = {r.get("ref") for r in data["routes"] if r["act"] == "area_drop"}
    out = {a["id"]: {**a, "stem": a["name"]} for a in (data["prepared"].get("work") or {}).get("areas") or []
           if a["id"] not in data["dropped"]}
    for path in sorted(root.rglob("*.md")) if root.is_dir() else []:
        fm, _ = knowledge.read_fm(path)
        if fm and str(fm.get("tars-status") or "active") == "active" and "tars/focus-area" in (fm.get("tags") or []):
            out[path.relative_to(vault).as_posix()] = {
                "name": _text(fm.get("title"), 90)
                or (path.stem.replace("-", " ").capitalize() if path.stem.islower() else path.stem),
                "owner": _name(fm.get("tars-owner")), "delegated": fm.get("tars-ownership") == "delegated",
                "summary": _prose(fm.get("tars-summary"), 400), "due": str(_day(fm.get("tars-due")) or ""),
                "stem": path.stem}
    return {k: v for k, v in out.items() if k not in dropping}


def _collect(vault: Path, data: dict[str, Any], gone: set[str] | None = None) -> dict[str, dict[str, Any]]:
    """Every open item by id, before the page's documents are laid out.

    ``gone`` collects the names of prepared items that are left out because the
    owner, or the system that holds them, closed them.
    """
    gone = set() if gone is None else gone
    known = _known(vault)
    me = _name(settings.get(vault, "user.name").get("value")).lower()
    mine = {"", "me", "you", "owner", me, me.split(" ")[0] if me else ""}
    items: dict[str, dict[str, Any]] = {}
    for entry in known["entries"]:
        if entry["status"] not in ACTIVE:
            gone.add(entry["id"])
            continue
        kind, status = entry["kind"], entry["status"]
        item: dict[str, Any] = {
            "id": entry["id"], "src": "queue", "kind": "task", "title": _text(entry["title"], 300), "state": status,
            "who": _name(entry.get("person")), "since": str(entry.get("first_seen") or entry.get("staged_at") or "")[:10],
            "due": _text(entry.get("due"), 40), "window": _text(entry.get("window"), 80), "body": [], "facts": [],
            "options": [], "links": _links([{"url": entry.get("source_link"), "label": "Open the original"}]),
            "owed_by": "them" if entry.get("owed_by") == "them" else "me", "area": entry.get("area") or "",
            "external": bool(entry.get("external_id")), "people": []}
        if entry.get("evidence"):
            item["facts"].append(["Their words", _text(entry["evidence"], 400)])
        if kind in QUEUE_KINDS:
            item["kind"] = "question"
            item["ask"] = kind
            if entry.get("context"):
                item["body"].append(_prose(entry["context"], CONTEXT_LIMIT))
            if entry.get("on_answer"):
                item["facts"].append(["With your answer", _text(entry["on_answer"], 300)])
            item["options"] = [{"label": o, "note": "", "suggested": o == entry.get("recommended")}
                               for o in entry.get("options") or []]
        elif kind == "discussion":
            item["kind"], item["raise"] = "person", True
        elif status == "open":
            item["proposed"] = True
            if entry.get("why_ask"):
                item["facts"].append(["Why TARS asks first", _text(entry["why_ask"], 200).capitalize()])
        if entry.get("previously"):
            was = entry["previously"]
            item["facts"].append(["Asked again", f"You marked it {was.get('status')} on {was.get('at')}"])
        items[item["id"]] = item
    for rel, path, fm in known["notes"]:
        owner = _name(fm.get("tars-owner"))
        theirs = owner.lower() not in mine or fm.get("tars-category") == "delegated"
        ident = _rel_key(rel)
        items[ident] = {
            "id": ident, "src": "note", "ref": rel, "kind": "task", "title": _text(fm.get("title") or path.stem, 300),
            "state": "tracked", "who": owner if theirs and owner.lower() not in mine else "",
            "since": str(_day(fm.get("tars-created")) or ""), "due": str(_day(fm.get("tars-due")) or ""), "window": "",
            "body": [], "facts": [], "options": [], "links": [], "owed_by": "them" if theirs else "me", "people": [],
            "area": _name(fm.get("tars-initiative") or fm.get("tars-project"))}
    gone -= set(items)
    for key, extra in sorted((data["prepared"].get("items") or {}).items(), key=lambda kv: kv[1].get("n") or 0):
        ref = _own_ref(key, extra)
        place, ident = _place(key, extra, known)
        names = {key, _run_id(key), *([ref] if ref else []), *(extra.get("also") or [])}
        if place == "gone" or (place == "free" and _closed_as(data, key, extra, ident)):
            gone |= names | {ident}
            continue
        fields = {k: v for k, v in extra.items() if k not in ("ref", "at", "until", "n", "again", "also", "print", "seen_at") and v not in ("", [], None)}
        if ident in items:
            base = items[ident]
            asks = base["options"] if base["kind"] == "question" and base["src"] == "queue" else None
            facts = base["facts"]
            base.update(fields)
            base["facts"] = (extra.get("facts") or []) + (facts if base["src"] != "run" else [])
            if asks is not None:  # a queue question keeps the answers its skill expects
                base["kind"], base["options"] = "question", asks
        else:
            items[ident] = {"id": ident, "src": "run", "ref": ref, "state": "tracked", "since": str(extra.get("at"))[:10],
                            "due": "", "window": "", "who": "", "owed_by": "me", "area": "", "facts": [], "options": [],
                            "links": [], "people": [], "body": [], **fields}
        items[ident]["key"] = key
        items[ident]["names"] = items[ident].get("names", set()) | names
    working = {r["item"] for r in data["routes"] if r.get("decision")}
    for ident, item in list(items.items()):
        # The note's own status decides; a tap hides it only until a skill has written it.
        if item["src"] == "note" and ident in data["closed"] and ident in working:
            del items[ident]
            gone |= {ident, item["ref"]}
            continue
        for name in [*item.get("names", ()), ident]:
            if name in data["links"]:
                item["area"] = data["links"][name]
        chosen = data["chosen"].get(ident)
        if chosen:
            item["facts"] = [["You chose", chosen["value"]], *item["facts"]]
            item["options"] = []
        item["rev"] = _hash([item["title"], [o["label"] for o in item["options"]]])
    return items


# --- composing ---------------------------------------------------------------------

def _count(n: int, one: str, many: str = "") -> str:
    words = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
    return f"{words[n] if n < len(words) else n} {one if n == 1 else many or one + 's'}"


def _find_area(value: str, areas: dict[str, dict[str, Any]]) -> str:
    low = value.lower().strip()
    if not low:
        return ""
    for rel, area in areas.items():
        if low in (rel.lower(), area["stem"].lower(), area["name"].lower(), area["stem"].replace("-", " ").lower()):
            return rel
    return ""


def _next_run(vault: Path) -> str:
    """When the next job that feeds the board starts (ISO, owner's zone)."""
    from .scheduled_jobs import STATE_REL, _expand, _zone, jobs_from_settings

    registered = state.load(vault / STATE_REL).get("jobs") or {}
    jobs, _ = jobs_from_settings(vault)
    try:
        zone = _zone(str(settings.get(vault, "timezone").get("value") or settings.system_timezone()))
    except Exception:
        return ""
    now, best = datetime.now(zone), None
    for job in jobs:
        if job["job"] not in registered or not any(w in job["command"] for w in ("sweep", "briefing prepare", "board")):
            continue
        minute, hour, dom, month, dow = job["cron"].split()
        minutes, hours = _expand(minute, 0, 59), _expand(hour, 0, 23)
        doms, months, dows = _expand(dom, 1, 31), _expand(month, 1, 12), _expand(dow, 0, 7)
        if None in (minutes, hours, doms, months, dows):
            continue
        for n in range(0, 9):
            day = (now + timedelta(days=n)).date()
            if day.day not in doms or day.month not in months or not {day.isoweekday(), day.isoweekday() % 7} & set(dows):
                continue
            times = [datetime(day.year, day.month, day.day, h, m, tzinfo=zone) for h in hours for m in minutes]
            later = [t for t in times if t > now]
            if later:
                best = min(later) if best is None else min(best, min(later))
                break
    return best.isoformat(timespec="minutes") if best else ""


def _stage(vault: Path, areas: dict[str, Any]) -> dict[str, bool]:
    """What is set up, so an empty page can name the one next step."""
    from .resolve_capability import resolve_capability
    from .scheduled_jobs import STATE_REL

    def has(*names: str) -> bool:
        return any(resolve_capability(vault=str(vault), capability=n).get("resolution") in ("resolved", "ambiguous")
                   for n in names)

    return {"calendar": has("calendar"), "mail": has("email", "mail"),
            "schedule": bool(state.load(vault / STATE_REL).get("jobs")), "areas": bool(areas) or has("focus-areas")}


def _compose(vault: Path, data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    today, prepared = date.today(), data["prepared"]
    gone: set[str] = set()
    items, areas = _collect(vault, data, gone), _focus_areas(vault, data)
    for item in items.values():
        item["area"] = _find_area(item.get("area") or "", areas)
    by_key = {i["ref"]: i["id"] for i in items.values() if i.get("ref")}
    by_key.update({name: i["id"] for i in items.values() for name in i.get("names", ())})
    postponed = {i for i, day in data["later"].items() if day == today.isoformat()}

    def ref(value: str) -> str:
        return value if value in items else by_key.get(value, "")

    def urgency(item: dict[str, Any]) -> tuple:
        due = _day(item.get("due"))
        return (due or date.max, item.get("since") or "9999", item["title"])

    prep_day = prepared.get("day") or {}
    current = prep_day if prep_day.get("date") == today.isoformat() else {}
    first, later, meetings, ahead, quick, held = [], [], [], [], [], []
    for item in sorted(items.values(), key=urgency):
        due, section = _day(item.get("due")), item.get("section")
        if item["id"] in postponed:
            held.append(item["id"])
            continue
        if item.get("raise"):
            continue
        if item["kind"] == "meeting" or section == "meeting":
            meetings.append(item["id"])
        elif item["kind"] == "question" and item["src"] == "queue" and section != "first":
            quick.append(item["id"])
        elif section == "ahead":
            ahead.append(item["id"])
        elif item["owed_by"] == "them":
            held.append(item["id"])
        elif section == "first" or item["kind"] == "clash" or (due and due <= today):
            first.append(item["id"])
        elif section == "later" or (due and due <= today + timedelta(days=7)) or item.get("proposed"):
            later.append(item["id"])
        else:
            held.append(item["id"])
    order = {k: v.get("n", 0) for k, v in (prepared.get("items") or {}).items()}  # as the run ranked them
    first.sort(key=lambda i: (items[i].get("section") != "first", order.get(items[i].get("key"), 0)))
    meetings.sort(key=lambda i: str(items[i].get("time") or "99:99").zfill(5))
    if not current:
        meetings = []  # yesterday's meetings are not today's
    held = later[DAY_LIMIT:] + held
    later = first[DAY_LIMIT:] + later[:DAY_LIMIT]
    first = first[:DAY_LIMIT]
    events = [{**e, "item": ref(e["item"]), "clash": e["clash"] and e["item"] not in gone} for e in current.get("events") or []]
    title = current.get("title") or (f"{_count(len(first), 'thing').capitalize()} {'needs' if len(first) == 1 else 'need'} you."
                                     if first else "Nothing needs you right now.")
    sub = current.get("sub") or (f"{_count(len(events), 'meeting').capitalize()}, the first at {events[0]['start']}." if events
                                 else "")
    day = {"date": today.isoformat(), "prepared": bool(current), "title": title, "sub": sub,
           "sources": current.get("sources") or [], "events": events, "first": first, "later": later, "meetings": meetings,
           "quick": quick[:20], "held": held, "ready": ahead,
           "moved": [{**m, "item": ref(m["item"])} for m in current.get("moved") or []],
           "ahead": [{**a, "item": ref(a["item"])} for a in prep_day.get("ahead") or [] if a["date"] > today.isoformat()]}

    people: dict[str, dict[str, Any]] = {}

    def person(name: str) -> dict[str, Any]:
        return people.setdefault(name.lower(), {**_who(name), "line": "", "raise": [], "owe": [], "owed": []})

    for known in prepared.get("people") or []:
        entry = person(known["name"])
        entry["line"] = known["line"]
        entry["raise"] = [{"text": t} for t in known["raise"]]
    for name in settings.get(vault, "people.one_on_one").get("value") or []:
        if isinstance(name, str) and _name(name) and "/" not in name:
            person(_name(name))
    for item in sorted(items.values(), key=urgency):
        if not item["who"] or item["kind"] in ("meeting", "question", "clash") \
                or (item.get("raise") and item["id"] in postponed):
            continue
        entry = person(item["who"])
        entry["raise" if item.get("raise") else "owed" if item["owed_by"] == "them" else "owe"].append({"id": item["id"]})
    rows = sorted(people.values(), key=lambda p: (-len(p["owe"]), -len(p["raise"]) - len(p["owed"]), p["name"]))[:40]

    work_prep = prepared.get("work") or {}
    promised = [{"id": i["id"], "start": i.get("since") or today.isoformat(), "due": str(_day(i["due"]))}
                for i in sorted(items.values(), key=urgency)
                if i["owed_by"] == "me" and _day(i.get("due")) and not i.get("proposed") and not i.get("raise")
                and i["kind"] not in ("meeting", "question", "clash", "personal")
                and _day(i["due"]) >= today - timedelta(days=60) and _day(i["due"]) <= today + timedelta(days=60)][:12]
    area_rows = []
    for rel, area in areas.items():
        linked = [i for i in sorted(items.values(), key=urgency) if i["area"] == rel]
        late = [i for i in linked if (_day(i.get("due")) or today) < today]
        sees = list((work_prep.get("sees") or {}).get(rel) or [])
        if late:
            sees.insert(0, f"{_count(len(late), 'item').capitalize()} past the date.")
        said = data["areas"].get(rel) or {}
        area_rows.append({"id": rel, "name": area["name"], "owner": area["owner"], "delegated": area["delegated"],
                          "summary": area["summary"], "due": area["due"], "status": said.get("status") or "",
                          "status_at": str(said.get("at") or "")[:10], "sees": sees[:5], "items": [i["id"] for i in linked]})
    rank = {"off-track": 0, "at-risk": 1, "": 2, "on-track": 3, "paused": 4}
    area_rows.sort(key=lambda a: (rank.get(a["status"], 2), a["name"]))
    work = {"promised": promised, "areas": area_rows,
            "suggested": [s for s in work_prep.get("suggested") or [] if not _refused_area(data, s["key"], s["name"])],
            "left_out": work_prep.get("left_out") or []}

    everything = _queue(vault, {"action": "list", "status": "all"})["proposals"]
    recent = (today - timedelta(days=30)).isoformat()
    auto = [e for e in everything if e["kind"] == "task" and e.get("auto") and str(e.get("staged_at"))[:10] >= recent]
    picked = [i["id"] for i in items.values() if any(e["id"] == i["id"] for e in auto) and i["id"] not in data["kept"]]
    wrong = sum(1 for e in auto if e["status"] == "dismissed")
    log = [{"at": e["resolved_at"], "source": "Your task list" if e.get("closed_by") == "provider" else "You", "line": f"{e['title']}: {e['status']}"}
           for e in everything if e.get("resolved_at") and e["status"] in ("done", "handled", "dismissed", "answered", "discussed")]
    log = sorted(log + (prepared.get("log") or []), key=lambda x: str(x["at"]), reverse=True)[:40]
    tars = {"picked": picked[:30], "log": log, "score": {"picked": len(auto), "dropped": wrong} if len(auto) >= 10 else None}

    shown: dict[str, Any] = {}
    placed = first + later + meetings + quick + ahead + held
    for ident in list(dict.fromkeys(placed + list(items)))[:ITEM_LIMIT]:
        item = {k: v for k, v in items[ident].items() if k not in ("key", "names", "ref", "section") and v not in ("", [], None, False)}
        if item.get("who"):
            item["who"] = _who(item["who"])
        shown[ident] = item
    return {"day": day, "people": {"people": rows}, "work": work, "tars": tars, "items": {"byId": shown},
            "_stage": _stage(vault, areas)}


def _refresh_view(data: dict[str, Any]) -> dict[str, Any]:
    return data.get("refresh") or {"state": "idle"}


def _notices(vault: Path, data: dict[str, Any]) -> list[str]:
    notices = []
    if state.load(vault / QUEUE_REL).get("recovered"):
        notices.append("Your list was repaired from a saved copy. Say \"what's pending\" in Claude to see what happened.")
    # A tap that did not reach where it belongs must not look finished.
    old = (datetime.now().astimezone() - timedelta(hours=24)).isoformat()
    stuck = [r for r in data["routes"] if r.get("attempts") or str(r.get("at")) < old]
    for route in stuck[-3:]:
        what = _text(route.get("title") or route.get("value"), 80)
        why = route.get("note") or "it has waited more than a day"
        notices.append(f"Not finished yet: \"{what}\". Your tap is saved, but {why}. "
                       "Say \"finish the open board follow-ups\" in Claude.")
    return notices


def _meta(vault: Path, data: dict[str, Any], stage: dict[str, bool] | None = None) -> dict[str, Any]:
    if stage is not None:
        data["stage"] = stage
    page = data.get("page") or {}
    return {"v": 1, "updated_at": data.get("built_at") or "", "owner": _text(settings.get(vault, "user.name").get("value"), 60),
            "refresh": _refresh_view(data), "steps": runs.steps(data), "auto": runs.auto_view(vault, data), "next_run": _next_run(vault), "notices": _notices(vault, data),
            "stage": data.get("stage") or {}, "trigger": page.get("trigger"), "results": (data.get("results") or [])[-20:]}


def _emit(vault: Path, data: dict[str, Any], docs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    clean, removed = _redactor(vault)
    files, unchanged = [], []
    for name, doc in docs.items():
        doc = clean(doc)
        path = f"board/{name}"
        digest = _hash(doc)
        if data["published"].get(path) == digest:
            unchanged.append(path)
            continue
        target = vault / OUT_REL / f"{name}.json"
        state.save(target, doc)
        data["built"][path] = digest
        entry: dict[str, Any] = {"op": "set", "path": path, "file_path": str(target)}
        if data["versions"].get(path):
            entry["ifVersion"] = data["versions"][path]
        files.append(entry)
    return {"files": files, "unchanged": unchanged, "removed_secrets": removed[0]}


def _build(vault: Path, data: dict[str, Any]) -> dict[str, Any]:
    docs = _compose(vault, data)
    stage = docs.pop("_stage")
    data["built_at"] = state.now_iso()
    docs["meta"] = _meta(vault, data, stage)
    out = _emit(vault, data, docs)
    _save(vault, data)
    append_event(vault, {"event": "board_built", "items": len(docs["items"]["byId"]), "files": len(out["files"])})
    return _common.ok(**out, slug=(data.get("page") or {}).get("slug", ""),
                      counts={"first": len(docs["day"]["first"]), "later": len(docs["day"]["later"]),
                              "questions": len(docs["day"]["quick"]), "held": len(docs["day"]["held"])},
                      prepared_today=docs["day"]["prepared"],
                      next="write files to the page's database in one call, then board(action=published, versions={path: version})")


# --- taps --------------------------------------------------------------------------

def _apply_one(vault: Path, data: dict[str, Any], tap: dict[str, Any], items: dict[str, dict[str, Any]],
               areas: dict[str, dict[str, Any]]) -> tuple[str, str]:
    """(status, message). Status: applied, routed, conflict or unknown."""
    act, ident, value = str(tap["act"]), str(tap.get("item") or ""), str(tap.get("value") or "").strip()
    if ident not in items:  # the page may still show the id an item had before this run
        now = next((i["id"] for i in items.values() if ident in i.get("names", ())), "")
        if now and act != "undo":
            data["alias"][ident] = now
        ident = now or data["alias"].get(ident, ident)
    item = items.get(ident)

    def close() -> None:
        data["closed"].pop(ident, None)  # newest last
        data["closed"][ident] = {"act": act, "value": value[:200], "at": state.now_iso(), "ref": item.get("ref", ""),
                                 "key": item.get("key", ""), "title": item["title"], "kind": item["kind"],
                                 "who": item.get("who", "")}

    def forget(*acts: str) -> bool:
        """Drop follow-ups of a choice the owner took back."""
        before = len(data["routes"])
        data["routes"] = [r for r in data["routes"] if not (r["item"] == ident and r["act"] in acts)]
        return len(data["routes"]) < before

    def route(skill: str, **extra: Any) -> tuple[str, str]:
        data["routes"].append({"id": tap["id"], "act": act, "skill": skill, "item": ident, "value": value[:4000],
                               "title": (item or {}).get("title", ""), "ref": (item or {}).get("ref", ""),
                               "at": state.now_iso(), **extra})
        return "routed", "Saved. TARS works on it in this run"

    def queue(decision: str, **extra: Any) -> tuple[str, str]:
        r = _queue(vault, {"action": "resolve", "ids": [ident], "decision": decision, **extra})
        if r.get("status") != "ok" or not r.get("items"):
            reason = r["refused"][0]["reason"] if r.get("refused") else "it is no longer open"
            return "conflict", _text(reason, 200)
        entry = r["items"][0]
        if entry.get("route"):
            routed = entry["route"]
            route(routed["skill"], title=entry["title"], on_answer=routed["on_answer"], target=routed["target"],
                  person=routed["person"], source_link=routed["source_link"], answer=value[:600], gate=routed["gate"])
        elif entry.get("external_id"):
            route("tasks", title=entry["title"], external_id=entry["external_id"], decision=decision)
        return "applied", ""

    if act in ("tell", "paste"):
        if _blocked(vault, value):
            return "conflict", "Not saved: it looks like it holds a card number, tax number or key. Remove that and send it again"
        if act == "tell":
            return route("core")
        path = vault / "inbox" / "pending" / f"board-{tap['id']}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value + "\n", encoding="utf-8")
        return "applied", "In your inbox. TARS processes it at its next run"
    if act.startswith("area_"):
        if act == "area_new":
            return route("initiative")
        if act in ("area_take", "area_skip", "area_merge"):
            found = next((s for s in (data["prepared"].get("work") or {}).get("suggested") or [] if s["key"] == ident), None)
            if not found:
                return "unknown", "That suggestion is gone"
            data["skipped"][ident] = {"act": act, "name": found["name"], "why": value[:200], "at": state.now_iso()}
            return ("applied", "") if act == "area_skip" else route("initiative", title=found["name"], items=found["items"])
        if ident not in areas:
            return "unknown", "That focus area is no longer open"
        if act == "area_drop":
            if not ident.startswith("memory/"):
                data["dropped"][ident] = state.now_iso()
            return route("initiative", title=areas[ident]["name"], ref=ident)
        if value not in AREA_STATES:
            return "conflict", "status must be one of " + ", ".join(sorted(AREA_STATES))
        if value == "clear":
            data["areas"].pop(ident, None)
        else:
            data["areas"][ident] = {"status": value, "at": state.now_iso()}
        return "applied", ""
    if act == "undo":
        area_acts = ("area_take", "area_skip", "area_merge", "area_drop")
        if forget(*area_acts) | bool(data["skipped"].pop(ident, None)) | bool(data["dropped"].pop(ident, None)):
            return "applied", ""
        if item is not None and (ident in data["chosen"] or ident in data["later"]):
            forget("choose", "answer")
            data["chosen"].pop(ident, None)
            data["later"].pop(ident, None)
            return "applied", ""
        forget("choose", "answer")
        closed = data["closed"].pop(ident, None)
        if closed and closed.get("ref", "").startswith("tasks/"):
            return _note_status(vault, closed["ref"], None, route)
        if closed and ":" in closed.get("ref", ""):
            return route("tasks", ref=closed["ref"], decision="reopen")
        if closed:
            return "applied", ""
        return queue("reopen")
    if item is None:
        return "unknown", "It was already closed"
    if act in VERSIONED and str(tap.get("rev") or "") != item["rev"]:
        return "conflict", "This changed after you opened it, so your choice was not used. Look again"
    if act == "move":
        target = _find_area(value, areas)
        if value != "none" and not target:
            return "unknown", "That focus area is no longer open"
        data["links"][ident] = target
        return "applied", ""
    if act == "keep":
        data["kept"] = [k for k in data["kept"] if k != ident][-300:] + [ident]
        return "applied", ""
    if act == "next":
        data["later"] = {k: v for k, v in data["later"].items() if v == date.today().isoformat()}
        data["later"][ident] = date.today().isoformat()
        return queue("defer") if item["src"] == "queue" else ("applied", "")
    if act in ("choose", "answer") and not (item["src"] == "queue" and item["kind"] == "question"):
        if item["src"] == "run" and not item.get("ref"):
            close()  # the choice was all there was to it
        else:  # the work itself is still open: keep it, and do not ask the same thing again
            data["chosen"][ident] = {"value": value[:200], "at": state.now_iso()}
        return route("core", kind=item["kind"], who=item.get("who", ""))
    if item["src"] == "queue":
        if act in ("answer", "choose"):
            return queue("answer", answer=value)
        if act == "drop":
            return queue("dismiss", reason=value if value in REASONS else "other", note="" if value in REASONS else value)
        return queue(act)
    close()
    if item["src"] == "note":
        return _note_status(vault, item["ref"], "cancelled" if act == "drop" else "done", route)
    if ":" in str(item.get("ref") or ""):  # an item another system holds, e.g. "tasks:123"
        return route("tasks", decision=act)
    return "applied", ""


def _note_status(vault: Path, rel: str, status: str | None, route: Any) -> tuple[str, str]:
    """Close (or reopen) a task note; an extension that owns tasks does it itself."""
    from .update_frontmatter import update_frontmatter

    updates = {"tars-status": status or "open", "tars-completed": knowledge.today() if status == "done" else None}
    r = update_frontmatter(vault=str(vault), file=rel, updates=updates)
    return ("applied", "") if r.get("status") == "ok" else route("tasks", ref=rel, decision=status or "reopen")


def _apply(vault: Path, data: dict[str, Any], taps: Any) -> dict[str, Any]:
    if not isinstance(taps, list):
        return _common.error("'taps' must be the list of tap documents read from the page")
    results = []
    areas = _focus_areas(vault, data)
    rows = []
    for raw in taps:
        # Accept a bare tap or a database row ({id, data, version}).
        tap = {**raw["data"], "id": raw["data"].get("id") or raw.get("id")} if isinstance(raw, dict) and \
            isinstance(raw.get("data"), dict) else dict(raw) if isinstance(raw, dict) else {}
        rows.append(tap)
    for tap in sorted(rows, key=lambda t: str(t.get("at") or "")):
        tap_id, act = str(tap.get("id") or ""), str(tap.get("act") or "")
        if not TAP_ID.match(tap_id) or act not in ACTS:
            results.append({"id": tap_id[:64], "status": "unknown", "message": "Not a tap TARS knows"})
            continue
        if tap_id in data["taps"]:
            results.append({"id": tap_id, "status": "already"})
            continue
        needs_item, needs_value = ACTS[act]
        if (needs_item and not tap.get("item")) or (needs_value and not str(tap.get("value") or "").strip()):
            status, message = "unknown", "The tap was incomplete"
        else:
            status, message = _apply_one(vault, data, tap, _collect(vault, data), areas)
        data["taps"][tap_id] = {"status": status, "at": state.now_iso()}
        row = {"id": tap_id, "item": str(tap.get("item") or "")[:200], "act": act, "status": status, "message": message}
        results.append(row)
        if status in ("conflict", "unknown") and message:
            data["results"] = ((data.get("results") or []) + [{**row, "at": state.now_iso()}])[-20:]
        _save(vault, data)  # one tap at a time, so a stopped run never applies one twice
    for old in list(data["taps"])[:-1000]:
        del data["taps"][old]
    for name, keep in (("closed", CLOSED_LIMIT), ("chosen", CLOSED_LIMIT), ("alias", CLOSED_LIMIT)):
        for old in list(data[name])[:-keep]:
            del data[name][old]
    data["routes"] = data["routes"][-ROUTE_LIMIT:]
    _save(vault, data)
    counts: dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    append_event(vault, {"event": "board_taps", **counts})
    return _common.ok(results=results, counts=counts, routes=data["routes"],
                      next=("hand each route to its skill (the owner's tap approves that item only, and never sending a message), "
                            "then board(action=settle, ids); one that could not be finished: settle(failed={id: why}); after the next build is written, delete the tap documents"))


# --- refresh, connection -----------------------------------------------------------

def _refresh(vault: Path, data: dict[str, Any], kwargs: dict[str, Any]) -> dict[str, Any]:
    want = str(kwargs.get("state") or "step")
    if want not in ("start", "step", "done", "partial", "failed"):
        return _common.error("state must be start, step, done, partial or failed")
    now, current = state.now_iso(), dict(data.get("refresh") or {})
    if want == "start":
        current = {"state": "running", "step": 1, "started_at": now, "request": _text(kwargs.get("request"), 64),
                   **({"mode": kwargs["mode"], "auto": kwargs.get("auto") is True} if kwargs.get("mode") in runs.MODES else {})}
    elif current.get("state") != "running":
        return _common.error("no refresh is running: call board(action=refresh, state=start) first")
    if want == "step":
        current["step"] = max(1, min(len(runs.steps({"refresh": current})), int(kwargs.get("step") or int(current.get("step") or 1) + 1)))
    elif want != "start":
        current.update(state=want, finished_at=now)
        runs.finish(data, current, kwargs)
    current["note"] = _text(kwargs.get("note"), 200)
    current["updated_at"] = now
    data["refresh"] = current
    out = _emit(vault, data, {"meta": _meta(vault, data)})
    _save(vault, data)
    return _common.ok(refresh=current, steps=runs.steps(data), **out)


def _connect(vault: Path, data: dict[str, Any], kwargs: dict[str, Any]) -> dict[str, Any]:
    url = str(kwargs.get("url") or "").strip()
    page = dict(data.get("page") or {})
    slug = str(kwargs.get("slug") or page.get("slug") or "").strip()
    if not slug and not url:
        return _common.error("pass the page's slug, and its url for the owner")
    if url and not url.startswith("https://"):
        return _common.error("url must be an https address")
    if page.get("slug") and slug != page["slug"]:
        data["versions"], data["published"] = {}, {}  # another page starts empty
    page.update(slug=slug, connected_at=page.get("connected_at") or state.now_iso())
    if url:
        page["url"] = url
    if "trigger" in kwargs:
        trig = kwargs["trigger"]
        if trig and not (isinstance(trig, dict) and trig.get("server") and trig.get("tool") and isinstance(trig.get("args"), list)):
            return _common.error("trigger is {server, tool, args: [one input object per job, in order]} or null")
        page["trigger"] = {"server": trig["server"], "tool": trig["tool"], "args": trig["args"][:4]} if trig else None
    if kwargs.get("page_published"):
        page["page_hash"] = _page_hash()
    data["page"] = page
    _save(vault, data)
    return _common.ok(page=page)


def _status(vault: Path, data: dict[str, Any]) -> dict[str, Any]:
    page = data.get("page") or {}
    shipped = _page_hash()
    recent = (date.today() - timedelta(days=14)).isoformat()
    closed = [{"key": c["key"], "title": c.get("title", ""), "at": str(c.get("at"))[:10], "act": c.get("act", "")}
              for c in data["closed"].values() if c.get("key") and str(c.get("at"))[:10] >= recent][-60:]
    keys = [{"key": i["key"], "title": i["title"], "kind": i["kind"]}
            for i in _collect(vault, data).values() if i["src"] == "run"]
    return _common.ok(connected=bool(page.get("slug")), page=page, page_file=str(PAGE),
                      page_update=bool(page.get("slug") and shipped and page.get("page_hash") != shipped),
                      built_at=data.get("built_at") or "", refresh=_refresh_view(data), next_run=_next_run(vault),
                      stage=_stage(vault, _focus_areas(vault, data)), routes=data["routes"], areas=data["areas"], keys=keys, closed=closed,
                      repair="In Claude, say: refresh my board")


def board(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    action = str(kwargs.get("action") or "status")
    with state.locked(vault_p, STORE_REL), state.locked(vault_p, QUEUE_REL):
        data = _load(vault_p)
        if action == "status":
            return _status(vault_p, data)
        if action == "connect":
            return _connect(vault_p, data, kwargs)
        if action == "disconnect":
            for key in ("page", "versions", "published"):
                data.pop(key, None)
            _save(vault_p, data)
            return _common.ok(disconnected=True, note="the page itself is not deleted; the owner deletes it")
        if action == "begin":
            return runs.begin(vault_p, data, kwargs)
        if action == "decide":
            return runs.decide(vault_p, data, kwargs)
        if action == "prepare":
            return _prepare(vault_p, data, kwargs)
        if action == "build":
            return _build(vault_p, data)
        if action == "published":
            versions = kwargs.get("versions")
            if not isinstance(versions, dict) or not all(isinstance(v, int) and k.split("/")[-1] in DOCS
                                                         for k, v in versions.items()):
                return _common.error("'versions' maps each document path to the version number the write returned")
            for path, version in versions.items():
                data["versions"][path] = version
                if kwargs.get("only_versions") is not True and path in data["built"]:
                    data["published"][path] = data["built"][path]
            _save(vault_p, data)
            return _common.ok(recorded=sorted(versions))
        if action == "apply":
            return _apply(vault_p, data, kwargs.get("taps"))
        if action == "settle":
            ids = {str(i) for i in kwargs.get("ids") or []}
            failed = kwargs.get("failed") or {}
            if not isinstance(failed, dict):
                return _common.error("'failed' maps a route id to one plain sentence on what went wrong")
            for row in data["routes"]:
                if row["id"] in failed:
                    row.update(attempts=int(row.get("attempts") or 0) + 1, failed_at=state.now_iso(),
                               note=_text(failed[row["id"]], 160).rstrip(".") or "it could not be finished")
            ids -= set(failed)
            before = len(data["routes"])
            data["routes"] = [r for r in data["routes"] if r["id"] not in ids]
            _save(vault_p, data)
            return _common.ok(settled=before - len(data["routes"]), open_routes=len(data["routes"]))
        if action == "refresh":
            return _refresh(vault_p, data, kwargs)
    return _common.error("action must be status, connect, disconnect, begin, decide, prepare, build, published, apply, settle or refresh")
