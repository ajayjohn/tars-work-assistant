"""update_section — Replace one ``## heading`` section of a note in place.

The knowledge-model write for living notes (``memory/**``): state the current
truth in the section, drop what it replaces, never append a dated block.

Arguments:
  vault:   required.
  file:    required. Vault-relative path.
  heading: required. Section heading without ``#`` (created if missing, in
           template order when the note type defines one).
  content: required. New section body (Markdown, no heading line).
  source:  optional. Where the fact came from (a wikilink or short citation);
           added to the note's ``## Sources`` list (newest first, at most 10).
  tier:    optional ``silent`` | ``confirmed`` (changelog label; default silent).

Living notes get ``tars-last-confirmed`` and ``tars-modified`` set to today and
refuse dated headings. ``## Milestones`` holds at most seven entries. The
generated hub block cannot be edited here; use ``refresh_hub``.

Returns {status: ok, path, heading, created, nature}.
"""
from __future__ import annotations

from typing import Any

from .. import _common, knowledge
from . import _living


def update_section(**kwargs: Any) -> dict:
    heading = str(kwargs.get("heading") or "").strip().lstrip("#").strip()
    content = kwargs.get("content")
    if not heading:
        return _common.error("missing 'heading'")
    if not isinstance(content, str):
        return _common.error("'content' must be a string")
    try:
        note = _living.load(kwargs.get("vault"), kwargs.get("file"), "update_section",
                             allow_protected=bool(kwargs.get("allow_protected_paths")))
    except _living.NoteError as exc:
        return _common.error(str(exc))
    problem = check_living_content(note, content, heading)
    if problem:
        return _common.error(problem)
    if heading.lower() == knowledge.MILESTONES_HEADING.lower():
        items = knowledge.bullet_items(content)
        if len(items) > knowledge.MILESTONES_MAX:
            return _common.error(
                f"Milestones holds at most {knowledge.MILESTONES_MAX} one-line turning points; "
                f"got {len(items)}. Keep the ones worth remembering; history stays in records."
            )
    order = _living.section_order(note["vault"], note["tags"])
    body, created = knowledge.set_section(note["body"], heading, content, order=order)
    if kwargs.get("source"):
        body = knowledge.add_source(body, str(kwargs["source"]))
    tier = str(kwargs.get("tier") or "silent")
    _living.save(note, note["fm"], body, tool="update_section", summary=f"section '{heading}'", tier=tier)
    return _common.ok(path=note["rel"], heading=heading, created=created, nature=note["nature"])


def check_living_content(note: dict, content: str, heading: str = "") -> str:
    if knowledge.HUB_START in content or knowledge.HUB_END in content:
        return "the generated hub block is maintained by refresh_hub; edit other sections instead"
    if note["nature"] != knowledge.LIVING:
        return ""
    if knowledge.is_dated_heading(heading) and heading.lower() != knowledge.MILESTONES_HEADING.lower():
        return (
            f"living notes hold no dated sections ('{heading}'). Rewrite the section that the "
            "update affects so it states the current truth; history stays in records."
        )
    dated = knowledge.dated_headings(content)
    if dated:
        return (
            "living notes hold no dated update blocks (found: " + "; ".join(dated[:3]) + "). "
            "State the current truth in the section, add the source, and record turning points "
            "in Milestones (at most 7)."
        )
    return ""
