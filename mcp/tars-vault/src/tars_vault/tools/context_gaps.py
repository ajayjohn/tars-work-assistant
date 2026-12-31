"""context_gaps — Time-aware drift and low-input gap detector.

Also returns ``capture_start``: the date before which no calendar or capture
gap counts (the ``capture.start_date`` setting, else the install record's
``created`` date), so a new workspace does not report months of "missing"
meetings from before TARS existed.

``typed_gaps`` lists what TARS cannot see and might ask about, built from the
queue, the board's prepared day, task and focus-area notes and the journal, plus
what the caller already read and passes in ``seen``. No source is read here.
Each entry is a ready ``question`` for ``proposals(action="stage")``:

  gap        meeting_no_notes | overdue_no_evidence | unexplained_change |
             gone_quiet | sources_disagree | area_at_risk
  subject    stable name of what it is about (one question per subject)
  title, context, options, skill, person?, target?, source_item, expires
  evidence   [{text, source, at?, link?}] what was seen
  on_answer  what the answer would change
  assume     what TARS does without one
  may_ask    whether to ask it now; ``held`` says why not (daily limit, asked
             before, a kind the owner ignores or turned off, or no difference)

``typed_total`` counts them all; at most ``TYPED_LIMIT`` are returned, the ones
that may be asked first.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .. import _common, knowledge, settings, state
from ..activity_ledger import build_activity_ledger, parse_date, write_activity_ledger
from .proposals import ACTIVE, NOTHING, STORE_REL as QUEUE_REL, _names, _similar, why_not_ask

TYPED_LIMIT = 12
RANK = ("sources_disagree", "overdue_no_evidence", "meeting_no_notes", "area_at_risk", "unexplained_change", "gone_quiet")
OVERDUE_DAYS = 14   # older ones belong to the weekly "still relevant?" batch
QUIET_DAYS = 14     # a wait with no date and no word this long has gone quiet
AREA_DAYS = 14      # a deadline this close with no sign of progress for as long
MEETING_DAYS = 2    # after that nobody remembers the details


def capture_start(vault) -> str:
    """ISO date before which gaps do not count."""
    value = str(settings.get(vault, "capture.start_date").get("value") or "").strip()
    if value:
        return value[:10]
    path = vault / "_system" / "install.yaml"
    if path.is_file():
        data = _common.parse_simple_yaml(path.read_text(encoding="utf-8")) or {}
        if isinstance(data, dict) and data.get("created"):
            # Stored in UTC; an evening set-up must not count as the next day.
            try:
                return datetime.fromisoformat(str(data["created"])).astimezone().date().isoformat()
            except ValueError:
                return str(data["created"])[:10]
    return ""


# --- what TARS cannot see ------------------------------------------------------------

def _clean(value: Any) -> str:
    text = " ".join(str(value or "").split())
    if text.startswith("[[") and text.endswith("]]"):
        text = text[2:-2].split("|")[-1].split("/")[-1]
    return text


def _rows(seen: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = seen.get(key)
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else []


def _local(value: Any, now: datetime) -> datetime | None:
    try:
        found = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return found.replace(tzinfo=now.tzinfo) if found.tzinfo is None else found.astimezone(now.tzinfo)


def _day_of(value: Any, now: datetime) -> date | None:
    text = str(value or "")
    found = _local(text, now) if "T" in text else None
    return found.date() if found else parse_date(text)


def _gap(kind: str, subject: str, title: str, evidence: list[dict[str, Any]], on_answer: str, assume: str,
         today: date, **extra: Any) -> dict[str, Any]:
    proof = [{k: _clean(v) for k, v in e.items() if v} for e in evidence]
    said = [f"{e['text']} ({', '.join(v for v in (e.get('source'), e.get('at')) if v)})" for e in proof]
    return {"kind": "question", "gap": kind, "subject": subject, "title": title, "evidence": proof,
            "context": said[0] if len(said) == 1 else "\n".join(f"- {s}" for s in said), "source": proof[0].get("source", "") if proof else "",
            "source_item": f"{kind}:{subject}", "source_link": next((e["link"] for e in proof if e.get("link")), ""),
            "on_answer": on_answer, "assume": assume, "expires": (today + timedelta(days=1)).isoformat(),
            **{k: v for k, v in extra.items() if v}}


def _meetings(prepared: dict[str, Any], seen: dict[str, Any], now: datetime) -> list[dict[str, Any]]:
    """Meetings that ended in the last days: {id, title, day, at, people, brief}."""
    out, day = [], prepared.get("day") or {}
    items = prepared.get("items") or {}
    on = parse_date(day.get("date"))
    for ev in day.get("events") or [] if on else []:
        end = _local(f"{on}T{str(ev.get('end') or ev.get('start')).zfill(5)}", now)
        item = items.get(ev.get("item")) or {}
        people = list(dict.fromkeys([_clean(p) for p in [item.get("who"), *(item.get("people") or [])] if p]))
        if end and end <= now and not ev.get("clash"):
            out.append({"id": f"{on}-{ev['start']}-{ev['title']}".lower(), "title": ev["title"], "day": on, "at": ev["start"],
                        "people": people, "brief": bool(item)})
    for row in _rows(seen, "meetings"):
        start, end = _local(row.get("start"), now), _local(row.get("end") or row.get("start"), now)
        if not start or not end or end > now or not _clean(row.get("title")):
            continue
        people = [_clean(p) for p in row.get("people") or [] if _clean(p)] if isinstance(row.get("people"), list) else []
        same = next((m for m in out if m["day"] == start.date() and m["at"].zfill(5) == start.strftime("%H:%M")
                     and _similar(m["title"], row["title"], 0.5)), None)
        if same:
            same["people"] = same["people"] or people
        elif people:  # a block of the owner's own time is no meeting
            out.append({"id": str(row.get("id") or f"{start:%Y-%m-%d-%H:%M}-{row['title']}").lower(), "title": _clean(row["title"]),
                        "day": start.date(), "at": start.strftime("%H:%M"), "people": people, "brief": False})
    return [m for m in out if (now.date() - m["day"]).days <= MEETING_DAYS]


def _has_notes(vault: Path, meeting: dict[str, Any]) -> bool:
    folder = vault / "journal" / meeting["day"].strftime("%Y-%m")
    for path in folder.glob("*.md") if folder.is_dir() else []:
        fm, _ = knowledge.read_fm(path)
        if not fm or "tars/meeting" not in (fm.get("tags") or []) or parse_date(fm.get("tars-date")) != meeting["day"]:
            continue
        people = {_clean(p).lower() for p in fm.get("tars-participants") or []}
        if _similar(f"{fm.get('tars-calendar-title') or path.stem[11:].replace('-', ' ')}", meeting["title"], 0.5) \
                or people & {p.lower() for p in meeting["people"]}:
            return True
    pending = vault / "inbox" / "pending"
    return any(_similar(p.stem.replace("-", " "), meeting["title"], 0.5) for p in pending.iterdir() if p.is_file()) if pending.is_dir() else False


def _task_notes(vault: Path) -> list[dict[str, Any]]:
    out = []
    for path in sorted((vault / "tasks").rglob("*.md")) if (vault / "tasks").is_dir() else []:
        fm, _ = knowledge.read_fm(path)
        if fm and str(fm.get("tars-status") or "open") in ("open", "in-progress"):
            out.append({"ref": path.relative_to(vault).as_posix(), "title": _clean(fm.get("title") or path.stem),
                        "due": fm.get("tars-due"), "person": _clean(fm.get("tars-owner")) if fm.get("tars-category") == "delegated" else "",
                        "them": fm.get("tars-category") == "delegated", "source": "your task note"})
    return out


def _areas(vault: Path, prepared: dict[str, Any]) -> list[dict[str, Any]]:
    out, root = [], vault / "memory" / "focus-areas"
    for path in sorted(root.rglob("*.md")) if root.is_dir() else []:
        fm, _ = knowledge.read_fm(path)
        if fm and "tars/focus-area" in (fm.get("tags") or []) and str(fm.get("tars-status") or "active") == "active":
            out.append({"id": path.relative_to(vault).as_posix(), "name": _clean(fm.get("title") or path.stem.replace("-", " ")),
                        "due": parse_date(fm.get("tars-due")), "moved": parse_date(fm.get("tars-modified")), "note": True})
    for row in (prepared.get("work") or {}).get("areas") or []:
        out.append({"id": row["id"], "name": row["name"], "due": parse_date(row.get("due")), "moved": None, "note": False})
    return out


def typed_gaps(vault: Path, seen: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Every gap, best first, each marked ``may_ask``. Takes no lock and writes nothing."""
    from .board import _rel_key

    seen, now = seen if isinstance(seen, dict) else {}, settings.owner_now(vault)
    today, start = now.date(), parse_date(capture_start(vault)) or date.min
    board, queue = state.load(vault / "_system" / "board.json"), state.load(vault / QUEUE_REL)
    board, queue = board if isinstance(board, dict) else {}, queue if isinstance(queue, dict) else {}
    queue = {**queue, "items": [i for i in queue.get("items") or [] if isinstance(i, dict)]}
    prepared = board.get("prepared") or {}
    entries = [i for i in queue["items"] if i.get("status") in ACTIVE]
    listed = {str(t.get("id")): t for t in _rows(seen, "tasks")}
    activity = seen.get("activity") if isinstance(seen.get("activity"), dict) else {}
    in_hand = {str(r.get(k)) for r in board.get("routes") or [] for k in ("item", "ref")}  # a tap is being worked on
    in_hand |= {k for k, until in (board.get("until") or {}).items() if str(until) > today.isoformat()}  # the owner said later
    found: list[dict[str, Any]] = []

    known = {_clean(p).lower() for p in [settings.get(vault, "org.manager").get("value"),
                                         *(settings.get(vault, "people.one_on_one").get("value") or [])] if p}
    busy = known | {_clean(e.get("person")).lower() for e in entries if e.get("person")}
    for m in _meetings(prepared, seen, now):
        if m["day"] < start or _has_notes(vault, m):
            continue
        who = f" with {', '.join(m['people'][:3])}" if m["people"] else ""
        row = _gap("meeting_no_notes", m["id"], f"Anything to keep from \"{m['title']}\" on {m['day']}?",
                   [{"text": f"{m['title']}{who} was on your calendar at {m['at']}. I see no notes or follow-ups", "source": "calendar",
                     "at": str(m["day"])}],
                   "File what you say as the meeting's notes and track any follow-up", "nothing needs following up", today,
                   skill="meeting", person=m["people"][0] if len(m["people"]) == 1 else "")
        if not m["brief"] and not busy & {p.lower() for p in m["people"]}:
            row["held"] = "nothing is open with these people, so an answer would change nothing"
        found.append(row)

    promised = [{**e, "ref": e["id"], "them": e.get("owed_by") == "them"} for e in entries if e.get("kind") == "task" and e.get("status") == "tracked"]
    for task in promised + _task_notes(vault):
        there = listed.get(str(task.get("external_id") or "")) or {}
        due = parse_date(task.get("due"))
        if there.get("done") is True or {task["ref"], _rel_key(task["ref"]), str(task.get("external_id") or "")} & (in_hand - {"", "None"}):
            continue
        person, title = _clean(task.get("person")), _clean(task.get("title"))
        link = {"link": task.get("source_link")}
        other = parse_date(there.get("due"))
        if due and other and other != due:
            found.append(_gap("sources_disagree", task["ref"], f"Which date is right for \"{title}\"?",
                              [{"text": f"Due {due}", "source": _clean(task.get("source")) or "your list", **link},
                               {"text": f"Due {other}", "source": "task system"}],
                              "Use the date you give", f"the task system's date, {other}, is right", today,
                              skill="tasks", person=person, options=[str(due), str(other)]))
        elif due and 0 < (today - due).days <= OVERDUE_DAYS:
            saw = f"I see nothing from {person or 'them'} about it" if task["them"] else "I see nothing that shows it went out"
            found.append(_gap("overdue_no_evidence", task["ref"], f"Did \"{title}\" happen?",
                              [{"text": f"It was due {due}. {saw}", "source": _clean(task.get("source")) or "your list",
                                "at": str(due), **link}],
                              "Close it, or keep it on your list", "it is still open", today, skill="tasks", person=person))
        elif task["them"] and not due:
            last = max(filter(None, (_day_of(task.get("staged_at"), now), _day_of(activity.get(task["ref"]) or activity.get(person), now))),
                       default=None)
            if last and QUIET_DAYS <= (today - last).days <= QUIET_DAYS * 3:
                found.append(_gap("gone_quiet", task["ref"], f"Is \"{title}\" still coming from {person or 'them'}?",
                                  [{"text": f"I see nothing about it since {last}", "source": _clean(task.get("source")) or "your list",
                                    "at": str(last), **link}],
                                  "Draft a nudge, or stop waiting for it", "you are still waiting, with no date", today,
                                  skill="tasks", person=person))

    by_ref = {e["id"]: e for e in entries}
    changes = _rows(seen, "changes")
    for key, item in (prepared.get("items") or {}).items():
        entry = by_ref.get(str(item.get("ref") or key))
        was, new = parse_date((entry or {}).get("due")), parse_date(item.get("due"))
        if was and new and was != new and not (item.get("body") or item.get("change")):
            changes.append({"subject": entry["id"], "title": entry["title"], "field": "date", "old": str(was), "new": str(new),
                            "source": entry.get("source") or "your list", "at": str(item.get("at") or "")[:10], "person": entry.get("person")})
    for c in changes:
        title = _clean(c.get("title") or c.get("subject"))
        if c.get("reason") or not title or not c.get("new"):
            continue
        what = _clean(c.get("field")) or "detail"
        found.append(_gap("unexplained_change", _clean(c.get("subject")) or title, f"Why did the {what} of \"{title}\" change?",
                          [{"text": f"It went from {_clean(c.get('old')) or 'unknown'} to {_clean(c['new'])}. I see no reason given",
                            "source": _clean(c.get("source")) or "calendar", "at": c.get("at"), "link": c.get("link")}],
                          "Keep the reason with it, and adjust what depends on it", f"the new {what} stands", today,
                          person=_clean(c.get("person")), options=[NOTHING]))

    for c in _rows(seen, "conflicts"):
        claims = [x for x in c.get("claims") or [] if isinstance(x, dict) and x.get("text")] if isinstance(c.get("claims"), list) else []
        title = _clean(c.get("title") or c.get("subject"))
        if len(claims) < 2 or not title:
            continue
        newest = max(claims, key=lambda x: str(x.get("at") or ""))
        found.append(_gap("sources_disagree", _clean(c.get("subject")) or title, f"Which is right about \"{title}\"?",
                          [{k: x.get(k) for k in ("text", "source", "at", "link")} for x in claims[:4]],
                          "Use what you say from now on", f"the newest one: {_clean(newest['text'])}", today,
                          person=_clean(c.get("person")), options=[_clean(x["text"])[:200] for x in claims[:4]]))
    for e in entries:
        if e.get("kind") == "confirm" and e.get("old") and e.get("new"):
            row = _gap("sources_disagree", str(e.get("target") or e["id"]), e["title"],
                       [{"text": e["old"], "source": e.get("old_source"), "at": e.get("old_at")},
                        {"text": e["new"], "source": e.get("new_source"), "at": e.get("new_at")}],
                       e.get("on_answer") or "Update the note", "the note stays as it is", today, person=_clean(e.get("person")))
            found.append({**row, "held": "already waiting as a confirmation"})

    statuses = board.get("areas") or {}
    for area in _areas(vault, prepared):
        said = _day_of((statuses.get(area["id"]) or {}).get("at"), now)
        touched = [_day_of(i.get(k), now) for i in queue["items"] for k in ("staged_at", "resolved_at")
                   if i.get("area") and i.get(k) and str(i["area"]).lower() in (area["name"].lower(), area["id"].lower())]
        last = max(filter(None, [said, area["moved"], _day_of(activity.get(area["id"]) or activity.get(area["name"]), now), *touched]), default=None)
        if area["due"] and -OVERDUE_DAYS <= (area["due"] - today).days <= AREA_DAYS and (not last or (today - last).days >= AREA_DAYS):
            seen_last = f"I see no movement since {last}" if last else "I see no sign of progress"
            found.append(_gap("area_at_risk", area["id"], f"Is \"{area['name']}\" on course for {area['due']}?",
                              [{"text": f"It is due {area['due']}. {seen_last}", "source": "focus area", "at": str(last or "")}],
                              "Set its status and prepare what is missing", "progress is unknown, and TARS says so", today,
                              skill="initiative", target=area["id"] if area["note"] else "",
                              options=["On course", "At risk", "The date moved"]))
        elif area["note"] and last and QUIET_DAYS * 2 <= (today - last).days <= QUIET_DAYS * 4:
            found.append(_gap("gone_quiet", area["id"], f"Is \"{area['name']}\" still active?",
                              [{"text": f"I see nothing new on it since {last}", "source": "focus area", "at": str(last)}],
                              "Keep it, pause it or close it", "it is still active", today, skill="initiative",
                              target=area["id"], options=["Still active", "Pause it", "It's finished"]))

    found.sort(key=lambda g: RANK.index(g["gap"]))
    limit = int(settings.get(vault, "questions.per_day").get("value") or 0)
    picked: list[dict[str, Any]] = []
    for g in found:
        g["held"] = g.get("held") or why_not_ask(vault, queue, g)
        if not g["held"] and any(_names(g) & _names(p) for p in picked):
            g["held"] = "another question about the same person or subject comes first"
        if not g["held"]:
            picked.append(g)
    asked = sum(1 for i in queue["items"] if i.get("gap") and _day_of(i.get("staged_at"), now) == today)
    for g in picked[max(0, limit - asked):]:
        g["held"] = f"daily limit of context questions ({limit}) reached"
    for g in found:
        g["may_ask"] = not g["held"]
        if not g["held"]:
            del g["held"]
    return sorted(found, key=lambda g: not g["may_ask"])


def context_gaps(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        stale_days = max(1, int(kwargs.get("stale_days", 30)))
    except (TypeError, ValueError):
        stale_days = 30
    try:
        transcript_gap_days = max(1, int(kwargs.get("days_without_transcript", 30)))
    except (TypeError, ValueError):
        transcript_gap_days = 30

    vault_p = _common.resolve_vault_path(vault)
    ledger = build_activity_ledger(
        vault_p,
        stale_days=stale_days,
        transcript_gap_days=transcript_gap_days,
    )
    write_activity_ledger(vault_p, ledger)
    typed = typed_gaps(vault_p, kwargs.get("seen"))
    return _common.ok(
        generated_at=ledger.get("generated_at"),
        last=ledger.get("last"),
        gaps=ledger.get("context_gaps"),
        overdue_tasks=ledger.get("tasks", {}).get("overdue", []),
        inbox=ledger.get("inbox"),
        capture_start=capture_start(vault_p),
        typed_gaps=typed[:TYPED_LIMIT],
        typed_total=len(typed),
    )
