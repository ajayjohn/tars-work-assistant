"""refresh_hub — Rebuild the generated "what links here" block of a hub note.

Groups: decisions in force, people, focus areas, related subjects, recent
records (newest 10, superseded and archived excluded) and artifacts. The block
sits between ``<!-- tars:hub -->`` markers inside ``## Related``.

Arguments: vault, file (required).
Returns {status: ok, path, counts: {group: n}}.
"""
from __future__ import annotations

from typing import Any

from .. import _common, knowledge
from . import _living


def refresh_hub(**kwargs: Any) -> dict:
    try:
        note = _living.load(kwargs.get("vault"), kwargs.get("file"), "refresh_hub")
    except _living.NoteError as exc:
        return _common.error(str(exc))
    groups = knowledge.hub_groups(note["vault"], note["rel"], note["fm"])
    body = knowledge.put_hub(note["body"], knowledge.render_hub(groups))
    if body != note["body"]:
        _living.save(note, note["fm"], body, tool="refresh_hub", summary="hub block", confirm=False)
    return _common.ok(path=note["rel"], counts={k: len(v) for k, v in groups.items()}, changed=body != note["body"])
