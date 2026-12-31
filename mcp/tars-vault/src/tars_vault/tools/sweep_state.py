"""sweep_state — Plumbing for the unattended sweep: watermarks, read budget,
triage and health. The skill decides what matters; this tool enforces limits.

Actions:
  start    {mode?: attended|unattended, sources?: [..], acknowledge_active?: bool, light?: bool}
           -> run_id, watermarks per source, caps, read budget left (per run,
           per day), the chats it may read (extension scope and
           ``messages.scope`` together), default_window_days. A run claims
           its sources: while another run on a shared source (a run that names
           no sources shares all) started within ``sweep.run_ttl_minutes``
           (default 60) is unfinished, start refuses (``started: false`` with
           ``active_runs``) unless ``acknowledge_active=true``; then it starts and
           still returns ``active_runs`` as a warning. A ``light`` run (also any
           sweep inside an open light board run) reads at most
           ``sweep.light_reads`` bodies.
  triage   {kind: message|chat|intake, items: [...], source?, run_id?} -> a decision per item.
           With ``source``, items whose ``id`` that source already recorded come
           back as ``seen`` (drop them before spending tokens), and ``skip``
           decisions are recorded at once.
           message: ``read`` (body worth reading), ``metadata`` (decide from
           sender/subject/snippet only), or ``skip`` (bulk, notification,
           announcement, copy-only, outside a declared scope). Sender relevance
           comes from settings (internal domains, manager, one-to-one people)
           (direct reports too)
           and from ``recent_correspondents`` the caller passes in.
           intake: ``note`` (short; extract facts and proposals),
           ``transcript`` (hand the whole item to the meeting workflow) or
           ``stub`` (a content-free session pointer: mark it processed, move it
           and count it; the sessions capture source reads transcripts).
           chat: ``allow`` (chat ids) keeps only those chats; others are
           skipped as ``not_allowed`` (a sender filter returns every shared chat).
           With a ``source`` that has no watermark the result carries
           ``no_watermark: true`` and ``default_window_days``.
  spend    {run_id?, source, conversation_id, purpose?, override?, reason?}
           -> allowed true/false. Call before every body read. One read per
           conversation per run; hard per-run and per-day limits from
           ``mail.read_budget``. ``purpose`` is ``sweep`` for sweep reads (the
           default when a ``run_id`` is given) or what the read is for
           (``answer``, ``briefing``, ...; no run_id needed). A caller that is
           not a sweep cannot take the last ``mail.read_budget.reserve`` reads of
           the day, so ad hoc reads leave room for the sweep. ``override=true``
           with a ``reason`` goes past the limits by
           at most ``mail.read_budget.override_max`` reads a day, and is logged.
           When it says no, do not read.
  record   {run_id, source, items: [{id, at?}]} -> marks items as decided (read,
           judged from metadata, extracted). Call it after handling each batch.
  finish   {run_id, watermarks: {source: iso}, health: {source: status | {status, ahead?, note?}},
           counts: {...}, exhausted?: [source], advance_exhausted?: bool,
           ahead?: {source: n}, folders?: {source: {total, ids?}}} -> persists watermarks and health in
           ``_system/sweep-state.json``. A watermark is refused (the old one is
           kept) when it is later than the newest item this run recorded for the
           source, unless the source is in ``exhausted`` (the listing from the
           old watermark returned nothing more), and then never later than the
           run's start. Folder sources (filled by hand, so items arrive after
           their received date) take no watermark: they are checked by ids, and
           health reports how many items in the folder are not yet recorded.
           Health reports ``ahead``: items triaged but not decided this run,
           plus the caller's own ``ahead`` count (the ``ahead`` mapping or the
           health object's ``ahead``) for items it did not list.
           ``advance_exhausted=true`` moves each exhausted source's watermark to
           the newest item recorded for it in this run.
           A stale run (a source whose watermark this run did not advance and
           whose newest listed item is older than the stored watermark: another
           run got further) writes no health or ahead for that source and
           reports ``stale_run: true`` with the sources.
           Top-level ``reads`` is the number of allowed spends; per-source reads
           come from the read ledger. Caller ``counts`` keys that collide with
           computed ones are dropped and listed in ``counts_rejected``.
  status   -> last run, unfinished runs and their ages, watermarks, health,
           reads today (by run, source and purpose), left_today, and number
           settings raised above their default and not restored.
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
MAX_RECORDED = 5000  # recorded ids kept per source, newest first
COMPUTED_COUNTS = {"reads", "reads_by_source", "staged", "decided", "triaged", "stale_sources"}
SESSION_STUB = re.compile(r"^tars-source:\s*[\"']?claude-session\b", re.M)


def _state(vault: Path) -> dict[str, Any]:
    data = state.load(vault / STATE_REL)
    data.setdefault("watermarks", {})
    data.setdefault("health", {})
    data.setdefault("runs", {})
    data.setdefault("budget", {})
    data.setdefault("recorded", {})
    return data


def _when(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.astimezone()


def _item_time(item: dict[str, Any]) -> str:
    for key in ("at", "received_at", "received", "date", "sent_at", "created_at"):
        if item.get(key):
            return str(item[key])
    return ""


def _mark(data: dict[str, Any], run: dict[str, Any] | None, source: str, item_id: str, at: str) -> None:
    rec = data["recorded"].setdefault(source, {})
    rec.pop(item_id, None)
    rec[item_id] = at or state.now_iso()
    while len(rec) > MAX_RECORDED:
        rec.pop(next(iter(rec)))
    if run is not None:
        decided = run.setdefault("decided", {}).setdefault(source, {"count": 0, "newest": ""})
        decided["count"] += 1
        when = _when(at)
        if when and (not decided["newest"] or when > _when(decided["newest"])):
            decided["newest"] = when.isoformat()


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


def _active_runs(vault: Path, data: dict[str, Any], sources: list[str] | None = None) -> list[dict[str, Any]]:
    """Unfinished runs started within the run TTL that share a source, newest
    first. A run that declared no sources overlaps every run."""
    ttl = int(_setting(vault, "sweep.run_ttl_minutes") or 60)
    now = datetime.now().astimezone()
    out = []
    for rid, run in data["runs"].items():
        if run.get("finished_at"):
            continue
        theirs = run.get("sources") or []
        if sources and theirs and not set(sources) & set(theirs):
            continue
        started = _when(run.get("started_at"))
        if started is None:
            continue
        age = (now - started).total_seconds() / 60
        if age <= ttl:
            out.append({"run_id": rid, "started_at": run.get("started_at"), "age_minutes": int(age),
                        "mode": run.get("mode"), "sources": run.get("sources") or []})
    return sorted(out, key=lambda r: r["age_minutes"])


def _is_light(vault: Path, kwargs: dict[str, Any]) -> bool:
    """A light run says so, or belongs to the light board run that is open now."""
    from . import board_runs

    if kwargs.get("light") is not None:
        return kwargs["light"] is True
    board = state.load(vault / "_system" / "board.json")
    return isinstance(board, dict) and (board.get("refresh") or {}).get("mode") == "light" and board_runs.is_running(board)


def _run_limit(vault: Path, run: dict[str, Any] | None) -> int:
    limit = int(_setting(vault, "mail.read_budget.per_run") or 0)
    return min(limit, max(0, int(_setting(vault, "sweep.light_reads") or 0))) if (run or {}).get("light") else limit


def _start(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    data = _state(vault)
    cutoff = datetime.now().astimezone() - timedelta(days=2)
    for rid in list(data["runs"]):
        try:
            if datetime.fromisoformat(data["runs"][rid]["started_at"]) < cutoff:
                data["runs"].pop(rid)
        except (KeyError, ValueError):
            data["runs"].pop(rid)
    sources = [str(s) for s in (kwargs.get("sources") or []) if s]
    active = _active_runs(vault, data, sources)
    if active and not kwargs.get("acknowledge_active"):
        state.save(vault / STATE_REL, data)
        return _common.ok(started=False, active_runs=active,
                          reason="another sweep run is active; wait for it to finish, or pass"
                                 " acknowledge_active=true to run anyway")
    run_id = uuid.uuid4().hex[:12]
    mode = str(kwargs.get("mode") or "unattended")
    data["runs"][run_id] = {"started_at": state.now_iso(), "mode": mode, "reads": 0, "conversations": [], "staged": 0,
                            "sources": sources, **({"light": True} if _is_light(vault, kwargs) else {})}
    if active:
        data["runs"][run_id]["acknowledged_active"] = [r["run_id"] for r in active]
    budget = _budget(vault, data)
    state.save(vault / STATE_REL, data)
    per_run = _run_limit(vault, data["runs"][run_id])
    per_day = int(_setting(vault, "mail.read_budget.per_day") or 0)
    return _common.ok(
        started=True,
        run_id=run_id,
        mode=mode,
        light=bool(data["runs"][run_id].get("light")),
        active_runs=active,
        default_window_days=int(_setting(vault, "sweep.default_window_days") or 7),
        watermarks=data["watermarks"],
        caps={"per_item": int(_setting(vault, "sweep.caps.per_item") or 0),
              "per_run": int(_setting(vault, "sweep.caps.per_run") or 0)},
        read_budget={"per_run": per_run, "per_day": per_day, "left_today": max(0, per_day - int(budget.get("reads", 0))),
                     "reserve": int(_setting(vault, "mail.read_budget.reserve") or 0)},
        message_scopes=ext.message_scope(vault),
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
                   recent: list[str], owner: list[str], scopes: list[str] | None, reports: list[str] | None = None) -> dict[str, Any]:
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
    if any(_name_match(sender_name, [p]) for p in reports or []):
        signals.append("direct-report")
    if sender and sender in recent:
        signals.append("recent-correspondent")
    if item.get("direct_question") or item.get("mentions_owner"):
        signals.append("addressed-to-owner")
    if signals:
        return {**out, "decision": "read", "reason": ", ".join(signals), "signals": signals}
    return {**out, "decision": "metadata", "reason": "no relevance signal; decide from sender, subject and snippet"}


def triage_intake(item: dict[str, Any]) -> dict[str, Any]:
    text = str(item.get("text") or "")
    if SESSION_STUB.search(text[:2000]):
        return {"id": item.get("id"), "decision": "stub",
                "reason": "content-free session pointer: mark it processed, move it to inbox/processed and count it;"
                          " session transcripts are read by the sessions capture source"}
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
    source = str(kwargs.get("source") or "")
    data = _state(vault) if source else None
    run = data["runs"].get(str(kwargs.get("run_id") or "")) if data else None
    seen_results: list[dict[str, Any]] = []
    if source and data is not None and run is not None:
        listed = [_when(_item_time(i)) for i in items if isinstance(i, dict)]
        listed = [w for w in listed if w is not None]
        if listed:
            newest = run.setdefault("listed_newest", {})
            prev = _when(newest.get(source))
            top = max(listed)
            if prev is None or top > prev:
                newest[source] = top.isoformat()
    if source and data is not None:
        recorded = data["recorded"].get(source, {})
        fresh = []
        for item in items:
            if isinstance(item, dict) and str(item.get("id") or "") in recorded:
                seen_results.append({"id": item.get("id"), "decision": "seen",
                                     "reason": f"already recorded {recorded[str(item['id'])]}; do not read again"})
                if run is not None:
                    _mark(data, run, source, str(item["id"]), _item_time(item) or recorded[str(item["id"])])
            else:
                fresh.append(item)
        items = fresh
    result = _triage_fresh(vault, kind, items, kwargs)
    if result.get("status") != "ok":
        return result
    if source and data is not None:
        by_id = {str(i.get("id")): i for i in items if isinstance(i, dict)}
        for r in result["results"]:
            if r["decision"] == "skip" and r.get("id") is not None:
                _mark(data, run, source, str(r["id"]), _item_time(by_id.get(str(r["id"]), {})))
        if run is not None:
            triaged = run.setdefault("triaged", {}).setdefault(source, [])
            for r in result["results"]:
                if r["decision"] != "skip" and r.get("id") is not None and str(r["id"]) not in triaged:
                    triaged.append(str(r["id"]))
        state.save(vault / STATE_REL, data)
        result["results"] = seen_results + result["results"]
        counts = result.setdefault("counts", {})
        if seen_results:
            counts["seen"] = len(seen_results)
        if source not in data["watermarks"]:
            result["no_watermark"] = True
            result["default_window_days"] = int(_setting(vault, "sweep.default_window_days") or 7)
    return result


def _triage_fresh(vault: Path, kind: str, items: list[Any], kwargs: dict[str, Any]) -> dict[str, Any]:
    if kind == "intake":
        results = [triage_intake(i) for i in items if isinstance(i, dict)]
        counts: dict[str, int] = {}
        for r in results:
            counts[r["decision"]] = counts.get(r["decision"], 0) + 1
        return _common.ok(kind=kind, results=results, counts=counts)
    if kind not in ("message", "chat"):
        return _common.error("kind must be message, chat or intake")
    internal = [str(d).lower().lstrip("@") for d in (_setting(vault, "org.internal_domains") or [])]
    manager = str(_setting(vault, "org.manager") or "")
    one_on_one = [str(p) for p in (_setting(vault, "people.one_on_one") or [])]
    reports = [str(p) for p in (_setting(vault, "people.direct_reports") or [])]
    recent = [_addr(a) for a in (kwargs.get("recent_correspondents") or [])]
    owner = [_addr(a) for a in (kwargs.get("owner_addresses") or [])]
    scopes = ext.message_scope(vault) if kind == "chat" else None
    allow = kwargs.get("allow")
    allow_set = {str(a) for a in allow} if kind == "chat" and isinstance(allow, list) else None
    results = []
    for i in items:
        if not isinstance(i, dict):
            continue
        if allow_set is not None:
            chat = str(i.get("chat_id") or i.get("chatId") or i.get("conversation_id") or i.get("conversation") or "")
            if chat not in allow_set:
                results.append({"id": i.get("id"), "conversation_id": chat or i.get("id"), "decision": "skip",
                                "reason": "not_allowed: chat is not in the allow list"})
                continue
        results.append(triage_message(i, internal=internal, manager=manager, one_on_one=one_on_one,
                                      recent=recent, owner=owner, scopes=scopes, reports=reports))
    counts = {}
    for r in results:
        counts[r["decision"]] = counts.get(r["decision"], 0) + 1
    out_of_scope = sum(1 for r in results if r.get("reason") == "outside the declared messages scope")
    if out_of_scope:
        counts["out_of_scope"] = out_of_scope
    not_allowed = sum(1 for r in results if str(r.get("reason", "")).startswith("not_allowed"))
    if not_allowed:
        counts["not_allowed"] = not_allowed
    return _common.ok(kind=kind, results=results, counts=counts)


def _record(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    run_id = str(kwargs.get("run_id") or "")
    source = str(kwargs.get("source") or "")
    items = kwargs.get("items") or []
    if not source:
        return _common.error("missing 'source'")
    if not isinstance(items, list):
        return _common.error("'items' must be a list of {id, at?}")
    data = _state(vault)
    run = data["runs"].get(run_id)
    if not run:
        return _common.error("unknown run_id: call sweep_state(action=start) first")
    marked = 0
    for item in items:
        item = item if isinstance(item, dict) else {"id": item}
        if item.get("id") in (None, ""):
            continue
        _mark(data, run, source, str(item["id"]), _item_time(item))
        marked += 1
    state.save(vault / STATE_REL, data)
    decided = run.get("decided", {}).get(source, {})
    return _common.ok(source=source, recorded=marked, newest_decided=decided.get("newest") or None)


def _spend(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    run_id = str(kwargs.get("run_id") or "")
    conversation = str(kwargs.get("conversation_id") or "")
    source = str(kwargs.get("source") or "")
    purpose = str(kwargs.get("purpose") or ("sweep" if run_id else "adhoc")).strip().lower()
    override = bool(kwargs.get("override"))
    reason = str(kwargs.get("reason") or "").strip()
    if not conversation:
        return _common.error("missing 'conversation_id'")
    if override and not reason:
        return _common.error("an override needs a 'reason'")
    data = _state(vault)
    run = data["runs"].get(run_id) if run_id else None
    if purpose == "sweep" and not run:
        return _common.ok(allowed=False, reason="unknown run_id: call sweep_state(action=start) first")
    if run_id and not run:
        return _common.ok(allowed=False, reason="unknown run_id")
    budget = _budget(vault, data)
    ledger = budget.setdefault("ledger", [])
    per_run = _run_limit(vault, run)
    per_day = int(_setting(vault, "mail.read_budget.per_day") or 0)
    reserve = max(0, int(_setting(vault, "mail.read_budget.reserve") or 0))
    override_max = max(0, int(_setting(vault, "mail.read_budget.override_max") or 0))
    reads = int(budget.get("reads", 0))
    if run is not None and conversation in run["conversations"]:
        return _common.ok(allowed=False, reason="this conversation was already read in this run")
    refusal = ""
    if run is not None and run["reads"] >= per_run:
        refusal = f"per-run read budget ({per_run}) is spent; stop reading bodies"
    elif reads >= per_day:
        refusal = f"daily read budget ({per_day}) is spent; stop reading bodies"
    elif purpose != "sweep" and reads >= per_day - reserve:
        refusal = (f"the last {reserve} reads of the day are reserved for the sweep; a read for"
                   f" {purpose} needs override=true with a reason")
    used_override = False
    if refusal:
        if not override:
            return _common.ok(allowed=False, reason=refusal)
        overrides = int(budget.get("overrides", 0))
        if overrides >= override_max:
            return _common.ok(allowed=False, reason=f"{refusal}; override cap ({override_max} a day,"
                                                    " mail.read_budget.override_max) is spent")
        budget["overrides"] = overrides + 1
        used_override = True
    entry = {"run_id": run_id, "source": source, "purpose": purpose, "at": state.now_iso()}
    if used_override:
        entry.update(override=True, reason=reason)
    ledger.append(entry)
    if run is not None:
        run["reads"] += 1
        run["conversations"].append(conversation)
        if used_override:
            run.setdefault("overrides", []).append({"reason": reason, "at": entry["at"], "source": source})
    budget["reads"] = reads + 1
    state.save(vault / STATE_REL, data)
    if used_override:
        from .. import knowledge

        knowledge.log_change(vault, STATE_REL, "sweep_state",
                             f"read budget override ({purpose}, {source or 'no source'}): {reason}", tier="confirmed")
        append_event(vault, {"event": "read_budget_override", "purpose": purpose, "run_id": run_id})
    out: dict[str, Any] = {"allowed": True, "purpose": purpose, "left_today": max(0, per_day - budget["reads"])}
    if run is not None:
        out["left_run"] = max(0, per_run - run["reads"])
    if used_override:
        out["override"] = True
        out["overrides_left_today"] = override_max - budget["overrides"]
    return _common.ok(**out)


def _finish(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    run_id = str(kwargs.get("run_id") or "")
    data = _state(vault)
    run = data["runs"].get(run_id)
    if not run:
        return _common.error("unknown run_id")
    marks = kwargs.get("watermarks") or {}
    health = kwargs.get("health") or {}
    exhausted = {str(s) for s in (kwargs.get("exhausted") or [])}
    ahead_in = kwargs.get("ahead") or {}
    folders = kwargs.get("folders") or {}
    if not all(isinstance(x, dict) for x in (marks, health, ahead_in, folders)):
        return _common.error("'watermarks', 'health', 'ahead' and 'folders' must be mappings")
    counts_in = kwargs.get("counts") or {}
    if not isinstance(counts_in, dict):
        return _common.error("'counts' must be a mapping")
    # health: {source: "ok"} or {source: {status, ahead?, note?}}
    notes: dict[str, str] = {}
    for source, value in list(health.items()):
        if isinstance(value, dict):
            if value.get("ahead") not in (None, ""):
                ahead_in = {**ahead_in, source: value.get("ahead")}
            if value.get("note"):
                notes[str(source)] = str(value["note"])
            health[source] = value.get("status") or ""
        elif value is not None and not isinstance(value, str):
            return _common.error(f"health for {source!r} must be a status string or {{status, ahead, note}}")
    if kwargs.get("advance_exhausted"):
        marks = dict(marks)
        for source in exhausted:
            newest = run.get("decided", {}).get(source, {}).get("newest")
            if newest and not marks.get(source) and source not in folders:
                marks[source] = newest
    started = _when(run.get("started_at"))
    accepted: dict[str, str] = {}
    refused: dict[str, str] = {}
    for source, mark in marks.items():
        source = str(source)
        if not mark:
            continue
        if source in folders:
            refused[source] = "a folder source is checked by ids, not a date watermark"
            continue
        when = _when(mark)
        if when is None:
            refused[source] = f"{mark!r} is not an ISO time"
            continue
        newest = _when(run.get("decided", {}).get(source, {}).get("newest"))
        if source in exhausted:
            limit = started
            why = "later than this run's start"
        else:
            limit = newest
            why = ("later than the newest item recorded for this source in this run"
                   f" ({newest.isoformat() if newest else 'none'}); record decided items first, or pass the"
                   " source in 'exhausted' when the listing from the old watermark returned nothing more")
        if limit is None or when > limit:
            refused[source] = why
            continue
        old = _when(data["watermarks"].get(source))
        if old and when < old:
            refused[source] = f"earlier than the current watermark {data['watermarks'][source]}"
            continue
        data["watermarks"][source] = when.isoformat()
        accepted[source] = when.isoformat()
    stamp = state.now_iso()
    stale: dict[str, str] = {}
    for source, listed in (run.get("listed_newest") or {}).items():
        old = _when(data["watermarks"].get(source))
        when = _when(listed)
        if source not in accepted and old and when and when < old:
            stale[source] = (f"newest listed item {when.isoformat()} is older than the stored watermark"
                             f" {old.isoformat()}: another run got further")
    sources = {str(s) for s in health} | set(run.get("triaged", {})) | {str(s) for s in folders} | {str(s) for s in ahead_in}
    for source in sources:
        if source in stale:
            continue
        before = data["health"].get(source, {})
        entry: dict[str, Any] = {"status": str(health.get(source) or before.get("status") or "ok"), "at": stamp}
        # The last read that worked stays on record while later ones fail.
        good = ("ok", "partial")
        last_ok = stamp if entry["status"] in good else before.get("last_ok") or (
            before.get("at") if before.get("status") in good else None)
        if last_ok:
            entry["last_ok"] = last_ok
        recorded = data["recorded"].get(source, {})
        undecided = [i for i in run.get("triaged", {}).get(source, []) if i not in recorded]
        try:
            extra = int(ahead_in.get(source) or 0)
        except (TypeError, ValueError):
            extra = 0
        entry["ahead"] = len(undecided) + extra
        if source in folders and isinstance(folders[source], dict):
            folder = folders[source]
            ids = [str(i) for i in (folder.get("ids") or [])]
            if ids:
                entry["unrecorded"] = sum(1 for i in ids if i not in recorded)
                entry["folder_total"] = len(ids)
            else:
                try:
                    total = int(folder.get("total") or 0)
                except (TypeError, ValueError):
                    total = 0
                entry["folder_total"] = total
                entry["unrecorded"] = max(0, total - len(recorded))
        if source in refused:
            entry["watermark_refused"] = refused[source]
        if source in notes:
            entry["note"] = notes[source]
        data["health"][source] = entry
    ledger = _budget(vault, data).get("ledger", [])
    reads_by_source: dict[str, int] = {}
    for e in ledger:
        if e.get("run_id") == run_id:
            key = str(e.get("source") or "unknown")
            reads_by_source[key] = reads_by_source.get(key, 0) + 1
    rejected = sorted(str(k) for k in counts_in if str(k) in COMPUTED_COUNTS)
    counts = {str(k): v for k, v in counts_in.items() if str(k) not in COMPUTED_COUNTS}
    counts.update(reads=run["reads"], reads_by_source=reads_by_source, staged=run.get("staged", 0))
    run["finished_at"] = stamp
    run["counts"] = counts
    run["status"] = str(kwargs.get("status") or "complete")
    if stale:
        run["stale_run"] = True
        run["stale_sources"] = stale
    data["last_run"] = {"run_id": run_id, **run}
    state.save(vault / STATE_REL, data)
    append_event(vault, {"event": "sweep_finished", "run_id": run_id, "status": run["status"],
                         "reads": run["reads"], "staged": run.get("staged", 0)})
    out: dict[str, Any] = {}
    if stale:
        out.update(stale_run=True, stale_sources=stale)
    if rejected:
        out["counts_rejected"] = rejected
    return _common.ok(run_id=run_id, run_status=run["status"], reads=run["reads"], reads_by_source=reads_by_source,
                      staged=run.get("staged", 0), counts=counts, health=data["health"],
                      watermarks_accepted=accepted, watermarks_refused=refused, **out)


def _status(vault: Path) -> dict[str, Any]:
    data = _state(vault)
    budget = _budget(vault, data)
    now = datetime.now().astimezone()
    unfinished = []
    for rid, run in data["runs"].items():
        started = _when(run.get("started_at"))
        if run.get("finished_at") or started is None:
            continue
        unfinished.append({"run_id": rid, "started_at": run.get("started_at"), "mode": run.get("mode"),
                           "age_minutes": int((now - started).total_seconds() / 60), "sources": run.get("sources") or []})
    by: dict[str, dict[str, int]] = {"run": {}, "source": {}, "purpose": {}}
    for e in budget.get("ledger", []):
        for field in by:
            key = str(e.get(field if field != "run" else "run_id") or "none")
            by[field][key] = by[field].get(key, 0) + 1
    per_day = int(_setting(vault, "mail.read_budget.per_day") or 0)
    reads = int(budget.get("reads", 0))
    return _common.ok(last_run=data.get("last_run"), unfinished_runs=sorted(unfinished, key=lambda r: r["age_minutes"]),
                      watermarks=data["watermarks"], health=data["health"],
                      reads_today=reads, reads_today_by={"run": by["run"], "source": by["source"], "purpose": by["purpose"]},
                      left_today=max(0, per_day - reads), overrides_today=int(budget.get("overrides", 0)),
                      reserve=int(_setting(vault, "mail.read_budget.reserve") or 0),
                      settings_raised=settings.raised(vault),
                      recorded={s: len(ids) for s, ids in data["recorded"].items()})


def sweep_state(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    action = str(kwargs.get("action") or "status")
    handlers = {"start": _start, "triage": _triage, "record": _record, "spend": _spend, "finish": _finish}
    if action == "status":
        return _status(vault_p)
    if action not in handlers:
        return _common.error("action must be start, triage, record, spend, finish or status")
    return handlers[action](vault_p, kwargs)
