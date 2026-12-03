"""sweep_state — Plumbing for the unattended sweep: watermarks, read budget,
triage and health. The skill decides what matters; this tool enforces limits.

Actions:
  start    {mode?: attended|unattended} -> run_id, watermarks per source, caps,
           read budget left (per run, per day), declared message scopes.
  triage   {kind: message|intake, items: [...]} -> a decision per item.
           message: ``read`` (body worth reading), ``metadata`` (decide from
           sender/subject/snippet only), or ``skip`` (bulk, notification,
           announcement, copy-only, outside a declared scope). Sender relevance
           comes from settings (internal domains, manager, one-to-one people)
           and from ``recent_correspondents`` the caller passes in.
           intake: ``note`` (short; extract facts and proposals) or
           ``transcript`` (hand the whole item to the meeting workflow).
  spend    {run_id, source, conversation_id} -> allowed true/false. Call before
           every body read. One read per conversation per run; hard per-run and
           per-day limits from ``mail.read_budget``. When it says no, do not read.
  finish   {run_id, watermarks: {source: iso}, health: {source: ok|error|unresolved|skipped},
           counts: {...}} -> persists watermarks and health in
           ``_system/sweep-state.json``.
  status   -> last run, watermarks, health, budget used today.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .. import _common, settings, state
from ..telemetry import append_event
from . import extension_common as ext

STATE_REL = "_system/sweep-state.json"
BULK_SENDER = re.compile(
    r"^(no-?reply|do-?not-?reply|notifications?|notify|alerts?|mailer-daemon|postmaster|newsletters?|"
    r"news|digest|marketing|updates|bounce[s]?|automated|system)([+._-].*)?@", re.I)
BULK_HEADERS = ("list-unsubscribe", "list-id")
ANNOUNCE_SUBJECT = re.compile(r"^\s*\[?(announcement|newsletter|all[- ]hands|fyi:? all|reminder:? all)\b", re.I)
ANNOUNCE_WORD = re.compile(r"\bannouncements?\b", re.I)
# Distribution lists addressed instead of people (all-staff@, everyone@, ...).
LIST_RECIPIENT = re.compile(r"^(all|everyone|staff|company|all[-_.]?(staff|employees|company|hands|team|users))@", re.I)
SPEAKER_LINE = re.compile(r"^\s*(\[?\d{1,2}:\d{2}(:\d{2})?\]?\s*)?[A-Z][\w .'-]{1,40}:\s", re.M)
TIMESTAMP_LINE = re.compile(r"^\s*\[?\d{1,2}:\d{2}(:\d{2})?\]?", re.M)
ANNOUNCE_RECIPIENTS = 25


def _state(vault: Path) -> dict[str, Any]:
    data = state.load(vault / STATE_REL)
    data.setdefault("watermarks", {})
    data.setdefault("health", {})
    data.setdefault("runs", {})
    data.setdefault("budget", {})
    return data


def _setting(vault: Path, key: str) -> Any:
    return settings.get(vault, key).get("value")


def _today() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d")


def _budget(vault: Path, data: dict[str, Any]) -> dict[str, Any]:
    budget = data["budget"]
    if budget.get("day") != _today():
        budget.clear()
        budget.update({"day": _today(), "reads": 0})
    return budget


def message_scopes(vault: Path) -> list[str]:
    scopes: list[str] = []
    for manifest in ext.enabled_extension_manifests(vault):
        provides = manifest.get("provides")
        if isinstance(provides, dict) and isinstance(provides.get("messages"), dict):
            scopes.extend(str(s) for s in ext._list(provides["messages"].get("scope")))
    return scopes


def _start(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    data = _state(vault)
    cutoff = datetime.now().astimezone() - timedelta(days=2)
    for rid in list(data["runs"]):
        try:
            if datetime.fromisoformat(data["runs"][rid]["started_at"]) < cutoff:
                data["runs"].pop(rid)
        except (KeyError, ValueError):
            data["runs"].pop(rid)
    run_id = uuid.uuid4().hex[:12]
    mode = str(kwargs.get("mode") or "unattended")
    data["runs"][run_id] = {"started_at": state.now_iso(), "mode": mode, "reads": 0, "conversations": [], "staged": 0}
    budget = _budget(vault, data)
    state.save(vault / STATE_REL, data)
    per_run = int(_setting(vault, "mail.read_budget.per_run") or 0)
    per_day = int(_setting(vault, "mail.read_budget.per_day") or 0)
    return _common.ok(
        run_id=run_id,
        mode=mode,
        watermarks=data["watermarks"],
        caps={"per_item": int(_setting(vault, "sweep.caps.per_item") or 0),
              "per_run": int(_setting(vault, "sweep.caps.per_run") or 0)},
        read_budget={"per_run": per_run, "per_day": per_day, "left_today": max(0, per_day - int(budget.get("reads", 0)))},
        message_scopes=message_scopes(vault),
        profile={name: (vault / "_system" / f"{name}.md").is_file() for name in ("user-model", "working-agreement")},
    )


def _addr(value: Any) -> str:
    text = str(value or "").strip().lower()
    match = re.search(r"<([^>]+)>", text)
    return match.group(1) if match else text


def _domain(address: str) -> str:
    return address.rsplit("@", 1)[-1] if "@" in address else ""


def _name_match(name: str, wanted: list[str]) -> bool:
    low = name.strip().lower()
    return bool(low) and any(low == w.strip().lower() or low.startswith(w.strip().lower() + " ") for w in wanted if w)


def triage_message(item: dict[str, Any], *, internal: list[str], manager: str, one_on_one: list[str],
                   recent: list[str], owner: list[str], scopes: list[str] | None) -> dict[str, Any]:
    sender = _addr(item.get("sender") or item.get("from"))
    sender_name = str(item.get("sender_name") or "")
    headers = {str(k).lower(): str(v).lower() for k, v in (item.get("headers") or {}).items()}
    to = [_addr(a) for a in (item.get("to") or [])]
    cc = [_addr(a) for a in (item.get("cc") or [])]
    subject = str(item.get("subject") or "")
    out = {"id": item.get("id"), "conversation_id": item.get("conversation_id") or item.get("id")}
    if scopes is not None:
        conv = str(item.get("conversation") or item.get("conversation_id") or item.get("id") or "")
        name = str(item.get("name") or "")
        if not scopes or (conv not in scopes and name not in scopes):
            return {**out, "decision": "skip", "reason": "outside the declared messages scope"}
    if BULK_SENDER.search(sender) or any(h in headers for h in BULK_HEADERS) \
            or headers.get("precedence") in ("bulk", "list", "junk") \
            or headers.get("auto-submitted", "no") not in ("", "no"):
        return {**out, "decision": "skip", "reason": "bulk or notification sender"}
    direct = owner and any(a in owner for a in to)
    if ANNOUNCE_SUBJECT.search(subject) or ANNOUNCE_WORD.search(subject) \
            or len(to) + len(cc) >= ANNOUNCE_RECIPIENTS \
            or (not direct and any(LIST_RECIPIENT.search(a) for a in to + cc)):
        return {**out, "decision": "skip", "reason": "announcement"}
    if owner and not any(a in owner for a in to) and any(a in owner for a in cc):
        return {**out, "decision": "skip", "reason": "copy-only"}
    signals = []
    if sender and _domain(sender) in internal:
        signals.append("internal")
    if manager and (_name_match(sender_name, [manager]) or manager.lower() in sender):
        signals.append("manager")
    if any(_name_match(sender_name, [p]) for p in one_on_one):
        signals.append("one-to-one")
    if sender and sender in recent:
        signals.append("recent-correspondent")
    if item.get("direct_question") or item.get("mentions_owner"):
        signals.append("addressed-to-owner")
    if signals:
        return {**out, "decision": "read", "reason": ", ".join(signals), "signals": signals}
    return {**out, "decision": "metadata", "reason": "no relevance signal; decide from sender, subject and snippet"}


def triage_intake(item: dict[str, Any]) -> dict[str, Any]:
    text = str(item.get("text") or "")
    chars = int(item.get("chars") or len(text))
    speakers = len(SPEAKER_LINE.findall(text))
    stamps = len(TIMESTAMP_LINE.findall(text))
    if chars >= 15000 or (chars >= 3000 and (speakers >= 10 or stamps >= 10)):
        return {"id": item.get("id"), "decision": "transcript",
                "reason": "reads as a transcript or meeting notes: hand the whole item to the meeting workflow"}
    return {"id": item.get("id"), "decision": "note", "reason": "short item: extract facts and proposals"}


def _triage(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    kind = str(kwargs.get("kind") or "message")
    items = kwargs.get("items") or []
    if not isinstance(items, list):
        return _common.error("'items' must be a list")
    if kind == "intake":
        return _common.ok(kind=kind, results=[triage_intake(i) for i in items if isinstance(i, dict)])
    if kind not in ("message", "chat"):
        return _common.error("kind must be message, chat or intake")
    internal = [str(d).lower().lstrip("@") for d in (_setting(vault, "org.internal_domains") or [])]
    manager = str(_setting(vault, "org.manager") or "")
    one_on_one = [str(p) for p in (_setting(vault, "people.one_on_one") or [])]
    recent = [_addr(a) for a in (kwargs.get("recent_correspondents") or [])]
    owner = [_addr(a) for a in (kwargs.get("owner_addresses") or [])]
    scopes = message_scopes(vault) if kind == "chat" else None
    results = [triage_message(i, internal=internal, manager=manager, one_on_one=one_on_one,
                              recent=recent, owner=owner, scopes=scopes) for i in items if isinstance(i, dict)]
    counts: dict[str, int] = {}
    for r in results:
        counts[r["decision"]] = counts.get(r["decision"], 0) + 1
    return _common.ok(kind=kind, results=results, counts=counts)


def _spend(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    run_id = str(kwargs.get("run_id") or "")
    conversation = str(kwargs.get("conversation_id") or "")
    if not conversation:
        return _common.error("missing 'conversation_id'")
    data = _state(vault)
    run = data["runs"].get(run_id)
    if not run:
        return _common.ok(allowed=False, reason="unknown run_id: call sweep_state(action=start) first")
    budget = _budget(vault, data)
    per_run = int(_setting(vault, "mail.read_budget.per_run") or 0)
    per_day = int(_setting(vault, "mail.read_budget.per_day") or 0)
    if conversation in run["conversations"]:
        return _common.ok(allowed=False, reason="this conversation was already read in this run")
    if run["reads"] >= per_run:
        return _common.ok(allowed=False, reason=f"per-run read budget ({per_run}) is spent; stop reading bodies")
    if int(budget.get("reads", 0)) >= per_day:
        return _common.ok(allowed=False, reason=f"daily read budget ({per_day}) is spent; stop reading bodies")
    run["reads"] += 1
    run["conversations"].append(conversation)
    budget["reads"] = int(budget.get("reads", 0)) + 1
    state.save(vault / STATE_REL, data)
    return _common.ok(allowed=True, left_run=per_run - run["reads"], left_today=per_day - budget["reads"])


def _finish(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    run_id = str(kwargs.get("run_id") or "")
    data = _state(vault)
    run = data["runs"].get(run_id)
    if not run:
        return _common.error("unknown run_id")
    marks = kwargs.get("watermarks") or {}
    health = kwargs.get("health") or {}
    if not isinstance(marks, dict) or not isinstance(health, dict):
        return _common.error("'watermarks' and 'health' must be mappings")
    for source, mark in marks.items():
        if mark:
            data["watermarks"][str(source)] = str(mark)
    stamp = state.now_iso()
    for source, status in health.items():
        data["health"][str(source)] = {"status": str(status), "at": stamp}
    run["finished_at"] = stamp
    run["counts"] = kwargs.get("counts") or {}
    run["status"] = str(kwargs.get("status") or "complete")
    data["last_run"] = {"run_id": run_id, **run}
    state.save(vault / STATE_REL, data)
    append_event(vault, {"event": "sweep_finished", "run_id": run_id, "status": run["status"],
                         "reads": run["reads"], "staged": run.get("staged", 0)})
    return _common.ok(run_id=run_id, run_status=run["status"], reads=run["reads"], staged=run.get("staged", 0),
                      health=data["health"])


def _status(vault: Path) -> dict[str, Any]:
    data = _state(vault)
    budget = _budget(vault, data)
    return _common.ok(last_run=data.get("last_run"), watermarks=data["watermarks"], health=data["health"],
                      reads_today=int(budget.get("reads", 0)))


def sweep_state(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    action = str(kwargs.get("action") or "status")
    handlers = {"start": _start, "triage": _triage, "spend": _spend, "finish": _finish}
    if action == "status":
        return _status(vault_p)
    if action not in handlers:
        return _common.error("action must be start, triage, spend, finish or status")
    return handlers[action](vault_p, kwargs)
