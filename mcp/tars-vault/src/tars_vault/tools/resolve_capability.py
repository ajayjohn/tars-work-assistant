"""resolve_capability — Resolve a capability to the tools that provide it.

Order: enabled extensions that declare ``provides`` (or list the capability),
then ``_system/integrations.md`` preferences, then the tools registry written by
``refresh_integrations``. Tool names with opaque server prefixes are matched on
the tool suffix.

Every result has ``status: ok`` (the helper envelope) and ``resolution``:
``resolved`` | ``unresolved`` | ``ambiguous``. Skills branch on ``resolution``.

Arguments:
  vault:         required.
  capability:    required. Core vocabulary: calendar, tasks, focus-areas, email,
                 messages, meeting-recording, sessions, documents,
                 project-tracker, wiki, people-directory, scheduler. Legacy names
                 (documentation, communication, office-docs, file-storage) are
                 accepted as aliases.
  session_tools: optional list of tool names visible in this session.

For ``messages`` the result carries ``scope``: the chats TARS may read, from the
extension and the ``messages.scope`` setting together. Empty means read none.

``sessions`` resolves to the helper's built-in ``session_digest`` when no
extension provides it. ``scheduler`` follows the same order as every other
capability; scheduled jobs come from the ``schedule`` setting
(``scheduled_jobs``) and never expire.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import _common
from .. import integrations
from . import extension_common as ext


def resolve_capability(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    capability = kwargs.get("capability")
    session_tools = kwargs.get("session_tools") or []
    if isinstance(session_tools, str):
        session_tools = [session_tools]
    if not vault:
        return _common.error("missing 'vault'")
    if not capability:
        return _common.error("missing 'capability'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))

    cap = integrations.canonical_capability(str(capability))
    result = integrations.resolve(vault_p, cap, [str(t) for t in session_tools])
    if cap == "messages" and result.get("resolution") == integrations.RESOLVED:
        result["scope"] = ext.message_scope(vault_p)
    return _common.ok(**result)
