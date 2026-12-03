"""understanding_check — Pick up to five beliefs worth re-checking this week.

A belief is a living note's current statement (its Summary or Current state).
Beliefs contradicted by newer evidence come first: records (journal, archive)
dated after the note's ``tars-last-confirmed`` that link to it. Then the
oldest-confirmed beliefs. The weekly briefing asks the user about each one;
a confirmation stamps ``tars-last-confirmed`` (silent tier), a correction goes
through ``update_section``.

Arguments: limit (default 5, max 5).
Returns {beliefs: [{path, statement, last_confirmed, newer_records: [...]}]}.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from .. import _common, knowledge


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def _statement(body: str) -> str:
    for heading in ("Current state", "Summary"):
        text = knowledge.get_section(body, heading)
        if text and text.strip():
            return " ".join(text.split())[:300]
    return ""


def understanding_check(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    limit = max(1, min(5, int(kwargs.get("limit") or 5)))
    candidates = []
    for rel, path in knowledge.iter_notes(vault_p):
        if not rel.startswith("memory/") or rel.startswith("memory/decisions/"):
            continue
        fm, body = knowledge.read_fm(path)
        if knowledge.is_superseded(fm) or knowledge.nature(rel, fm) != "living":
            continue
        statement = _statement(body)
        if not statement:
            continue
        confirmed = _day(fm.get("tars-last-confirmed")) or _day(fm.get("tars-modified")) or _day(fm.get("tars-created"))
        candidates.append({"path": rel, "fm": fm, "statement": statement, "confirmed": confirmed})
    records = []  # one pass over records: (path, date, lower-cased link targets)
    for rel, path in knowledge.iter_notes(vault_p):
        if rel.startswith("memory/") and not rel.startswith("memory/decisions/"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "[[" not in text:
            continue
        fm, _ = _common.split_frontmatter(text)
        fm = fm or {}
        when = _day(fm.get("tars-date")) or _day(fm.get("tars-as-of")) or _day(fm.get("tars-created"))
        if when:
            records.append((rel, when, {link.lower() for link in knowledge.links_in(text)}))
    for cand in candidates:
        names = {n.lower() for n in knowledge.note_names(cand["path"], cand["fm"])}
        newer = [{"path": rel, "date": when.isoformat()} for rel, when, links in records
                 if links & names and (cand["confirmed"] is None or when > cand["confirmed"])]
        cand["newer"] = sorted(newer, key=lambda r: r["date"], reverse=True)[:3]
    candidates.sort(key=lambda c: (0 if c["newer"] else 1, c["confirmed"] or date.min))
    beliefs = [{
        "path": c["path"],
        "statement": c["statement"],
        "last_confirmed": c["confirmed"].isoformat() if c["confirmed"] else None,
        "newer_records": c["newer"],
    } for c in candidates[:limit]]
    return _common.ok(beliefs=beliefs,
                      note="Ask about one belief at a time. Confirmed: stamp tars-last-confirmed. Corrected: update_section.")
