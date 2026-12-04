"""replace_text — Replace an exact passage in a note.

Arguments:
  vault, file: required.
  old:   required. Exact text to replace (must occur once unless ``all``).
  new:   required. Replacement text ('' deletes the passage).
  all:   optional bool. Replace every occurrence.
  source: optional. Added to ``## Sources`` on living notes.
  tier:  optional changelog label (default silent).

Living notes are stamped ``tars-last-confirmed`` and may not gain dated headings.
Returns {status: ok, path, replacements}.
"""
from __future__ import annotations

from typing import Any

from .. import _common, knowledge
from . import _living
from .update_section import check_living_content


def replace_text(**kwargs: Any) -> dict:
    old = kwargs.get("old")
    new = kwargs.get("new")
    if not isinstance(old, str) or not old:
        return _common.error("missing 'old' (non-empty string)")
    if not isinstance(new, str):
        return _common.error("'new' must be a string")
    try:
        note = _living.load(kwargs.get("vault"), kwargs.get("file"), "replace_text",
                             allow_protected=bool(kwargs.get("allow_protected_paths")))
    except _living.NoteError as exc:
        return _common.error(str(exc))
    count = note["body"].count(old)
    if count == 0:
        return _common.error("'old' text not found in the note body")
    if count > 1 and not kwargs.get("all"):
        return _common.error(f"'old' text occurs {count} times; pass a longer passage or all=true")
    problem = check_living_content(note, new)
    if problem:
        return _common.error(problem)
    start = note["body"].find(knowledge.HUB_START)
    if start >= 0 and start <= note["body"].find(old) <= note["body"].find(knowledge.HUB_END):
        return _common.error("the generated hub block is maintained by refresh_hub")
    body = note["body"].replace(old, new) if kwargs.get("all") else note["body"].replace(old, new, 1)
    if kwargs.get("source"):
        body = knowledge.add_source(body, str(kwargs["source"]))
    _living.save(note, note["fm"], body, tool="replace_text", summary=f"replaced {count if kwargs.get('all') else 1} passage(s)",
                 tier=str(kwargs.get("tier") or "silent"))
    return _common.ok(path=note["rel"], replacements=count if kwargs.get("all") else 1)
