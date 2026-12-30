"""proposals — The owner's private queue: everything waiting on the owner.

Staging a candidate is not creating a task. An entry is one of four kinds:

  task        a commitment or ask; promoted into the tasks provider on approval
  discussion  something to raise with a person; closed when discussed
  question    something TARS needs answered (owner queue)
  confirm     a held fact: it replaces or contradicts a note, decides, or judges
              a person, so it waits for the owner (owner queue)

The queue lives in ``_system/proposals.json``: owner-local, never indexed, never
sent anywhere. Questions and confirmations never go to the tasks provider. For
tasks, when the provider declares ``supports_proposed``, the skill also stages
the item there (in the owner's private proposed view) and passes the provider's
id as ``external_id``.

Owner-queue entries carry what prompted them (``context``), a source link, what
TARS will do with the answer (``on_answer``), ``options``, a ``recommended``
default, the owning ``skill``, ``default_tier`` (``silent`` only when applying
the default needs no confirmation) and ``run_id``, ``first_seen``,
``last_seen`` and ``seen_count``. The same question staged by several runs is
one entry: a repeat bumps ``seen_count`` and ``last_seen``. Caps are
``queue.caps.per_run`` (new entries per run) and ``queue.caps.open`` (open
entries in all), separate from the task caps.

A task is either ``open`` (waiting for the owner's yes) or ``tracked`` (held
without asking). With ``tasks.tracking`` at ``auto`` an item is tracked only when
the caller says it is clearly the owner's (``yours: true``), declares that no
sensitive ground is touched (``involves: []``), and gives the exact words
(``evidence``) and a source. Something a person promised the owner counts the same
with ``owed_by: "them"`` and that ``person``. Anything less waits for a yes. Tracking changes
nothing outside this file: an item reaches a tasks provider only when promoted.

Closing an item records what it means. ``handled`` closes it and teaches nothing;
``done`` says it was useful; ``dismiss`` takes a ``reason``. A closed item comes
back only when a different source asks again, and then says how it was closed
(``previously``). That includes an answered question and an approved task. A
task from the same source that is only worded differently from a closed one is
rejected with ``similar_to``; pass ``distinct: true`` when it is another ask.

Every change keeps a copy under ``_system/backups/state/``; a damaged or missing
queue is restored from the newest good copy and reported as ``recovered``.

Actions:
  stage    {items: [{kind, title, person?, due?, source, source_link?, evidence?, external_id?}],
            run_id?, source_item?} -> staged ids; rejects duplicates and anything
            past ``sweep.caps.per_item`` (per source item) or ``sweep.caps.per_run``.
  list     {status?: open, kind?, person?, query?} -> the owner's queue. ``query``
            keeps entries whose title, context, target or person contain every
            word of it (the answer skill's check for unsettled facts).
  reconcile {provider_items: [{id, title?, status?, done?}],
            lookups?: {id: true|false|"done"},
            provider_items_complete?: bool} -> compares open entries that carry an
            ``external_id`` with what the agent read from the tasks provider
            (the helper never calls providers). An entry is marked ``orphaned``
            (never deleted) when a lookup says its id is gone, or when its id is
            absent from a complete provider listing. One the provider says is
            done closes here as ``handled`` (``finished``), unless the owner
            reopened it here since (``conflicts``). Returns those, orphaned,
            unknown (provider items the ledger does not know), unchecked, counts.
  duplicates {} -> likely duplicate pairs among open entries (same key or
            similar titles); orphaned entries are left out, so both sides of
            every pair still exist. Run reconcile first.
  pending  {limit?} -> every open entry across days, grouped (questions,
            confirmations, task proposals, discussion points), oldest first,
            numbered 1..n across groups, with counts and a Markdown rendering.
            The numbering is saved so ``resolve`` can take ``numbers``.
  age      {} -> owner-queue entries open ``queue.stale_days``: re-asked once
            (``reask``), then closed: ``defaulted`` (returned in
            ``apply_default``) only when ``default_tier`` is silent, else
            ``no-answer``. Nothing confirm-tier is ever applied by default.
  resolve  {ids | numbers, decision: promote|track|done|handled|dismiss|skip|
            discussed|defer|answer|reopen, approved?, reason?, note?, answer?,
            answers?} -> ``track`` holds an open task without promoting it;
            ``reopen`` undoes a close. ``promote`` (tasks only) needs
            approved=true (the user's reply) and returns the items for the skill
            to create in the tasks provider. ``answer`` (questions and
            confirmations) records the owner's answer text and returns each
            entry's route: the owning skill, which applies it through its own
            review gates.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from .. import _common, knowledge, settings, state
from ..telemetry import append_event
from .sweep_state import STATE_REL as SWEEP_STATE_REL

STORE_REL = "_system/proposals.json"
TASK_KINDS = {"task", "discussion"}
QUEUE_KINDS = {"question", "confirm"}
KINDS = TASK_KINDS | QUEUE_KINDS
DECISIONS = {"promote": "promoted", "dismiss": "dismissed", "skip": "dismissed", "discussed": "discussed",
             "defer": "open", "answer": "answered", "track": "tracked", "done": "done", "handled": "handled",
             "reopen": "open"}
ACTIVE = {"open", "tracked"}
# Closed by the owner: the same source must not bring these back.
SETTLED = {"done", "handled", "dismissed", "discussed"}
# Closed as far as staging goes: approved tasks live in the task system now.
DECIDED = SETTLED | {"promoted"}
REOPENABLE = SETTLED | {"answered", "no-answer", "defaulted"}
REASONS = {"not-mine": "someone else owns it", "not-worth-it": "not worth tracking", "duplicate": "already tracked",
           "wrong": "TARS misread it", "too-late": "no longer matters", "other": "see the note"}
TRACKING_NOTICE = ("TARS now tracks items that are clearly yours without asking first. Anything unclear, or that involves "
                   "money, people decisions or outsiders, still waits for your yes. To go back to approving every item, "
                   "say \"ask before tracking\".")
GROUPS = (("question", "Questions"), ("confirm", "Confirmations"), ("task", "Task proposals"),
          ("discussion", "Discussion points"))
DEFAULT_SKILL = {"question": "core", "confirm": "learn"}
MAX_OPTIONS = 6
CONTEXT_LIMIT = 2000
STOP = {"a", "an", "the", "to", "for", "of", "and", "or", "on", "in", "with", "about", "re"}


def _key(item: dict[str, Any]) -> str:
    title = re.sub(r"[^a-z0-9 ]", "", str(item.get("title") or "").lower())
    title = re.sub(r"\s+", " ", title).strip()
    person = str(item.get("person") or "").strip().lower()
    return hashlib.sha1(f"{item.get('kind')}|{person}|{title}".encode()).hexdigest()[:12]


def _store(vault: Path) -> dict[str, Any]:
    data, recovery = state.load_guarded(vault, STORE_REL, "items")
    if recovery:
        # Kept in the file until the owner has seen it, not only in this reply.
        data["recovered"] = {**recovery, "at": state.now_iso()}
        _save(vault, data)
        append_event(vault, {"event": "queue_recovered", "problem": recovery["problem"],
                             "restored": bool(recovery["restored_from"])})
    return data


def _save(vault: Path, data: dict[str, Any]) -> None:
    state.save_guarded(vault, STORE_REL, data, "items")


def _new_id(data: dict[str, Any], key: str) -> str:
    """The content key, or a fresh id when a closed entry already holds it."""
    taken = {e["id"] for e in data["items"]}
    if key not in taken:
        return key
    n = 1
    while (fresh := hashlib.sha1(f"{key}|{n}".encode()).hexdigest()[:12]) in taken:
        n += 1
    return fresh


def _origin(item: dict[str, Any], source_item: str = "") -> set[str]:
    return {str(v) for v in (item.get("source_link"), item.get("source_item"), source_item) if v}


def _wants_yes(raw: dict[str, Any], auto: bool, previous: dict[str, Any] | None) -> str:
    """Why a task must wait for the owner's yes, or "" when it may be tracked."""
    if not auto:
        return "tasks.tracking is ask"
    if raw.get("yours") is not True and not (raw.get("owed_by") == "them" and raw.get("person")):
        return "not clearly yours"
    involves = raw.get("involves")
    if not isinstance(involves, list):
        return "not declared whether money, people or outsiders are involved"
    if involves:
        return "involves " + ", ".join(sorted(str(v) for v in involves))
    if not str(raw.get("evidence") or "").strip():
        return "no exact words"
    if not (raw.get("source_link") or raw.get("source")):
        return "no source"
    if previous is not None and previous.get("status") == "dismissed":
        return "you dismissed it before"
    return ""


def _stage(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    items = kwargs.get("items") or []
    if not isinstance(items, list) or not items:
        return _common.error("'items' must be a non-empty list")
    per_item = int(settings.get(vault, "sweep.caps.per_item").get("value") or 0)
    per_run = int(settings.get(vault, "sweep.caps.per_run").get("value") or 0)
    run_id = str(kwargs.get("run_id") or "")
    source_item = str(kwargs.get("source_item") or "")
    queue_raw = [r for r in items if isinstance(r, dict) and str(r.get("kind") or "") in QUEUE_KINDS]
    items = [r for r in items if not (isinstance(r, dict) and str(r.get("kind") or "") in QUEUE_KINDS)]
    sweep = state.load(vault / SWEEP_STATE_REL) if run_id else {}
    run = (sweep.get("runs") or {}).get(run_id) if run_id else None
    if run_id and run is None and items:
        # Questions and confirmations take any run label; task caps need a sweep run.
        return _common.error("unknown run_id: call sweep_state(action=start) first")
    data = _store(vault)
    q_staged, repeated, q_rejected = _stage_queue(vault, data, queue_raw, run_id, source_item)
    auto = settings.get(vault, "tasks.tracking").get("value") == "auto"
    existing = {i["key"] for i in data["items"] if i.get("status") in ACTIVE}
    by_key = {i["key"]: i for i in data["items"] if i.get("status") in ACTIVE}
    decided = [i for i in data["items"] if i.get("status") in DECIDED]
    settled = {i["key"]: i for i in decided}
    by_external = {str(i.get("external_id")): i for i in data["items"]
                   if i.get("external_id") and i.get("status") in ("open", "tracked", "promoted")}
    linked: list[dict[str, Any]] = []
    from_item = sum(1 for i in data["items"] if source_item and i.get("source_item") == source_item and i.get("run_id") == run_id)
    staged, tracked, waiting, rejected = [], [], [], []
    for raw in items:
        if not isinstance(raw, dict):
            continue
        kind = str(raw.get("kind") or "task")
        title = str(raw.get("title") or "").strip()
        if kind not in KINDS or not title:
            rejected.append({"title": title, "reason": "kind must be task, discussion, question or confirm, with a title"})
            continue
        if kind == "discussion" and not raw.get("person"):
            rejected.append({"title": title, "reason": "a discussion point names the person to raise it with"})
            continue
        key = _key({**raw, "kind": kind})
        external = str(raw.get("external_id") or "")
        if external and external in by_external:
            rejected.append({"title": title, "reason": f"provider id already staged as {by_external[external]['id']}"})
            continue
        covered = by_key.get(key)
        if covered is None and source_item and external:
            covered = next((i for i in data["items"] if i.get("status") in ACTIVE and i.get("source_item") == source_item
                            and not i.get("external_id") and _similar(i.get("title", ""), title)), None)
        if covered is not None and external and not covered.get("external_id"):
            # Already covered: link the provider id to the existing entry instead of a second one.
            covered["external_id"] = external
            by_external[external] = covered
            linked.append({"id": covered["id"], "external_id": external})
            continue
        if key in existing:
            rejected.append({"title": title, "reason": "already tracked" if by_key[key]["status"] == "tracked"
                             else "already proposed"})
            continue
        previous = settled.get(key)
        if previous is not None and raw.get("asked_again") is not True:
            before, now = _origin(previous), _origin(raw, source_item)
            if not now or now & before:
                rejected.append({"title": title, "reason": f"already {previous['status']} on "
                                 f"{str(previous.get('resolved_at') or '')[:10]}, and nothing new asks for it"})
                continue
        if previous is None and raw.get("asked_again") is not True and raw.get("distinct") is not True:
            origin = _origin(raw, source_item)
            alike = next((i for i in reversed(decided) if i.get("kind") == kind and origin & _origin(i)
                          and _similar(i.get("title", ""), title, 0.5)), None)
            if alike is not None:
                rejected.append({"title": title, "similar_to": alike["title"],
                                 "reason": f"the same source already gave \"{alike['title']}\", {alike['status']} on "
                                 f"{str(alike.get('resolved_at') or '')[:10]}: stage it with distinct: true only if it is a different ask"})
                continue
        if run is not None:
            if source_item and from_item >= per_item:
                rejected.append({"title": title, "reason": f"per-item cap ({per_item}) reached"})
                continue
            if int(run.get("staged", 0)) >= per_run:
                rejected.append({"title": title, "reason": f"per-run cap ({per_run}) reached"})
                continue
        why_ask = _wants_yes(raw, auto, previous) if kind == "task" else ""
        track = kind == "task" and not why_ask
        entry = {
            "id": _new_id(data, key), "key": key, "kind": kind, "title": title,
            "person": raw.get("person") or "", "due": raw.get("due") or "", "window": str(raw.get("window") or "")[:80],
            "source": raw.get("source") or "", "source_link": raw.get("source_link") or "",
            "evidence": str(raw.get("evidence") or "")[:400], "external_id": raw.get("external_id") or "",
            "run_id": run_id, "source_item": source_item, "staged_at": state.now_iso(),
            "status": "tracked" if track else "open",
        }
        if raw.get("owed_by") == "them":
            entry["owed_by"] = "them"  # the person owes it to the owner
        if raw.get("area"):
            entry["area"] = str(raw["area"])[:200]
        if track:
            entry["auto"] = True
        if why_ask:
            entry["why_ask"] = why_ask
        if isinstance(raw.get("involves"), list) and raw["involves"]:
            entry["involves"] = [str(v) for v in raw["involves"]][:5]
        if previous is not None:
            entry["previously"] = {"status": previous["status"], "at": str(previous.get("resolved_at") or "")[:10],
                                   "reason": previous.get("reason") or ""}
        data["items"].append(entry)
        existing.add(key)
        by_key[key] = entry
        if entry["external_id"]:
            by_external[str(entry["external_id"])] = entry
        staged.append(entry["id"])
        if track:
            tracked.append({"id": entry["id"], "title": title})
            data.setdefault("tracking_notice", "due")
        elif kind == "task":
            waiting.append({"id": entry["id"], "title": title, "why": why_ask})
        from_item += 1
        if run is not None:
            run["staged"] = int(run.get("staged", 0)) + 1
    _save(vault, data)
    if run is not None and items:
        state.save(vault / SWEEP_STATE_REL, sweep)
    staged += q_staged
    rejected += q_rejected
    append_event(vault, {"event": "proposals_staged", "count": len(staged), "rejected": len(rejected),
                         "queued": len(q_staged), "repeated": len(repeated), "tracked": len(tracked)})
    open_queue = sum(1 for i in data["items"] if i.get("status") == "open" and i.get("kind") in QUEUE_KINDS)
    return _common.ok(staged=staged, tracked=tracked, waiting=waiting, rejected=rejected, linked=linked,
                      repeated=repeated, queue_open=open_queue)


def _clean_options(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    out = [" ".join(str(o).split())[:200] for o in raw if str(o).strip()]
    return out[:MAX_OPTIONS]


def _same_question(entry: dict[str, Any], kind: str, key: str, title: str, anchor: str) -> bool:
    """One question, however a later run words it."""
    if entry.get("kind") != kind:
        return False
    if entry["key"] == key:
        return True
    words_a, words_b = _words(entry.get("title", "")), _words(title)
    if not words_a or not words_b:
        return False
    overlap = len(words_a & words_b) / len(words_a | words_b)
    same_anchor = bool(anchor) and anchor in {entry.get("target") or "", entry.get("source_link") or ""}
    return overlap >= 0.8 or (same_anchor and overlap >= 0.5)


def _stage_queue(vault: Path, data: dict[str, Any], raw_items: list[dict[str, Any]], run_id: str,
                 source_item: str) -> tuple[list[str], list[dict[str, Any]], list[dict[str, Any]]]:
    if not raw_items:
        return [], [], []
    per_run = int(settings.get(vault, "queue.caps.per_run").get("value") or 0)
    max_open = int(settings.get(vault, "queue.caps.open").get("value") or 0)
    open_rows = [i for i in data["items"] if i.get("status") == "open" and i.get("kind") in QUEUE_KINDS]
    closed_rows = [i for i in data["items"] if i.get("status") in ("handled", "dismissed", "answered")
                   and i.get("kind") in QUEUE_KINDS]
    stale = int(settings.get(vault, "queue.stale_days").get("value") or 0)
    from_run = sum(1 for i in data["items"] if run_id and i.get("kind") in QUEUE_KINDS and i.get("run_id") == run_id)
    stamp = state.now_iso()
    staged, repeated, rejected = [], [], []
    for raw in raw_items:
        kind = str(raw.get("kind"))
        title = " ".join(str(raw.get("title") or "").split())
        if not title:
            rejected.append({"title": "", "reason": "a question or confirmation needs a title (the question itself)"})
            continue
        key = _key({**raw, "kind": kind, "title": title})
        anchor = str(raw.get("target") or raw.get("source_link") or "")
        match = next((e for e in open_rows if _same_question(e, kind, key, title, anchor)), None)
        if match is not None:
            match["last_seen"] = stamp
            match["seen_count"] = int(match.get("seen_count") or 1) + 1
            runs = [r for r in (match.get("runs") or []) if r != run_id] + ([run_id] if run_id else [])
            match["runs"] = runs[-10:]
            told = clip(raw.get("context") or raw.get("evidence"), CONTEXT_LIMIT)
            if told and len(str(match.get("context") or "")) == 600:  # an older version cut it here
                match["context"] = told
            repeated.append({"id": match["id"], "title": match["title"], "seen_count": match["seen_count"]})
            continue
        previous = next((e for e in reversed(closed_rows) if _same_question(e, kind, key, title, anchor)), None)
        if previous is not None and raw.get("asked_again") is not True:
            before, now = _origin(previous), _origin(raw, source_item)
            # An old answer with no source to compare may have run its course.
            expired = previous["status"] == "answered" and not now and 0 < stale <= _since(previous.get("resolved_at"))
            if (not now or now & before) and not expired:
                said = f": {previous['answer']}" if previous.get("answer") else ""
                rejected.append({"title": title, "reason": f"already {previous['status']} on "
                                 f"{str(previous.get('resolved_at') or '')[:10]}{said}, and nothing new asks for it"})
                continue
        if max_open and len(open_rows) >= max_open:
            rejected.append({"title": title, "reason": f"queue full ({max_open} open): ask the owner to clear /pending"})
            continue
        if run_id and per_run and from_run >= per_run:
            rejected.append({"title": title, "reason": f"queue per-run cap ({per_run}) reached"})
            continue
        tier = str(raw.get("default_tier") or "confirm")
        if kind == "confirm" or tier not in ("silent", "confirm"):
            tier = "confirm"  # a held fact is confirm-tier by definition
        options = _clean_options(raw.get("options"))
        if kind == "confirm" and not options:
            options = ["yes", "no"]
        entry = {
            "id": _new_id(data, key), "key": key, "kind": kind, "title": title[:300],
            "person": raw.get("person") or "", "context": clip(raw.get("context") or raw.get("evidence"), CONTEXT_LIMIT),
            "source": raw.get("source") or "", "source_link": raw.get("source_link") or "",
            "target": raw.get("target") or "", "on_answer": str(raw.get("on_answer") or "")[:300],
            "options": options, "recommended": " ".join(str(raw.get("recommended") or "").split())[:200],
            "default_tier": tier, "skill": str(raw.get("skill") or DEFAULT_SKILL[kind]),
            "run_id": run_id, "runs": [run_id] if run_id else [], "source_item": source_item,
            "first_seen": stamp, "last_seen": stamp, "seen_count": 1, "staged_at": stamp,
            "aging_from": stamp, "status": "open",
        }
        if previous is not None:
            entry["previously"] = {"status": previous["status"], "at": str(previous.get("resolved_at") or "")[:10],
                                   "reason": previous.get("reason") or ""}
        data["items"].append(entry)
        open_rows.append(entry)
        staged.append(entry["id"])
        from_run += 1
    return staged, repeated, rejected


def clip(value: Any, limit: int) -> str:
    """At most ``limit`` characters, cut between words and marked, so nobody takes a part for the whole."""
    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    head = text[:limit - 1]
    cut = re.search(r"\s+\S*$", head)
    return (head[:cut.start()] if cut and cut.start() > limit // 2 else head).rstrip() + "…"


def _words(title: str) -> set[str]:
    return {w for w in re.sub(r"[^a-z0-9 ]", " ", str(title).lower()).split() if w not in STOP}


def _similar(a: str, b: str, least: float = 0.6) -> bool:
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return False
    return len(wa & wb) / len(wa | wb) >= least


def _reconcile(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    items = kwargs.get("provider_items") or []
    lookups = kwargs.get("lookups") or {}
    complete = bool(kwargs.get("provider_items_complete"))
    if not isinstance(items, list) or not isinstance(lookups, dict):
        return _common.error("'provider_items' must be a list of {id, title?} and 'lookups' a mapping of id to true, false or \"done\"")
    provider = {str(i.get("id")): i for i in items if isinstance(i, dict) and i.get("id")}
    data = _store(vault)
    known = {str(i.get("external_id")) for i in data["items"] if i.get("external_id")}
    orphaned, unchecked, finished, conflicts, present = [], [], [], [], 0
    stamp = state.now_iso()
    for item in data["items"]:
        ext = str(item.get("external_id") or "")
        if item.get("status") not in ACTIVE or not ext:
            continue
        gone = lookups.get(ext) is False or (ext not in provider and ext not in lookups and complete)
        if (provider.get(ext) or {}).get("done") is True or lookups.get(ext) == "done":
            row = {"id": item["id"], "title": item["title"], "external_id": ext}
            if item.get("reopened_at"):
                conflicts.append(row)  # the owner reopened it here; the provider has not caught up
                continue
            item.update(was=item["status"], status="handled", resolved_at=stamp, closed_by="provider",
                        note="Closed in the tasks system")
            finished.append(row)
        elif ext in provider or lookups.get(ext) is True:
            present += 1
            item.pop("reopened_at", None)
        elif gone:
            item["status"] = "orphaned"
            item["orphaned_at"] = stamp
            orphaned.append({"id": item["id"], "title": item["title"], "external_id": ext})
        else:
            unchecked.append({"id": item["id"], "external_id": ext})
    unknown = [{"id": pid, "title": str(p.get("title") or "")} for pid, p in provider.items() if pid not in known]
    _save(vault, data)
    open_count = sum(1 for i in data["items"] if i.get("status") in ACTIVE)
    append_event(vault, {"event": "proposals_reconciled", "orphaned": len(orphaned), "unknown": len(unknown),
                         "finished": len(finished)})
    return _common.ok(finished=finished, conflicts=conflicts, orphaned=orphaned, unknown=unknown, unchecked=unchecked,
                      counts={"open": open_count, "linked_present": present, "orphaned_now": len(orphaned),
                              "finished_now": len(finished),
                              "unknown_in_provider": len(unknown), "unchecked": len(unchecked),
                              "provider_items": len(provider)},
                      note="conflicts: reopened here but still done in the provider, so reopen them there; orphaned entries are kept (status orphaned), never deleted; unknown provider items are listed, not imported")


def _duplicates(vault: Path) -> dict[str, Any]:
    rows = [i for i in _store(vault)["items"] if i.get("status") in ACTIVE]
    pairs = []
    for n, a in enumerate(rows):
        for b in rows[n + 1:]:
            if a.get("kind") != b.get("kind"):
                continue
            if a["key"] == b["key"] or _similar(a.get("title", ""), b.get("title", "")):
                pairs.append({"a": {"id": a["id"], "title": a["title"], "external_id": a.get("external_id") or ""},
                              "b": {"id": b["id"], "title": b["title"], "external_id": b.get("external_id") or ""}})
    return _common.ok(pairs=pairs, count=len(pairs),
                      note="orphaned entries are excluded; run reconcile first so both sides of each pair still exist")


def _list(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    status = str(kwargs.get("status") or "open")
    kind = kwargs.get("kind")
    person = str(kwargs.get("person") or "").strip().lower()
    words = str(kwargs.get("query") or "").lower().split()

    def matches(i: dict[str, Any]) -> bool:
        hay = " ".join(str(i.get(k) or "") for k in ("title", "context", "target", "person")).lower()
        return all(w in hay for w in words)

    rows = [
        {k: v for k, v in i.items() if k != "key"}
        for i in _store(vault)["items"]
        if (status == "all" or i.get("status") == status or (status == "active" and i.get("status") in ACTIVE))
        and (not kind or i.get("kind") == kind)
        and (not person or str(i.get("person") or "").lower() == person)
        and (not words or matches(i))
    ]
    return _common.ok(proposals=rows, count=len(rows), visibility="owner only")


def _since(stamp: Any) -> float:
    """Days since an ISO time (0 when unreadable)."""
    try:
        then = datetime.fromisoformat(str(stamp))
    except (TypeError, ValueError):
        return 0.0
    if then.tzinfo is None:
        then = then.astimezone()
    return (datetime.now().astimezone() - then).total_seconds() / 86400


def _age(vault: Path, data: dict[str, Any]) -> dict[str, Any]:
    stale = int(settings.get(vault, "queue.stale_days").get("value") or 0)
    reask, closed, apply_default = [], [], []
    if stale <= 0:
        return {"reask": reask, "closed": closed, "apply_default": apply_default, "stale_days": stale}
    stamp = state.now_iso()
    for item in data["items"]:
        if item.get("status") != "open" or item.get("kind") not in QUEUE_KINDS:
            continue
        if not item.get("reasked_at"):
            if _since(item.get("aging_from") or item.get("first_seen")) >= stale:
                item["reasked_at"] = stamp
                reask.append({"id": item["id"], "title": item["title"], "recommended": item.get("recommended") or ""})
            continue
        if _since(item["reasked_at"]) < stale:
            continue
        item["resolved_at"] = stamp
        item["was"] = "open"
        if item.get("default_tier") == "silent" and item.get("recommended"):
            item["status"] = "defaulted"
            item["answer"] = item["recommended"]
            apply_default.append(_route(item))
        else:
            item["status"] = "no-answer"
        closed.append({"id": item["id"], "title": item["title"], "status": item["status"]})
    if reask or closed:
        append_event(vault, {"event": "queue_aged", "reasked": len(reask), "closed": len(closed)})
    return {"reask": reask, "closed": closed, "apply_default": apply_default, "stale_days": stale}


def _route(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item["id"], "kind": item["kind"], "title": item["title"], "answer": item.get("answer") or "",
        "skill": item.get("skill") or DEFAULT_SKILL.get(item["kind"], "core"), "on_answer": item.get("on_answer") or "",
        "target": item.get("target") or "", "person": item.get("person") or "",
        "source_link": item.get("source_link") or "",
        "gate": ("apply through the owning skill's review gates; the owner's answer approves this item only"
                 if item.get("status") == "answered" else
                 "silent-tier default after no answer: apply as a silent write with this entry as the source"),
    }


def _sort_stamp(item: dict[str, Any]) -> str:
    return str(item.get("first_seen") or item.get("staged_at") or "")


def _pending_rows(data: dict[str, Any]) -> list[tuple[str, str, list[dict[str, Any]]]]:
    open_rows = [i for i in data["items"] if i.get("status") == "open"]
    return [(kind, label, sorted((i for i in open_rows if i.get("kind") == kind), key=_sort_stamp))
            for kind, label in GROUPS]


def _view(item: dict[str, Any], n: int, stale: int) -> dict[str, Any]:
    row = {"n": n, "id": item["id"], "kind": item["kind"], "title": item["title"],
           "person": item.get("person") or "", "source": item.get("source") or "",
           "source_link": item.get("source_link") or "", "since": _sort_stamp(item)[:10]}
    if item["kind"] in QUEUE_KINDS:
        row.update(context=item.get("context") or "", on_answer=item.get("on_answer") or "",
                   options=item.get("options") or [], recommended=item.get("recommended") or "",
                   seen_count=int(item.get("seen_count") or 1), last_seen=str(item.get("last_seen") or "")[:10],
                   skill=item.get("skill") or "", default_tier=item.get("default_tier") or "confirm",
                   asked_again=bool(item.get("reasked_at")))
        if item.get("reasked_at") and stale > 0:
            row["closes_after_days"] = stale
    else:
        row.update(due=item.get("due") or "", window=item.get("window") or "", evidence=item.get("evidence") or "")
    for field in ("previously", "why_ask", "involves"):
        if item.get(field):
            row[field] = item[field]
    return row


def _previous_line(row: dict[str, Any]) -> str:
    was = row["previously"]
    return f"   - Asked again: you marked it {was['status']} on {was['at']}"


def _picked_up_lines(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return []
    lines = [f"## Picked up without asking ({len(rows)})", "",
             "TARS is tracking these. Do nothing to keep them, or say for example "
             "\"drop 7, not mine\" or \"8 handled\".", ""]
    for row in rows:
        who = f" ({row['person']})" if row.get("person") else ""
        when = f", due {row['due']}" if row.get("due") else f", {row['window']}" if row.get("window") else ""
        lines.append(f"{row['n']}. **{row['title']}**{who}{when}")
        if row.get("previously"):
            lines.append(_previous_line(row))
        if row.get("evidence"):
            lines.append(f"   - Evidence: {row['evidence']}")
        src = row.get("source_link") or row.get("source")
        if src:
            lines.append(f"   - Source: {src}")
    return lines + [""]


def _markdown(groups: list[dict[str, Any]], total: int, day: str, picked: list[dict[str, Any]],
              notices: list[str]) -> str:
    lines = [f"# Pending on you, {day}", ""]
    for notice in notices:
        lines += [f"> {notice}", ""]
    if not total:
        return "\n".join(lines + ["Nothing is waiting on you.", ""] + _picked_up_lines(picked))
    lines += [f"{total} open. Answer in one reply by number, for example "
              "\"1 yes, 2 the second option, 4 skip\". Say \"what's pending\" or use `/pending` to answer.", ""]
    for group in groups:
        if not group["items"]:
            continue
        lines += [f"## {group['label']} ({len(group['items'])})", ""]
        for row in group["items"]:
            seen = f", raised {row['seen_count']} times" if row.get("seen_count", 1) > 1 else ""
            who = f" ({row['person']})" if row.get("person") else ""
            lines.append(f"{row['n']}. **{row['title']}**{who}, since {row['since']}{seen}")
            if row.get("asked_again"):
                lines.append("   - Asked again: with no answer it closes as \"no answer\""
                             + (", and the default applies" if row.get("default_tier") == "silent" else "") + ".")
            if row.get("previously"):
                lines.append(_previous_line(row))
            for label, key in (("Why", "context"), ("Evidence", "evidence"), ("Due", "due"), ("When", "window"),
                               ("With your answer", "on_answer")):
                if row.get(key):
                    lines.append(f"   - {label}: " + str(row[key]).replace("\n", "\n     "))
            if row.get("options"):
                rec = f" (recommended: {row['recommended']})" if row.get("recommended") else ""
                lines.append(f"   - Options: {' / '.join(row['options'])}{rec}")
            elif row.get("recommended"):
                lines.append(f"   - Recommended: {row['recommended']}")
            src = row.get("source_link") or row.get("source")
            if src:
                lines.append(f"   - Source: {src}")
        lines.append("")
    return "\n".join(lines + _picked_up_lines(picked))


def _recovery_notice(rec: dict[str, Any]) -> str:
    day = str(rec.get("at") or "")[:10]
    kept = f" The unreadable file is kept at {rec['set_aside']}." if rec.get("set_aside") else ""
    if rec.get("restored_from"):
        return (f"The queue file was {rec['problem']} on {day}. TARS restored it from the copy saved "
                f"{str(rec.get('copy_time') or '')[:16].replace('T', ' ')}; anything newer is lost.{kept}")
    return f"The queue file was {rec['problem']} on {day} and no good copy exists, so the queue started empty.{kept}"


def _pending(vault: Path, data: dict[str, Any], limit: int = 0) -> dict[str, Any]:
    stale = int(settings.get(vault, "queue.stale_days").get("value") or 0)
    groups, numbers, n = [], {}, 0
    for kind, label, rows in _pending_rows(data):
        views = []
        for item in rows:
            n += 1
            numbers[str(n)] = item["id"]
            views.append(_view(item, n, stale))
        groups.append({"kind": kind, "label": label, "count": len(views), "items": views})
    flat = [row for g in groups for row in g["items"]]
    waiting = n
    # Tracked items the owner has not been shown yet. A full listing shows them once;
    # the briefing's short one leaves them for it.
    fresh = sorted((i for i in data["items"] if i.get("status") == "tracked" and not i.get("shown_at")), key=_sort_stamp)
    picked = []
    for item in fresh:
        n += 1
        numbers[str(n)] = item["id"]
        picked.append(_view(item, n, stale))
    stamp = state.now_iso()
    data["listing"] = {"at": stamp, "numbers": numbers}
    notices = []
    if data.get("recovered"):
        notices.append(_recovery_notice(data["recovered"]))
    if data.get("tracking_notice") == "due":
        notices.append(TRACKING_NOTICE)
    if limit <= 0:
        for item in fresh:
            item["shown_at"] = stamp
        data.pop("recovered", None)
        if data.get("tracking_notice") == "due":
            data["tracking_notice"] = stamp
    counts = {g["kind"]: g["count"] for g in groups}
    counts["total"] = waiting
    counts["picked_up"] = len(picked)
    counts["tracked"] = sum(1 for i in data["items"] if i.get("status") == "tracked")
    markdown = _markdown(groups, waiting, knowledge.today(), picked, notices)
    if limit > 0:
        top = flat[:limit]
        groups = [{**g, "items": [r for r in g["items"] if r in top]} for g in groups]
        picked = picked[:limit]
    return {"groups": groups, "counts": counts, "top": flat[:3], "picked_up": picked, "notices": notices,
            "markdown": markdown,
            "numbered_at": data["listing"]["at"]}


def _resolve(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    decision = str(kwargs.get("decision") or "")
    if decision not in DECISIONS:
        return _common.error("pass ids (or numbers) and a decision: " + ", ".join(DECISIONS))
    if decision == "promote" and kwargs.get("approved") is not True:
        return _common.error("promotion creates real tasks: pass approved=true only after the user's reply")
    reason = str(kwargs.get("reason") or "")
    if reason and decision not in ("dismiss", "skip"):
        return _common.error("'reason' goes with dismiss; handled and done need none")
    if reason and reason not in REASONS:
        return _common.error("reason must be one of: " + ", ".join(REASONS))
    data = _store(vault)
    ids = [str(i) for i in (kwargs.get("ids") or [])]
    listing = (data.get("listing") or {}).get("numbers") or {}
    unknown_numbers = []
    for num in kwargs.get("numbers") or []:
        target = listing.get(str(num))
        if target:
            ids.append(target)
        else:
            unknown_numbers.append(num)
    answers_raw = kwargs.get("answers") or {}
    if not isinstance(answers_raw, dict):
        return _common.error("'answers' maps an id or a number to the owner's answer text")
    answers = {listing.get(str(k), str(k)): str(v) for k, v in answers_raw.items()}
    ids += [i for i in answers if i not in ids]
    ids = list(dict.fromkeys(ids))
    if not ids:
        return _common.error("pass ids or numbers (numbers come from the last pending listing)")
    # Older files can hold two entries with one id: the active one wins.
    by_id = {i["id"]: i for i in sorted(data["items"], key=lambda i: i.get("status") in ACTIVE)}
    done, refused, not_open = [], [], []
    stamp = state.now_iso()
    for item_id in ids:
        item = by_id.get(item_id)
        wanted = REOPENABLE if decision == "reopen" else ACTIVE
        if item is None or item.get("status") not in wanted:
            not_open.append(item_id)
            continue
        kind = item.get("kind")
        if decision == "reopen" and any(e is not item and e["key"] == item["key"] and e.get("status") in ACTIVE
                                        for e in data["items"]):
            refused.append({"id": item_id, "reason": "a newer entry for the same item is already active"})
            continue
        if decision in ("track", "done") and kind != "task":
            refused.append({"id": item_id, "reason": f"only tasks can be marked {DECISIONS[decision]}"})
            continue
        if decision == "promote" and kind != "task":
            refused.append({"id": item_id, "reason": f"only tasks are promoted; a {kind} is answered or skipped"})
            continue
        if decision == "discussed" and kind != "discussion":
            refused.append({"id": item_id, "reason": "only discussion points are marked discussed"})
            continue
        if decision == "answer":
            if kind not in QUEUE_KINDS:
                refused.append({"id": item_id, "reason": "only questions and confirmations take an answer"})
                continue
            text = " ".join(str(answers.get(item_id, kwargs.get("answer") or "")).split())
            if not text:
                refused.append({"id": item_id, "reason": "no answer text for this item"})
                continue
            item["answer"] = text[:600]
        if decision == "defer":
            item["aging_from"] = stamp
            item.pop("reasked_at", None)
            item["deferred_at"] = stamp
        elif decision == "track":
            item["status"] = "tracked"
            item["shown_at"] = stamp  # the owner just decided it
        elif decision == "reopen":
            item["status"] = item.pop("was", "open")
            for field in ("resolved_at", "reason", "note", "answer", "reasked_at", "closed_by"):
                item.pop(field, None)
            if item.get("external_id"):
                item["reopened_at"] = stamp
            if kind in QUEUE_KINDS:
                item["aging_from"] = stamp
        else:
            item["was"] = item["status"]
            item["status"] = DECISIONS[decision]
            item["resolved_at"] = stamp
            if reason:
                item["reason"] = reason
            if kwargs.get("note"):
                item["note"] = " ".join(str(kwargs["note"]).split())[:300]
        view = {k: v for k, v in item.items() if k != "key"}
        if decision == "answer":
            view["route"] = _route(item)
        done.append(view)
    _save(vault, data)
    append_event(vault, {"event": "proposals_resolved", "decision": decision, "count": len(done),
                         **({"reason": reason} if reason else {})})
    linked = any(i.get("external_id") for i in done)
    close = "close each item that has an external_id in the tasks provider too" if linked else None
    nxt = {"handled": close, "done": close, "dismiss": close, "skip": close,
           "reopen": "reopen each item that has an external_id in the tasks provider too" if linked else None,
           "promote": "create each item in the tasks provider",
           "answer": "hand each answer to its route.skill, which applies it through its review gates"}.get(decision)
    return _common.ok(decision=decision, items=done, refused=refused, not_open=not_open,
                      unknown_numbers=unknown_numbers, next=nxt)


def proposals(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    with state.locked(vault_p, STORE_REL):
        return _run(vault_p, kwargs)


def _run(vault_p: Path, kwargs: dict[str, Any]) -> dict:
    action = str(kwargs.get("action") or "list")
    if action == "stage":
        return _stage(vault_p, kwargs)
    if action == "list":
        return _list(vault_p, kwargs)
    if action == "resolve":
        return _resolve(vault_p, kwargs)
    if action == "reconcile":
        return _reconcile(vault_p, kwargs)
    if action == "duplicates":
        return _duplicates(vault_p)
    if action in ("pending", "age"):
        data = _store(vault_p)
        if action == "pending":
            result = _pending(vault_p, data, max(0, int(kwargs.get("limit") or 0)))
        else:
            result = _age(vault_p, data)
        _save(vault_p, data)
        return _common.ok(**result, visibility="owner only")
    return _common.error("action must be stage, list, pending, resolve, age, reconcile or duplicates")
