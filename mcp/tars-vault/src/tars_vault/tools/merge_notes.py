"""merge_notes — Merge duplicate living notes into one hub note.

Reconcile content first (rewrite the target's sections with update_section);
this tool then does the mechanical part: copies sections the target lacks,
adds every source name as an alias of the target, rewrites links to the
target, archives each source with ``tars-superseded-by``, and refreshes the
target's hub block. Merges are confirm-tier: pass ``approved=true`` only after
the user approved this merge.

Arguments:
  vault:   required.
  sources: required list of vault-relative paths to merge away.
  target:  required. Vault-relative path of the note that survives.
  approved: required true.
  copy_missing_sections: optional bool (default true).
Returns {status: ok, target, archived: [...], links_rewritten, sections_copied}.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from .. import _common, knowledge, search_index
from . import _living


def merge_notes(**kwargs: Any) -> dict:
    if kwargs.get("approved") is not True:
        return _common.error("merges are confirm-tier: show the user the merge plan and pass approved=true after they agree")
    sources = kwargs.get("sources")
    if not isinstance(sources, list) or not sources:
        return _common.error("'sources' must be a non-empty list of paths")
    vault = kwargs.get("vault")
    try:
        target = _living.load(vault, kwargs.get("target"), "merge_notes:target")
        loaded = [_living.load(vault, s, "merge_notes:source") for s in sources]
    except _living.NoteError as exc:
        return _common.error(str(exc))
    if any(s["path"].resolve() == target["path"].resolve() for s in loaded):
        return _common.error("target cannot also be a source")
    copy_missing = kwargs.get("copy_missing_sections", True) is not False
    vault_p = target["vault"]
    fm = dict(target["fm"])
    body = target["body"]
    aliases = fm.get("aliases") or []
    aliases = [aliases] if isinstance(aliases, str) else list(aliases)
    known = {str(a).lower() for a in aliases} | {target["path"].stem.lower()}
    copied = 0
    order = _living.section_order(vault_p, target["tags"])
    for src in loaded:
        for name in knowledge.note_names(src["rel"], src["fm"]):
            if "/" not in name and name.lower() not in known:
                aliases.append(name)
                known.add(name.lower())
        if copy_missing:
            src_lines = src["body"].split("\n")
            for sec in knowledge.sections(src["body"]):
                if knowledge.get_section(body, sec["heading"]) is None:
                    text = "\n".join(src_lines[sec["start"] + 1:sec["end"]]).strip("\n")
                    if knowledge.HUB_START in text:
                        continue
                    body, _ = knowledge.set_section(body, sec["heading"], text, order=order)
                    copied += 1
        body = knowledge.add_source(body, f"[[{src['path'].stem}]] (merged {knowledge.today()})")
    fm["aliases"] = aliases
    _living.save(target, fm, body, tool="merge_notes", summary=f"merged {len(loaded)} note(s)", tier="confirmed")

    target_name = target["path"].stem
    links = 0
    archived = []
    month = date.today().strftime("%Y-%m")
    for src in loaded:
        names = [n for n in knowledge.note_names(src["rel"], src["fm"])]
        links += knowledge.rewrite_links(vault_p, names, target_name, skip=[src["path"]])
        sfm = dict(src["fm"])
        sfm["tars-superseded-by"] = f"[[{target_name}]]"
        sfm["tars-nature"] = knowledge.RECORD
        sfm.pop("aliases", None)  # the target now answers to these names
        dest = vault_p / "archive" / "merged" / month / src["path"].name
        n = 2
        while dest.exists():
            dest = dest.with_name(f"{src['path'].stem}-{n}.md")
            n += 1
        _common.write_note_text(src["path"], _common.build_note_text(sfm, src["body"]), backup=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        src["path"].rename(dest)
        search_index.remove_note(vault_p, src["rel"])
        rel_dest = dest.relative_to(vault_p).as_posix()
        archived.append(rel_dest)
        knowledge.log_change(vault_p, src["rel"], "merge_notes", f"merged into {target['rel']}; archived at {rel_dest}", tier="confirmed")

    groups = knowledge.hub_groups(vault_p, target["rel"], fm)
    final_fm, final_body = knowledge.read_fm(target["path"])
    hub_body = knowledge.put_hub(final_body, knowledge.render_hub(groups))
    if hub_body != final_body:
        _common.write_note_text(target["path"], _common.build_note_text(final_fm, hub_body), backup=False)
    return _common.ok(target=target["rel"], archived=archived, links_rewritten=links, sections_copied=copied)
