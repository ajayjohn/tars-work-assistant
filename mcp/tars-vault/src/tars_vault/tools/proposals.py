"""proposals — The owner's private queue of candidates waiting for approval.

Staging a candidate is not creating a task. A candidate is a ``task`` or a
``discussion`` point (something to raise with a person; closed when discussed).
The queue lives in ``_system/proposals.json``: owner-local, never indexed, never
sent anywhere. When the tasks provider declares ``supports_proposed``, the skill
also stages the item there (in the owner's private proposed view) and passes
the provider's id as ``external_id``.

Actions:
  stage    {items: [{kind, title, person?, due?, source, source_link?, evidence?, external_id?}],
            run_id?, source_item?} -> staged ids; rejects duplicates and anything
            past ``sweep.caps.per_item`` (per source item) or ``sweep.caps.per_run``.
  list     {status?: open, kind?, person?} -> the owner's queue.
  reconcile {provider_items: [{id, title?, status?}], lookups?: {id: true|false},
            provider_items_complete?: bool} -> compares open entries that carry an
            ``external_id`` with what the agent read from the tasks provider
            (the helper never calls providers). An entry is marked ``orphaned``
            (never deleted) when a lookup says its id is gone, or when its id is
            absent from a complete provider listing. Returns orphaned, unknown
            (provider items the ledger does not know), unchecked and counts.
  duplicates {} -> likely duplicate pairs among open entries (same key or
            similar titles); orphaned entries are left out, so both sides of
            every pair still exist. Run reconcile first.
  resolve  {ids, decision: promote|dismiss|discussed|defer, approved?} ->
            ``promote`` needs approved=true (the user's reply) and returns the
            items for the skill to create in the tasks provider.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from .. import _common, settings, state
from ..telemetry import append_event
from .sweep_state import STATE_REL as SWEEP_STATE_REL

STORE_REL = "_system/proposals.json"
KINDS = {"task", "discussion"}
DECISIONS = {"promote": "promoted", "dismiss": "dismissed", "discussed": "discussed", "defer": "open"}
STOP = {"a", "an", "the", "to", "for", "of", "and", "or", "on", "in", "with", "about", "re"}


def _key(item: dict[str, Any]) -> str:
    title = re.sub(r"[^a-z0-9 ]", "", str(item.get("title") or "").lower())
    title = re.sub(r"\s+", " ", title).strip()
    person = str(item.get("person") or "").strip().lower()
    return hashlib.sha1(f"{item.get('kind')}|{person}|{title}".encode()).hexdigest()[:12]


def _store(vault: Path) -> dict[str, Any]:
    data = state.load(vault / STORE_REL)
    data.setdefault("items", [])
    return data


def _stage(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    items = kwargs.get("items") or []
    if not isinstance(items, list) or not items:
        return _common.error("'items' must be a non-empty list")
    per_item = int(settings.get(vault, "sweep.caps.per_item").get("value") or 0)
    per_run = int(settings.get(vault, "sweep.caps.per_run").get("value") or 0)
    run_id = str(kwargs.get("run_id") or "")
    source_item = str(kwargs.get("source_item") or "")
    sweep = state.load(vault / SWEEP_STATE_REL) if run_id else {}
    run = (sweep.get("runs") or {}).get(run_id) if run_id else None
    if run_id and run is None:
        return _common.error("unknown run_id: call sweep_state(action=start) first")
    data = _store(vault)
    existing = {i["key"] for i in data["items"] if i.get("status") == "open"}
    by_key = {i["key"]: i for i in data["items"] if i.get("status") == "open"}
    by_external = {str(i.get("external_id")): i for i in data["items"]
                   if i.get("external_id") and i.get("status") in ("open", "promoted")}
    linked: list[dict[str, Any]] = []
    from_item = sum(1 for i in data["items"] if source_item and i.get("source_item") == source_item and i.get("run_id") == run_id)
    staged, rejected = [], []
    for raw in items:
        if not isinstance(raw, dict):
            continue
        kind = str(raw.get("kind") or "task")
        title = str(raw.get("title") or "").strip()
        if kind not in KINDS or not title:
            rejected.append({"title": title, "reason": "kind must be task or discussion, with a title"})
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
            covered = next((i for i in data["items"] if i.get("status") == "open" and i.get("source_item") == source_item
                            and not i.get("external_id") and _similar(i.get("title", ""), title)), None)
        if covered is not None and external and not covered.get("external_id"):
            # Already covered: link the provider id to the existing entry instead of a second one.
            covered["external_id"] = external
            by_external[external] = covered
            linked.append({"id": covered["id"], "external_id": external})
            continue
        if key in existing:
            rejected.append({"title": title, "reason": "already proposed"})
            continue
        if run is not None:
            if source_item and from_item >= per_item:
                rejected.append({"title": title, "reason": f"per-item cap ({per_item}) reached"})
                continue
            if int(run.get("staged", 0)) >= per_run:
                rejected.append({"title": title, "reason": f"per-run cap ({per_run}) reached"})
                continue
        entry = {
            "id": key, "key": key, "kind": kind, "title": title,
            "person": raw.get("person") or "", "due": raw.get("due") or "",
            "source": raw.get("source") or "", "source_link": raw.get("source_link") or "",
            "evidence": str(raw.get("evidence") or "")[:400], "external_id": raw.get("external_id") or "",
            "run_id": run_id, "source_item": source_item, "staged_at": state.now_iso(), "status": "open",
        }
        data["items"].append(entry)
        existing.add(key)
        by_key[key] = entry
        if entry["external_id"]:
            by_external[str(entry["external_id"])] = entry
        staged.append(key)
        from_item += 1
        if run is not None:
            run["staged"] = int(run.get("staged", 0)) + 1
    state.save(vault / STORE_REL, data)
    if run is not None:
        state.save(vault / SWEEP_STATE_REL, sweep)
    append_event(vault, {"event": "proposals_staged", "count": len(staged), "rejected": len(rejected)})
    return _common.ok(staged=staged, rejected=rejected, linked=linked)


def _words(title: str) -> set[str]:
    return {w for w in re.sub(r"[^a-z0-9 ]", " ", str(title).lower()).split() if w not in STOP}


def _similar(a: str, b: str) -> bool:
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return False
    return len(wa & wb) / len(wa | wb) >= 0.6


def _reconcile(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    items = kwargs.get("provider_items") or []
    lookups = kwargs.get("lookups") or {}
    complete = bool(kwargs.get("provider_items_complete"))
    if not isinstance(items, list) or not isinstance(lookups, dict):
        return _common.error("'provider_items' must be a list of {id, title?} and 'lookups' a mapping of id to true/false")
    provider = {str(i.get("id")): i for i in items if isinstance(i, dict) and i.get("id")}
    data = _store(vault)
    known = {str(i.get("external_id")) for i in data["items"] if i.get("external_id")}
    orphaned, unchecked, present = [], [], 0
    stamp = state.now_iso()
    for item in data["items"]:
        ext = str(item.get("external_id") or "")
        if item.get("status") != "open" or not ext:
            continue
        gone = lookups.get(ext) is False or (ext not in provider and ext not in lookups and complete)
        if ext in provider or lookups.get(ext) is True:
            present += 1
        elif gone:
            item["status"] = "orphaned"
            item["orphaned_at"] = stamp
            orphaned.append({"id": item["id"], "title": item["title"], "external_id": ext})
        else:
            unchecked.append({"id": item["id"], "external_id": ext})
    unknown = [{"id": pid, "title": str(p.get("title") or "")} for pid, p in provider.items() if pid not in known]
    state.save(vault / STORE_REL, data)
    open_count = sum(1 for i in data["items"] if i.get("status") == "open")
    append_event(vault, {"event": "proposals_reconciled", "orphaned": len(orphaned), "unknown": len(unknown)})
    return _common.ok(orphaned=orphaned, unknown=unknown, unchecked=unchecked,
                      counts={"open": open_count, "linked_present": present, "orphaned_now": len(orphaned),
                              "unknown_in_provider": len(unknown), "unchecked": len(unchecked),
                              "provider_items": len(provider)},
                      note="orphaned entries are kept (status orphaned), never deleted; unknown provider items are listed, not imported")


def _duplicates(vault: Path) -> dict[str, Any]:
    rows = [i for i in _store(vault)["items"] if i.get("status") == "open"]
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
    rows = [
        {k: v for k, v in i.items() if k != "key"}
        for i in _store(vault)["items"]
        if (status == "all" or i.get("status") == status)
        and (not kind or i.get("kind") == kind)
        and (not person or str(i.get("person") or "").lower() == person)
    ]
    return _common.ok(proposals=rows, count=len(rows), visibility="owner only")


def _resolve(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any]:
    ids = [str(i) for i in (kwargs.get("ids") or [])]
    decision = str(kwargs.get("decision") or "")
    if not ids or decision not in DECISIONS:
        return _common.error("pass ids and a decision: promote, dismiss, discussed or defer")
    if decision == "promote" and kwargs.get("approved") is not True:
        return _common.error("promotion creates real tasks: pass approved=true only after the user's reply")
    data = _store(vault)
    done = []
    for item in data["items"]:
        if item["id"] in ids and item.get("status") == "open":
            item["status"] = DECISIONS[decision]
            item["resolved_at"] = state.now_iso()
            done.append({k: v for k, v in item.items() if k != "key"})
    state.save(vault / STORE_REL, data)
    append_event(vault, {"event": "proposals_resolved", "decision": decision, "count": len(done)})
    return _common.ok(decision=decision, items=done,
                      next=("create each item in the tasks provider" if decision == "promote" else None))


def proposals(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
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
    return _common.error("action must be stage, list, resolve, reconcile or duplicates")
