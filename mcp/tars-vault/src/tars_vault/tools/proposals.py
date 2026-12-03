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
        staged.append(key)
        from_item += 1
        if run is not None:
            run["staged"] = int(run.get("staged", 0)) + 1
    state.save(vault / STORE_REL, data)
    if run is not None:
        state.save(vault / SWEEP_STATE_REL, sweep)
    append_event(vault, {"event": "proposals_staged", "count": len(staged), "rejected": len(rejected)})
    return _common.ok(staged=staged, rejected=rejected)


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
    return _common.error("action must be stage, list or resolve")
