"""rename_note — Rename a subject's note, keep the old title as an alias, rewrite links.

Links are repointed at the new title. A link without display text keeps its old
wording: ``[[Old Name]]`` becomes ``[[New Name|Old Name]]``, so older notes still
read as they did when written. Piped links keep their display text.

Arguments:
  vault, file: required.
  new_title:   required. New title; becomes the file name (same folder).
Returns {status: ok, from, to, links_rewritten, alias_added}.
"""
from __future__ import annotations

import re
from typing import Any

from .. import _common, knowledge, search_index
from . import _living

_ILLEGAL = re.compile(r'[\\/:*?"<>|#^\[\]]')


def rename_note(**kwargs: Any) -> dict:
    new_title = str(kwargs.get("new_title") or "").strip()
    if not new_title:
        return _common.error("missing 'new_title'")
    if _ILLEGAL.search(new_title):
        return _common.error("new_title contains characters not allowed in file names")
    try:
        note = _living.load(kwargs.get("vault"), kwargs.get("file"), "rename_note")
    except _living.NoteError as exc:
        return _common.error(str(exc))
    old_path = note["path"]
    new_path = old_path.with_name(new_title + ".md")
    if new_path.exists():
        return _common.error(f"a note named {new_title!r} already exists in this folder")
    old_stem = old_path.stem
    old_rel_noext = note["rel"].removesuffix(".md")
    fm = dict(note["fm"])
    aliases = fm.get("aliases") or []
    aliases = [aliases] if isinstance(aliases, str) else list(aliases)
    alias_added = old_stem.lower() not in {str(a).lower() for a in aliases}
    if alias_added:
        aliases.append(old_stem)
    fm["aliases"] = aliases
    if fm.get("title"):
        fm["title"] = new_title
    _living.save(note, fm, note["body"], tool="rename_note", summary=f"renamed to {new_title}", confirm=False, tier="confirmed")
    old_path.rename(new_path)
    search_index.remove_note(note["vault"], note["rel"])
    search_index.refresh_note(note["vault"], new_path)
    links = knowledge.rewrite_links(note["vault"], [old_stem, old_rel_noext], new_title, skip=[new_path])
    rel_new = new_path.relative_to(note["vault"]).as_posix()
    knowledge.log_change(note["vault"], rel_new, "rename_note", f"from {note['rel']}; {links} link(s) rewritten", tier="confirmed")
    return _common.ok(**{"from": note["rel"], "to": rel_new, "links_rewritten": links, "alias_added": alias_added,
                         "link_display": "kept: plain links now read [[new|old]]"})
