"""plan_note_migration — Break an append-log living note into a migration plan.

The deterministic half of ``maintain migrate-memory``: lists the note type's
fixed sections, maps existing undated sections onto them, and extracts every
dated block newest first so the agent can fold them in (newest wins) and list
the conflicts it cannot resolve. Read-only.

Arguments: vault, file (required).
Returns {status: ok, path, type, template_sections, mapped, unmapped_sections,
         dated_blocks: [{heading, date, text}], keys_outside_schema}.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from ..validators import allowed_keys
from .. import _common, knowledge
from . import _living

_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def _date_key(text: str) -> str:
    m = _ISO.search(text)
    if m:
        return m.group(0)
    m = re.search(r"\b([a-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", text, re.IGNORECASE)
    if m and m.group(1).lower() in _MONTHS:
        return f"{m.group(3)}-{_MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b", text)
    if m:
        year = m.group(3) if len(m.group(3)) == 4 else "20" + m.group(3)
        return f"{year}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    return ""


def plan_note_migration(**kwargs: Any) -> dict:
    try:
        note = _living.load(kwargs.get("vault"), kwargs.get("file"), "plan_note_migration")
    except _living.NoteError as exc:
        return _common.error(str(exc))
    type_name, schema = _living.schema_for(note["vault"], note["tags"])
    template = [str(s) for s in (schema.get("sections") or [])]
    lines = note["body"].split("\n")
    dated, mapped, unmapped = [], {}, []
    # Walk every heading level so nested dated blocks are found too.
    headings = []
    for idx, line in enumerate(lines):
        m = knowledge.HEADING_RE.match(line)
        if m:
            headings.append((idx, len(m.group(1)), m.group(2).strip()))
    for pos, (idx, depth, text) in enumerate(headings):
        end = len(lines)
        for nidx, ndepth, _t in headings[pos + 1:]:
            if ndepth <= depth:
                end = nidx
                break
        block = "\n".join(lines[idx + 1:end]).strip()
        if knowledge.is_dated_heading(text) and text.lower() != "milestones":
            dated.append({"heading": text, "date": _date_key(text), "level": depth, "text": block})
        elif depth == 2:
            best, best_score = None, 0.0
            for name in template:
                score = SequenceMatcher(None, text.lower(), name.lower()).ratio()
                if score > best_score:
                    best, best_score = name, score
            if best and best_score >= 0.6:
                mapped.setdefault(best, []).append(text)
            else:
                unmapped.append(text)
    dated.sort(key=lambda d: d["date"], reverse=True)
    allowed = allowed_keys(schema)
    outside = sorted(k for k in note["fm"] if str(k).startswith("tars-") and k not in allowed) if schema else []
    return _common.ok(
        path=note["rel"], type=type_name, nature=note["nature"], template_sections=template,
        mapped=mapped, unmapped_sections=unmapped, dated_blocks=dated,
        dated_block_count=len(dated), keys_outside_schema=outside,
    )
