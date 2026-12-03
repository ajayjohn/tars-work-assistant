"""write_profile — Save the calibrated user model or working agreement.

``learn calibrate`` produces two owner-reviewed files that every unattended run
reads: ``_system/user-model.md`` (who the owner is, what they care about, how
they work) and ``_system/working-agreement.md`` (what TARS may do silently,
what it must confirm, what it must never do, and any class of change moved
between silent and confirm). The user reviews the text first, so writing needs
``approved=true``. The body is replaced; existing frontmatter (fields observed
by the pattern scan) is kept. The previous version is backed up.

Arguments: kind (user-model | working-agreement), content (Markdown body),
approved (true).
"""
from __future__ import annotations

from typing import Any

from .. import _common, knowledge

KINDS = {"user-model": "User model", "working-agreement": "Working agreement"}


def write_profile(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    kind = str(kwargs.get("kind") or "")
    if kind not in KINDS:
        return _common.error("kind must be user-model or working-agreement")
    content = str(kwargs.get("content") or "").strip()
    if not content:
        return _common.error("missing 'content'")
    if kwargs.get("approved") is not True:
        return _common.error("show the user the text first; pass approved=true after they agree")
    rel = f"_system/{kind}.md"
    path = vault_p / rel
    fm: dict[str, Any] = {}
    if path.is_file():
        knowledge.backup_note(path, vault_p)
        fm, _old_body = knowledge.read_fm(path)  # keep observed fields (pattern scans)
    day = knowledge.today()
    body = content if content.startswith("# ") else f"# {KINDS[kind]}\n\n{content}"
    fm = {**fm, "tars-modified": day, "tars-last-confirmed": day}
    path.parent.mkdir(parents=True, exist_ok=True)
    _common.write_note_text(path, _common.build_note_text(fm, body.rstrip() + "\n"), backup=False)
    knowledge.log_change(vault_p, rel, "write_profile", f"{kind} saved after review", tier="confirmed")
    return _common.ok(path=rel)
