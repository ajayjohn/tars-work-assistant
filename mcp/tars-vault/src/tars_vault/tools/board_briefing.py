"""The day's briefing note, written from what the board run prepared.

A board run writes the day once, with ``board(action="prepare")``. ``render``
turns that into the body of the daily briefing note, so no model writes the same
day a second time. It reads the workspace and changes nothing; the caller saves
the text with ``create_note``.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")
GROUPS = (("question", "question"), ("confirm", "confirmation"), ("task", "task proposal"), ("discussion", "discussion point"))
SOURCE_STATE = {"ok": "read", "partial": "read in part", "missing": "not read"}


def _line(value: Any) -> str:
    """One plain line. A note link becomes its name: a guessed link would point nowhere."""
    text = LINK.sub(lambda m: (m.group(2) or m.group(1)).split("/")[-1], str(value or ""))
    return " ".join(text.split())


def _end(text: str) -> str:
    return text if not text or text[-1] in ".!?…:" else text + "."


def _first_line(item: dict[str, Any]) -> str:
    """The shortest thing that says why an item matters."""
    body = item.get("body") or []
    return _line(item.get("sub") or item.get("why") or (str(body[0]).split("\n")[0] if body else ""))


def _story(item: dict[str, Any]) -> list[str]:
    out = [f"   - {_line(part)}" for text in item.get("body") or [] for part in str(text).split("\n") if part.strip()]
    out += [f"   - {_line(label)}: {_line(text)}" for label, text in item.get("facts") or []]
    out += [f"   - [{_line(link['label'])}]({link['url']})" for link in item.get("links") or []]
    return out


def _task(n: int, item: dict[str, Any], today: str) -> list[str]:
    who = f" ({_line(item['who'])})" if item.get("who") else ""
    due = str(item.get("due") or "")
    when = f", due {due}" + (" (overdue)" if re.match(r"\d{4}-\d\d-\d\d", due) and due[:10] < today else "") if due else ""
    why = _first_line(item)
    return [f"{n}. **{_line(item['title'])}**{who}{when}" + (f": {_end(why)}" if why else "")]


def render(vault: Path, data: dict[str, Any], day: str) -> str:
    """Markdown body for ``day`` (ISO), or "" when no run prepared that day."""
    from . import board as page
    from .proposals import STORE_REL as QUEUE_REL
    from .. import state

    prepared = data.get("prepared") or {}
    shape = prepared.get("day") or {}
    if not shape or shape.get("date") != day:
        return ""
    gone: set[str] = set()
    items = page._collect(vault, data, gone)  # what the owner closed is already left out
    names = {name: i for i in items.values() for name in (i["id"], i.get("key"), i.get("ref"), *i.get("names", ())) if name}
    order = {k: v.get("n", 0) for k, v in (prepared.get("items") or {}).items()}
    ranked = sorted(items.values(), key=lambda i: (order.get(i.get("key"), 10**9), str(i.get("due") or "9999")))
    postponed = {i for i, until in (data.get("until") or {}).items() if str(until) > day}
    ranked = [i for i in ranked if i["id"] not in postponed]
    lines = [f"# Daily briefing, {day} ({date.fromisoformat(day):%A})", ""]
    if shape.get("title"):
        lines += [f"**{_end(_line(shape['title']))}**" + (f" {_end(_line(shape['sub']))}" if shape.get("sub") else ""), ""]

    def section(title: str, rows: list[str]) -> None:
        if rows:
            lines.extend([f"## {title}", "", *rows, ""])

    schedule, briefed = [], set()
    for ev in shape.get("events") or []:
        item = names.get(ev.get("item") or "")
        clash = " (clash)" if ev.get("clash") and ev.get("item") not in gone else ""
        schedule.append(f"- {ev['start']} to {ev['end']}: {_line(ev['title'])}{clash}")
        if item and item["id"] not in briefed and item["kind"] in ("meeting", "clash"):
            briefed.add(item["id"])
            schedule += _story(item)
    for item in sorted((i for i in ranked if i["kind"] == "meeting" and i["id"] not in briefed), key=lambda i: str(i.get("time") or "99")):
        schedule += [f"- {item['time'] + ': ' if item.get('time') else ''}{_line(item['title'])}", *_story(item)]
    section("Schedule", schedule)

    def soon(item: dict[str, Any]) -> bool:
        due = str(item.get("due") or "")
        return item.get("section") == "first" or item["kind"] == "clash" or bool(re.match(r"\d{4}-\d\d-\d\d", due) and due[:10] <= day)

    asks = [i for i in ranked if i["kind"] == "question" and i["src"] == "queue"]
    work = [i for i in ranked if i not in asks and i["kind"] != "meeting" and i["id"] not in briefed and not i.get("raise")
            and i.get("section") != "meeting"]
    first = [i for i in work if soon(i) and (i["owed_by"] != "them" or i.get("section") == "first")]
    first.sort(key=lambda i: i.get("section") != "first")
    then = [i for i in work if i not in first and i.get("section") in ("later", "ahead")]
    section("Priorities", [row for n, i in enumerate(first[:8], 1) for row in _task(n, i, day) + ([f"   - {_line(l['label'])}: {l['url']}" for l in i.get("links") or []])])
    section("If there is time", [row for n, i in enumerate((first[8:] + then)[:8], 1) for row in _task(n, i, day)])
    late = [i for i in work if i not in first and i["owed_by"] == "them" and soon(i)]
    section("Waiting on others", [row for n, i in enumerate(late[:8], 1) for row in _task(n, i, day)])

    people = []
    for person in prepared.get("people") or []:
        name = _line(person["name"])
        points = [_line(t) for t in person.get("raise") or []]
        points += [_line(i["title"]) for i in ranked if i.get("raise") and _line(i.get("who")).lower() == name.lower()]
        people.append(f"- **{name}**" + (f": {_end(_line(person['line']))}" if person.get("line") else ""))
        people += [f"   - Raise: {p}" for p in dict.fromkeys(points)]
    section("People", people)
    section("Changed", [f"- {_line(m['title'])}" + (f": {_end(_line(m['line']))}" if m.get("line") else "") for m in shape.get("moved") or []])
    section("Ahead", [f"- {a['date']}: {_line(a['title'])}" + (f". {_end(_line(a['line']))}" if a.get("line") else "")
                      for a in shape.get("ahead") or [] if a["date"] > day])

    queue = state.load(vault / QUEUE_REL)
    waiting = [e for e in (queue.get("items") or [] if isinstance(queue, dict) else []) if e.get("status") == "open"]
    counts = [(sum(1 for e in waiting if e.get("kind") == kind), word) for kind, word in GROUPS]
    if waiting:
        top = [f"- {_line(i['title'])}" for i in asks[:3]]
        section("Pending on you", [", ".join(f"{n} {word}{'' if n == 1 else 's'}" for n, word in counts if n)
                                   + ". Say \"what's pending\" to answer.", *([""] + top if top else [])])
    notes = [i for i in (queue.get("insights") or [] if isinstance(queue, dict) else []) if i.get("day") == day and not i.get("dismissed_at")]
    section("Worth knowing", [row for i in notes for row in (
        f"- **{_line(i['title'])}** Next: {_end(_line(i['next']))}",
        *(f"   - {_line(e['text'])} ({_line(e['source'])}{', ' + _line(e['at']) if e.get('at') else ''})" for e in i.get("evidence") or []))])
    sources = [f"- {_line(s['name'])}: {SOURCE_STATE.get(s.get('state'), 'read')}" + (f". {_end(_line(s['note']))}" if s.get("note") else "")
               for s in shape.get("sources") or []]
    section("Sources", sources)
    clean, _ = page._redactor(vault)
    return clean("\n".join(lines).rstrip() + "\n")
