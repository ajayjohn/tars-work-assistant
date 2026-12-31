"""Behind the day board: what needs the owner, what changed, and what came of each tap.

Used by ``board``. Nothing here reads a provider or writes a note. The parts:

  review      one short list of what needs the owner, each with why it is there
  changes     when an item was new, and which fact moved since (never wording)
  receipts    each tap from saved to done, failed or changed
  replies     answers to questions the owner asked on an item
  history     past answers and results, searchable on the page
  preferences the few settings the page may change, and what TARS has learned
  coverage    each source, its scope and its last complete read
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .. import knowledge, settings, state
from .proposals import _similar, clip

HISTORY_KEPT, HISTORY_SHOWN, HISTORY_CHARS = 500, 300, 180_000
RECEIPTS_KEPT, SHOWN_KEPT = 300, 1500
REPLIES_KEPT, REPLY_LIMIT = 6, 1500
RESULT_KINDS = {"meeting", "briefing", "create", "initiative", "maintain", "answer"}
# What the owner is told about, besides a "change" line a run supplies with evidence.
WATCHED = ("due", "who", "owed_by", "time", "options")
LEARNED = {"_system/user-model.md": "About you", "_system/working-agreement.md": "How you work together"}
GAP_WORDS = {"meeting_no_notes": "Meetings without notes", "overdue_no_evidence": "Promises past their date",
             "unexplained_change": "Changes without a reason", "gone_quiet": "Things that went quiet",
             "sources_disagree": "Sources that disagree", "area_at_risk": "Focus areas at risk"}
# key -> (label, help, [(value, label)]). The page may set these and nothing else.
PREFS: dict[str, tuple[str, str, list[tuple[Any, str]]]] = {
    "board.review_limit": ("Items in your review", "The rest waits under \"If you have time\"", [(5, "5"), (7, "7"), (10, "10")]),
    "tasks.tracking": ("Clear tasks", "Anything unclear always waits for your yes",
                       [("auto", "Track without asking"), ("ask", "Ask first")]),
    "questions.per_day": ("Questions about things TARS can't see", "At most this many a day", [(0, "None"), (1, "1"), (3, "3")]),
    "questions.ask_at": ("Ask them from", "In one card at the end of your day", [("12:00", "12:00"), ("16:00", "16:00"), ("18:00", "18:00")]),
    "insights.per_day": ("\"Worth knowing\" notes", "At most this many a day", [(0, "None"), (1, "1"), (2, "2")]),
    "board.auto_runs_per_day": ("Runs TARS may start by itself", "Refresh always works", [(0, "None"), (3, "3"), (6, "6"), (10, "10")]),
}


def _text(value: Any, limit: int = 300) -> str:
    return " ".join(str(value or "").split())[:limit]


def day_of(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value or "").strip()[:10])
    except ValueError:
        return None


def short(day: date) -> str:
    return day.isoformat()  # the page writes it the way the owner's device does


# --- changes -----------------------------------------------------------------------

def _facts(item: dict[str, Any]) -> dict[str, Any]:
    return {k: [o["label"] for o in item.get("options") or []] if k == "options" else item.get(k) or "" for k in WATCHED}


def quiet(data: dict[str, Any], ident: str) -> None:
    """The owner changed this item: the next build takes it as known, not as news."""
    if ident in data["shown"]:
        data["shown"][ident]["quiet"] = True


def track_changes(data: dict[str, Any], items: dict[str, dict[str, Any]]) -> None:
    """Note when each item first showed and which fact moved. Same facts leave the record alone."""
    now, shown = state.now_iso(), data["shown"]
    for ident, item in items.items():
        facts, change = _facts(item), _text(item.get("change"), 200)
        row = shown.get(ident)
        if row is None:
            shown[ident] = {"new_at": now, "facts": facts, "change": change}
        else:
            moved = [[k, row["facts"].get(k) or "", facts[k]] for k in WATCHED if (row["facts"].get(k) or "") != (facts[k] or "")]
            told = change if change and change != row.get("change") else ""
            if (moved or told) and not row.pop("quiet", None):
                row["changed"] = {"at": now, "what": [m for m in moved if m[0] != "options"],
                                  "line": told or ("The choices changed" if [m for m in moved if m[0] == "options"] else "")}
            elif moved:
                row.pop("changed", None)
            row.update(facts=facts, change=change or row.get("change", ""))
        row = shown[ident]
        item["new_at"] = row["new_at"]
        if row.get("changed"):
            item["changed"] = row["changed"]
    for old in [k for k in shown if k not in items and not k.startswith("area:")][:max(0, len(shown) - SHOWN_KEPT)]:
        del shown[old]


def track_area(data: dict[str, Any], area: dict[str, Any]) -> None:
    """What a focus area gained since the last run, for "since you last looked"."""
    lines = [*area["sees"], *(x["text"] for k in ("next", "blockers", "decisions") for x in area[k])]
    row = data["shown"].get("area:" + area["id"])
    if row is None:
        row = data["shown"]["area:" + area["id"]] = {"new_at": state.now_iso(), "facts": {}, "lines": lines}
    fresh = [x for x in lines if x not in row["lines"]]
    if fresh:
        row["changed"] = {"at": state.now_iso(), "line": fresh[0]}
    row["lines"] = lines
    if row.get("changed"):
        area["changed"] = row["changed"]


# --- the review --------------------------------------------------------------------

def is_late(item: dict[str, Any], today: date) -> bool:
    due = day_of(item.get("due"))
    return due is not None and due < today


def why_now(item: dict[str, Any], today: date) -> str:
    """One short reason. An item without one does not belong in the review."""
    due, theirs, who = day_of(item.get("due")), item.get("owed_by") == "them", item.get("who") or "Someone"
    if item.get("blocks"):
        return f"{who if theirs else 'This'} holds up {item['blocks']}"
    if theirs and is_late(item, today):
        return f"{who} is late: due {short(due)}"
    if item.get("why"):
        return item["why"]
    if is_late(item, today):
        return f"Was due {short(due)}"
    if due == today:
        return "Due today"
    if item.get("kind") == "question":
        if item.get("old") or item.get("new"):
            return "Two sources disagree"
        return "TARS checks before saving it" if item.get("ask") == "confirm" else "TARS needs your answer to go on"
    if item.get("kind") == "clash":
        return "Two things at the same time"
    if item.get("proposed"):
        return "New: say if TARS should track it"
    if due:
        return f"Due {short(due)}"
    return "Someone is waiting" if item.get("who") else "First on today's list"


def compose_review(items: dict[str, dict[str, Any]], first: list[str], quick: list[str], meetings: list[str],
                   limit: int, today: date) -> tuple[list[dict[str, str]], list[str]]:
    """(the review, what did not fit). One matter shows once, however many lists hold it."""
    keep = min(len(quick), 2)  # questions always get a place
    order = first[:max(0, limit - keep)] + quick
    order += [i for i in first if i not in order]
    out: list[dict[str, str]] = []
    left: list[str] = []
    for ident in order:
        item = items[ident]
        same = any(r["id"] == ident or (items[r["id"]].get("who") == item.get("who") and item.get("who")
                                        and items[r["id"]]["kind"] != "question" and item["kind"] != "question"
                                        and _similar(items[r["id"]]["title"], item["title"], 0.8)) for r in out)
        if ident in meetings or same or len(out) >= limit:
            left.append(ident)
            continue
        out.append({"id": ident, "why": why_now(item, today)})
    return out, left


# --- later -------------------------------------------------------------------------

def until_day(value: str, today: date, meeting: date | None) -> date:
    """The day an item comes back: tomorrow, next week, a date, or in time for a meeting."""
    if value == "week":
        return today + timedelta(days=7 - today.weekday())
    if value == "meeting" and meeting and meeting > today:
        return max(today + timedelta(days=1), meeting - timedelta(days=1))
    given = day_of(value)
    return given if given and given > today else today + timedelta(days=1)


# --- receipts, replies and history -------------------------------------------------

def receipt(data: dict[str, Any], tap: dict[str, Any], state_: str, title: str = "", item: str = "", note: str = "") -> None:
    data["receipts"][str(tap["id"])] = {
        "state": state_, "act": str(tap.get("act") or ""), "item": item, "title": _text(title, 160), "at": state.now_iso(),
        **({"note": _text(note, 200)} if note else {}), **({"group": _text(tap["group"], 64)} if tap.get("group") else {})}
    for old in list(data["receipts"])[:-RECEIPTS_KEPT]:
        del data["receipts"][old]


def progress(data: dict[str, Any], items: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """What the owner asked for and does not have yet, plus answers that belong to no item."""
    recent = (datetime.now().astimezone() - timedelta(days=2)).isoformat()
    out = []
    for ident, row in data["receipts"].items():
        if row["state"] in ("working", "failed") or (str(row["at"]) >= recent and (
                (row["state"] == "changed" and row["item"] in items) or (row["state"] == "done" and row.get("reply") and row["item"] not in items))):
            out.append({"id": ident, **{k: row[k] for k in ("state", "act", "item", "title", "at", "note", "reply") if row.get(k)}})
    rank = {"failed": 0, "changed": 1, "done": 2, "working": 3}
    return sorted(out, key=lambda r: (rank[r["state"]], r["at"]))[:20]


def _web(url: Any) -> str:
    return str(url).strip() if re.match(r"^https://[^\s\"'<>]+$", str(url or "").strip()) else ""


def _claude(url: Any) -> str:
    return _web(url) if re.match(r"^https://claude\.ai/", str(url or "").strip()) else ""


def add_reply(data: dict[str, Any], route: dict[str, Any], raw: Any, links: Any) -> dict[str, Any]:
    """Keep an answer on its item, on the receipt and in the history."""
    raw = raw if isinstance(raw, dict) else {"text": raw}
    row = {"at": state.now_iso(), "q": _text(route.get("value"), 300), "a": clip(raw.get("text"), REPLY_LIMIT),
           "links": links(raw.get("links")), "run": _claude(raw.get("run_link"))}
    row = {k: v for k, v in row.items() if v}
    if route.get("item"):
        rows = data["replies"].pop(route["item"], [])
        data["replies"][route["item"]] = (rows + [row])[-REPLIES_KEPT:]
        for old in list(data["replies"])[:-HISTORY_KEPT]:
            del data["replies"][old]
    add_history(data, "answer", route.get("title") or row.get("q") or "Your request", row.get("a", ""), item=route.get("item"),
                person=route.get("who") or route.get("person"), url=row.get("run") or (row.get("links") or [{}])[0].get("url"), q=row.get("q"))
    return row


def add_history(data: dict[str, Any], kind: str, title: Any, line: Any, **extra: Any) -> dict[str, Any]:
    row = {"at": state.now_iso(), "type": kind, "title": _text(title, 160), "line": clip(line, REPLY_LIMIT),
           **{k: _text(extra[k], 300) for k in ("item", "person", "area", "q") if extra.get(k)}}
    if _web(extra.get("url")):
        row["url"] = _web(extra["url"])
    data["history"] = (data["history"] + [row])[-HISTORY_KEPT:]
    return row


def history_doc(data: dict[str, Any], entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Answers and results TARS kept, with what the owner closed. Newest first, within a size limit."""
    words = {"done": "Done", "handled": "Handled", "dismissed": "Not needed", "answered": "Answered", "discussed": "Discussed",
             "promoted": "Added to your tasks", "assumed": "No answer, so TARS assumed"}
    rows = [dict(r) for r in data["history"]]
    for e in entries:
        if e.get("resolved_at") and e["status"] in words:
            said = e.get({"answered": "answer", "assumed": "assumed"}.get(e["status"], "note"))
            rows.append({"at": e["resolved_at"], "type": "closed", "title": _text(e["title"], 160), "person": _text(e.get("person"), 80),
                         "area": _text(e.get("area"), 90), "line": words[e["status"]] + (f": {_text(said, 300)}" if said else "")})
    out, size = [], 0
    for row in sorted(rows, key=lambda r: str(r["at"]), reverse=True)[:HISTORY_SHOWN]:
        row = {k: v for k, v in row.items() if v}
        size += len(json.dumps(row, ensure_ascii=False))
        if size > HISTORY_CHARS:
            break
        out.append(row)
    return {"entries": out, "more": len(out) < len(rows)}


# --- preferences and what TARS learned ---------------------------------------------

def prefs(vault: Path) -> list[dict[str, Any]]:
    found = settings.get(vault).get("value") or {}
    out = []
    for key, (label, note, options) in PREFS.items():
        if key not in found:
            continue
        now = found[key]
        rows = options if any(v == now for v, _ in options) else [*options, (now, str(now))]
        out.append({"key": key, "label": label, "note": note, "value": now, "options": [{"value": v, "label": t} for v, t in rows]})
    return out


def set_pref(vault: Path, key: str, raw: str) -> str:
    """Write one preference. Returns "" or why not."""
    if key not in PREFS:
        return "That setting can't be changed from the board"
    try:
        value = json.loads(raw)
    except ValueError:
        value = raw
    if not any(v == value and type(v) is type(value) for v, _ in PREFS[key][2]):
        return "That is not one of the choices"
    return _text(settings.write(vault, key, value, set_by="owner, on the board").get("error"), 200)


def learned(vault: Path, forgotten: dict[str, Any]) -> list[dict[str, str]]:
    """The lines of the profiles the owner agreed to, one by one."""
    out = []
    for rel, group in LEARNED.items():
        path = vault / rel
        fm, body = knowledge.read_fm(path) if path.is_file() else ({}, "")
        if not fm or not fm.get("tars-last-confirmed"):
            continue  # the shipped text, not something learned
        for line in str(body).splitlines():
            line = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line).strip()
            if len(line) < 4 or line.startswith(("#", "<", "---", "```")):
                continue
            ident = "learned:" + hashlib.sha1(f"{rel}|{line}".encode()).hexdigest()[:12]
            if ident not in forgotten:
                out.append({"id": ident, "group": group, "text": _text(line, 300), "ref": rel})
    return out[:40]


# --- background and coverage -------------------------------------------------------

def background(vault: Path, names: list[str]) -> dict[str, dict[str, str]]:
    """The summary line of each person's note, with its date. Flagged notes stay out."""
    wanted, out, root = {n.lower() for n in names if n}, {}, vault / "memory" / "people"
    for path in sorted(root.rglob("*.md")) if wanted and root.is_dir() else []:
        fm, _ = knowledge.read_fm(path)
        if not fm or fm.get("tars-has-flagged-content") is True or not fm.get("tars-summary"):
            continue
        known = {path.stem.replace("-", " ").lower(), str(fm.get("title") or "").lower(),
                 *(str(a).lower() for a in fm.get("aliases") or [] if isinstance(a, str))}
        for name in wanted & known:
            out[name] = {"text": _text(fm["tars-summary"], 280), "at": str(day_of(fm.get("tars-modified")) or "")}
    return out


def note_source(data: dict[str, Any], name: str, state_: str, note: str = "") -> None:
    """The last try and the last complete read are two facts; a failure never hides the second."""
    key, now = _text(name, 40), state.now_iso()
    same = next((k for k in data["sources"] if k.lower() == key.lower()), key)
    row = data["sources"].setdefault(same, {})
    row.update(state=state_, tried_at=now, note=_text(note, 160))
    if state_ == "ok":
        row["ok_at"] = now


def coverage(vault: Path, data: dict[str, Any], setup: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """What TARS watches: each source as last read, the tools still missing, and what no tool can show."""
    rows = [{"name": name[:1].upper() + name[1:], **{k: v for k, v in row.items() if v}} for name, row in sorted(data["sources"].items())]
    scope = [_text(s, 60) for s in settings.get(vault, "messages.scope").get("value") or []]
    if scope:
        rows.append({"name": "Chats TARS may read", "state": "scope", "note": ", ".join(scope)[:300]})
    read = {n.lower().rstrip("s") for n, row in data["sources"].items() if row.get("ok_at")}  # it was read, so it is connected
    for tool in (setup or {}).get("tools") or []:
        if str(tool["label"]).lower().rstrip("s") in read:
            continue
        if tool["status"] in ("missing", "broken", "needs_you"):
            rows.append({"name": _text(tool["label"], 60).capitalize(), "state": "missing", "note": _text(tool["evidence"], 160),
                         "say": _text(tool["say"], 120)})
    rows.append({"name": "Calls and talks in person", "state": "unseen",
                 "note": _text(settings.get(vault, "questions.outside").get("value"), 200) or "TARS sees them only when you add a note"})
    return rows
