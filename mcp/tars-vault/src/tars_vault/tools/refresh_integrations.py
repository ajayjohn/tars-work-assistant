"""refresh_integrations — Rebuild _system/tools-registry.yaml.

The agent passes the tool names it can see (``session_tools``); hosts do not
always declare connectors in a workspace ``.mcp.json``, so this is the primary
source. Servers declared in ``.mcp.json`` are merged in with status
``declared``. Runs in-process (no subprocess, no output parsing).

Arguments:
  vault:         required.
  session_tools: optional list of full tool names (``mcp__<server>__<tool>``).
  dry_run:       optional bool — return the registry without writing it.

Returns:
  {status: ok, registry_path, server_count, capability_coverage, dry_run}
"""
from __future__ import annotations

from typing import Any

from .. import _common
from .. import integrations


def refresh_integrations(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    dry_run = bool(kwargs.get("dry_run", False))
    session_tools = kwargs.get("session_tools") or []
    if isinstance(session_tools, str):
        session_tools = [session_tools]
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))

    registry = integrations.build_registry(vault_p, [str(t) for t in session_tools])
    coverage = sorted({c for s in registry["mcp_servers"].values() for c in s.get("capabilities_provided", [])})
    path = vault_p / integrations.REGISTRY_REL
    if not dry_run:
        integrations.write_registry(vault_p, registry)
    return _common.ok(
        registry_path=str(path),
        server_count=len(registry["mcp_servers"]),
        tool_count=sum(len(s.get("tools", [])) for s in registry["mcp_servers"].values()),
        capability_coverage=coverage,
        uncovered_core=[c for c in integrations.CORE_CAPABILITIES if c not in coverage],
        dry_run=dry_run,
        registry=integrations.render_registry(registry) if dry_run else None,
    )
