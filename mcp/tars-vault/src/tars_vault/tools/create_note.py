"""create_note — Create a new vault note with frontmatter.

Arguments (all via kwargs):
  vault:         required. Absolute vault path.
  path:          required. Vault-relative target path (with or without .md).
  frontmatter:   required. dict of frontmatter keys; tars-managed keys must
                 use the `tars-` prefix. `tags` is recommended.
  body:          optional. Markdown body (default: empty).
  overwrite:     optional bool (default false). If true, allows replacing
                 an existing note (the prior version goes to _system/backups/).
  template:      optional template name (e.g. ``product``); its frontmatter is
                 the base for ``frontmatter`` and its body is used when ``body``
                 is empty. Workspace templates/ wins over the plugin's.

Living notes (memory/**, except decisions) get ``tars-last-confirmed`` and may
not contain dated update blocks; tagged records get ``tars-as-of``. A missing
``_system/schemas.yaml`` is an error unless ``validate=false``.

Auto-alias behavior (v3.3):
  When the path stem matches the pattern YYYY-MM-DD-<slug>, the server
  automatically adds a space-form alias ("YYYY-MM-DD Slug Title") to the
  `aliases` list if one is not already present.  This ensures that wikilinks
  of the form [[YYYY-MM-DD Meeting Title]] resolve correctly in Obsidian
  regardless of whether the underlying file uses a hyphen-slug name.

  The auto-alias fires for notes under journal/ and archive/transcripts/ only.
  It can be suppressed by passing `auto_alias=false`.

Writes `_system/telemetry/<date>.jsonl` vault_write event on success.

Returns:
  {status: ok, path: "...", bytes: N, aliases_added: [...]}
  {status: error, reason: "..."}
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .. import _common, knowledge
from ..telemetry import append_event
from ..validators import (
    load_schemas,
    normalize_keys,
    schema_for_frontmatter,
    unknown_keys_error,
    unknown_schema_keys,
    validate_against_schema,
    validate_no_bad_wikilinks,
)
from . import extension_common as ext


# Paths under these vault-relative prefixes receive auto-alias treatment.
_JOURNAL_PREFIXES = ("journal/", "archive/transcripts/")

# YYYY-MM-DD-<slug> filename pattern (with optional extension).
_DATE_SLUG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+?)(?:\.md)?$")


def _derive_space_title(stem: str) -> str | None:
    """Return the space-form title from a YYYY-MM-DD-slug stem, or None.

    Example: "2026-04-06-acme-ai-panel-prep" → "2026-04-06 Acme Ai Panel Prep"

    Title-casing is intentionally simple — Obsidian's alias matching is
    case-insensitive, so "Acme Ai Panel Prep" resolves [[ACME AI Panel Prep]].
    """
    m = _DATE_SLUG_RE.match(stem)
    if not m:
        return None
    date_str = m.group(1)
    slug = m.group(2)
    words = [w.capitalize() for w in slug.split("-") if w]
    return f"{date_str} {' '.join(words)}"


def _is_journal_path(vault_relative: str) -> bool:
    norm = vault_relative.replace("\\", "/")
    return any(norm.startswith(p) for p in _JOURNAL_PREFIXES)


def _ensure_alias(frontmatter: dict[str, Any], alias: str) -> tuple[dict[str, Any], bool]:
    """Return (updated_frontmatter, was_added).

    Adds ``alias`` to the ``aliases`` list if not already present
    (case-insensitive comparison).  Mutates a copy, never the original.
    """
    fm = dict(frontmatter)
    existing = fm.get("aliases") or []
    if not isinstance(existing, list):
        existing = [str(existing)] if existing else []
    lower_existing = {str(a).lower() for a in existing}
    if alias.lower() in lower_existing:
        return fm, False
    fm["aliases"] = existing + [alias]
    return fm, True


def _load_template(vault: Path, name: str) -> tuple[dict[str, Any], str] | None:
    """Template by name: workspace ``templates/<name>.md`` first, then the plugin's."""
    name = name.removesuffix(".md")
    if "/" in name or ".." in name:
        return None
    plugin_root = Path(__file__).resolve().parents[5]
    for folder in (vault / "templates", plugin_root / "templates"):
        path = folder / f"{name}.md"
        if path.is_file():
            text = path.read_text(encoding="utf-8").replace("{{date}}", knowledge.today())
            fm, body = _common.split_frontmatter(text)
            return dict(fm or {}), body
    return None


def create_note(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    path = kwargs.get("path")
    frontmatter = kwargs.get("frontmatter")
    body = kwargs.get("body", "")
    overwrite = bool(kwargs.get("overwrite", False))
    auto_alias = kwargs.get("auto_alias", True)  # default on
    validate_schema = kwargs.get("validate", True)
    allow_protected = bool(kwargs.get("allow_protected_paths", False))

    if not vault:
        return _common.error("missing 'vault' path")
    if not path:
        return _common.error("missing 'path' argument")
    if frontmatter is None:
        frontmatter = {}
    if not isinstance(frontmatter, dict):
        return _common.error("'frontmatter' must be a mapping")
    if not isinstance(body, str):
        return _common.error("'body' must be a string")

    link_errors = validate_no_bad_wikilinks(body)
    if link_errors:
        return _common.error(
            "wikilink validation failed: " + "; ".join(link_errors)
        )

    try:
        vault_p = _common.resolve_vault_path(vault)
        note_p = _common.resolve_note_path(vault_p, path)
    except ValueError as exc:
        return _common.error(str(exc))

    tags = frontmatter.get("tags") or []
    if isinstance(tags, str):
        tags = [tags]
    if not isinstance(tags, list):
        tags = []
    owner = ext.blocking_workspace_owner(
        vault_p,
        path=str(note_p.relative_to(vault_p)),
        tags=[str(tag) for tag in tags],
        operation="create_note",
    )
    if owner:
        return ext.owned_write_error(owner)

    renamed_before_template: list[str] = []
    template_name = kwargs.get("template")
    if template_name:
        loaded = _load_template(vault_p, str(template_name))
        if loaded is None:
            return _common.error(f"template not found: {template_name}")
        tpl_fm, tpl_body = loaded
        if validate_schema:
            probe_schemas = load_schemas(vault_p)
            if probe_schemas:
                # Rename the caller's synonyms first so they beat template defaults.
                caller = {"tags": frontmatter.get("tags") or tpl_fm.get("tags"), **frontmatter}
                frontmatter, template_renamed = normalize_keys(caller, probe_schemas)
                renamed_before_template.extend(template_renamed)
        frontmatter = {**tpl_fm, **frontmatter}
        if not body.strip():
            body = tpl_body

    rel_target = str(note_p.relative_to(vault_p)).replace("\\", "/")
    nature = knowledge.nature(rel_target, frontmatter)
    if nature == knowledge.LIVING:
        frontmatter.setdefault("tars-last-confirmed", knowledge.today())
    elif frontmatter.get("tags"):
        frontmatter.setdefault("tars-as-of", str(frontmatter.get("tars-date") or knowledge.today())[:10])
    if nature == knowledge.LIVING:
        dated = knowledge.dated_headings(body)
        if dated:
            return _common.error(
                "living notes hold no dated update blocks (found: " + "; ".join(dated[:3]) + "); "
                "write current-state sections and keep turning points in Milestones"
            )

    renamed: list[str] = []
    if validate_schema:
        schemas = load_schemas(vault_p)
        if not schemas:
            return _common.error(
                "_system/schemas.yaml is missing, so this note cannot be validated. "
                "Run /doctor to restore it (or pass validate=false for a freeform note)."
            )
        frontmatter, renamed = normalize_keys(frontmatter, schemas)
        renamed = renamed_before_template + renamed
        schema_errors = validate_against_schema(frontmatter, schemas)
        if schema_errors:
            return _common.error("schema validation failed: " + "; ".join(schema_errors))
        unknown = unknown_schema_keys(frontmatter, schemas)
        if unknown:
            return _common.error(unknown_keys_error(schema_for_frontmatter(frontmatter, schemas)[0], unknown))

    if note_p.exists() and not overwrite:
        return _common.error(
            f"note already exists: {note_p.relative_to(vault_p)} "
            "(pass overwrite=true to replace)"
        )
    if _common.is_protected_path(vault_p, note_p) and not allow_protected:
        return _common.error(_common.protected_path_reason(vault_p, note_p))

    # Validate: any managed key (prefix tars-) is OK; permit common Obsidian
    # keys (`tags`, `aliases`) without prefix; reject any other non-prefix key
    # unless the caller explicitly opts in via allow_user_properties=True.
    allow_user = bool(kwargs.get("allow_user_properties", False))
    # `title` is reserved for TaskNotes-plugin compatibility on tars/task notes
    # — TaskNotes' title field name is configurable but defaults to `title`,
    # and it's a native Obsidian property either way.
    reserved_non_prefix = {"tags", "aliases", "title"}
    if not allow_user:
        for key in frontmatter.keys():
            if key in reserved_non_prefix:
                continue
            if key.startswith(_common.__dict__.get("TARS_PREFIX", "tars-")) or key.startswith("tars-"):
                continue
            return _common.error(
                f"frontmatter key {key!r} is not tars-prefixed and not a reserved "
                "Obsidian key; pass allow_user_properties=true to permit"
            )

    # Auto-alias: derive the space-form title and add it to aliases when the
    # note lives under journal/ or archive/transcripts/ and has a slug stem.
    aliases_added: list[str] = []
    if auto_alias:
        rel_str = str(note_p.relative_to(vault_p)).replace("\\", "/")
        if _is_journal_path(rel_str):
            space_title = _derive_space_title(note_p.stem)
            if space_title:
                frontmatter, was_added = _ensure_alias(frontmatter, space_title)
                if was_added:
                    aliases_added.append(space_title)

    text = _common.build_note_text(frontmatter, body)
    try:
        _common.write_note_text(note_p, text, backup=bool(note_p.exists()))
    except OSError as exc:
        return _common.error(f"write failed: {exc}")

    rel = str(note_p.relative_to(vault_p))
    size = len(text.encode("utf-8"))
    append_event(
        Path(vault_p),
        {
            "event": "vault_write",
            "tool": "create_note",
            "file": rel,
            "bytes": size,
            "aliases_added": aliases_added,
        },
    )
    extra = {"keys_renamed": renamed} if renamed else {}
    return _common.ok(path=rel, bytes=size, aliases_added=aliases_added, **extra)
