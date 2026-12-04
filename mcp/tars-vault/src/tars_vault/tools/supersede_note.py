"""supersede_note — Mark a record (usually a decision) as replaced by a newer one.

Also retires an initiative into its successor: initiatives carry no status
(spec 5.4), so ``tars-superseded-by`` on the old initiative is how "absorbed
into X" is recorded.

Sets ``tars-superseded-by`` (and status ``superseded`` on decisions) on the old
record, ``tars-supersedes`` on the new one, and repoints links in living notes
from the old record to the new one so living notes cite only decisions in
force. Records keep their links (history). Decisions are confirm-tier: pass
``approved=true`` after the user agreed.

Arguments: vault, old, new (vault-relative paths), approved (true).
Returns {status: ok, old, new, living_links_rewritten}.
"""
from __future__ import annotations

from typing import Any

from .. import _common, knowledge
from . import _living


def supersede_note(**kwargs: Any) -> dict:
    if kwargs.get("approved") is not True:
        return _common.error("superseding a decision is confirm-tier: pass approved=true after the user agreed")
    vault = kwargs.get("vault")
    try:
        old = _living.load(vault, kwargs.get("old"), "supersede_note:old")
        new = _living.load(vault, kwargs.get("new"), "supersede_note:new")
    except _living.NoteError as exc:
        return _common.error(str(exc))
    if old["path"].resolve() == new["path"].resolve():
        return _common.error("old and new must differ")
    old_name, new_name = old["path"].stem, new["path"].stem
    ofm = dict(old["fm"])
    ofm["tars-superseded-by"] = f"[[{new_name}]]"
    if "tars/decision" in old["tags"]:
        ofm["tars-status"] = "superseded"
    _living.save(old, ofm, old["body"], tool="supersede_note", summary=f"superseded by {new['rel']}", confirm=False, tier="confirmed")
    nfm = dict(new["fm"])
    nfm["tars-supersedes"] = f"[[{old_name}]]"
    _living.save(new, nfm, new["body"], tool="supersede_note", summary=f"supersedes {old['rel']}", confirm=False, tier="confirmed")
    names = knowledge.note_names(old["rel"], old["fm"])
    names_l = {n.lower() for n in names}
    rewritten = 0
    for rel, path in knowledge.iter_notes(old["vault"]):
        fm, body = knowledge.read_fm(path)
        if knowledge.nature(rel, fm) != knowledge.LIVING:
            continue
        if not any(link.lower() in names_l for link in knowledge.links_in(body)):
            continue
        new_body = knowledge.WIKILINK_RE.sub(
            lambda m: f"[[{new_name}{m.group(2) or ''}{m.group(3) or ''}]]" if m.group(1).strip().lower() in names_l else m.group(0),
            body,
        )
        _common.write_note_text(path, _common.build_note_text(fm, new_body) if fm else new_body, backup=True)
        knowledge.log_change(old["vault"], rel, "supersede_note", f"now cites {new_name} instead of {old_name}", tier="confirmed")
        rewritten += 1
    return _common.ok(old=old["rel"], new=new["rel"], living_links_rewritten=rewritten)
