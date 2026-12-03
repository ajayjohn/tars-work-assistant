"""Integration discovery and the tools registry.

The agent tells the helper which tools it can see (``session_tools``); the helper
groups them by server, classifies them by capability using the provider catalog
(``data/provider-catalog.yaml``), merges any servers declared in the workspace
``.mcp.json``, and writes ``_system/tools-registry.yaml``.

Hosts may expose connectors under opaque server prefixes (for example a UUID).
Matching therefore always works on the tool suffix as well as the full name.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from . import _common
from .tools import extension_common as ext

CATALOG_PATH = Path(__file__).resolve().parent / "data" / "provider-catalog.yaml"
REGISTRY_REL = "_system/tools-registry.yaml"
REGISTRY_TTL_HOURS = 24

CORE_CAPABILITIES = [
    "calendar",
    "tasks",
    "focus-areas",
    "email",
    "messages",
    "meeting-recording",
    "sessions",
    "documents",
    "project-tracker",
    "wiki",
    "people-directory",
    "scheduler",
]

RESOLVED = "resolved"
UNRESOLVED = "unresolved"
AMBIGUOUS = "ambiguous"


def _unescape(value: Any) -> str:
    return str(value).replace("\\\\", "\\")


def load_catalog() -> dict[str, Any]:
    data = ext.load_yaml_file(CATALOG_PATH)
    servers = data.get("servers") if isinstance(data.get("servers"), dict) else {}
    patterns: dict[str, list[re.Pattern[str]]] = {}
    raw_patterns = data.get("patterns") if isinstance(data.get("patterns"), dict) else {}
    for cap, items in raw_patterns.items():
        compiled = []
        for item in items if isinstance(items, list) else []:
            try:
                compiled.append(re.compile(_unescape(item), re.IGNORECASE))
            except re.error:
                continue
        patterns[str(cap)] = compiled
    aliases = data.get("aliases") if isinstance(data.get("aliases"), dict) else {}
    return {
        "servers": {str(k).lower(): [str(c) for c in (v if isinstance(v, list) else [v])] for k, v in servers.items()},
        "patterns": patterns,
        "aliases": {str(k).lower(): str(v).lower() for k, v in aliases.items()},
    }


def canonical_capability(capability: str, catalog: dict[str, Any] | None = None) -> str:
    cap = str(capability or "").strip().lower()
    aliases = (catalog or load_catalog()).get("aliases", {})
    return aliases.get(cap, cap)


def split_tool_name(tool_name: str) -> tuple[str, str]:
    """Return (server, tool). Non-MCP tools belong to the pseudo server ``host``."""
    text = str(tool_name or "").strip()
    if text.startswith("mcp__") and text.count("__") >= 2:
        _, server, tool = text.split("__", 2)
        return server, tool
    return "host", text


def _words(tool: str) -> str:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", tool)
    return re.sub(r"[_\-.]+", " ", spaced).lower()


def classify_tool(tool: str, catalog: dict[str, Any]) -> list[str]:
    words = _words(tool)
    caps = [cap for cap, pats in catalog["patterns"].items() if any(p.search(words) for p in pats)]
    if "scheduler" in caps and "tasks" in caps:
        caps.remove("tasks")
    return caps


def _server_hint(server: str, catalog: dict[str, Any]) -> list[str]:
    name = server.lower()
    for key in (name, name.replace("_", "-"), name.removeprefix("claude-")):
        if key in catalog["servers"]:
            return list(catalog["servers"][key])
    return []


def build_registry(vault: Path, session_tools: list[str] | None = None) -> dict[str, Any]:
    catalog = load_catalog()
    servers: dict[str, dict[str, Any]] = {}
    for full in session_tools or []:
        server, tool = split_tool_name(full)
        if not tool:
            continue
        entry = servers.setdefault(
            server,
            {"status": "connected", "source": "session", "tools": [], "capabilities_provided": set()},
        )
        if full not in entry["tools"]:
            entry["tools"].append(full)
        entry["capabilities_provided"].update(classify_tool(tool, catalog))
    declared = _read_mcp_json(vault).get("mcpServers", {}) or {}
    for name in declared:
        entry = servers.setdefault(
            str(name),
            {"status": "declared", "source": "mcp.json", "tools": [], "capabilities_provided": set()},
        )
    for name, entry in servers.items():
        entry["capabilities_provided"].update(_server_hint(name, catalog))
        entry["capabilities_provided"] = sorted(entry["capabilities_provided"])
        entry["tool_count"] = len(entry["tools"])
    return {
        "discovered_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "ttl_hours": REGISTRY_TTL_HOURS,
        "generator": "tars_vault.integrations",
        "mcp_servers": dict(sorted(servers.items())),
    }


def _read_mcp_json(vault: Path) -> dict[str, Any]:
    path = vault / ".mcp.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _q(value: str) -> str:
    return '"' + str(value).replace('"', '\\"') + '"'


def render_registry(registry: dict[str, Any]) -> str:
    lines = [
        "# Auto-generated by the local TARS helper (refresh_integrations). Do not hand-edit.",
        f"discovered_at: {_q(registry['discovered_at'])}",
        f"ttl_hours: {registry['ttl_hours']}",
        f"generator: {_q(registry['generator'])}",
        "mcp_servers:",
    ]
    for name, meta in registry["mcp_servers"].items():
        lines.append(f"  {name}:")
        lines.append(f"    status: {meta.get('status', 'declared')}")
        lines.append(f"    source: {meta.get('source', 'unknown')}")
        lines.append(f"    tool_count: {meta.get('tool_count', 0)}")
        caps = meta.get("capabilities_provided") or []
        lines.append(f"    capabilities_provided: [{', '.join(caps)}]")
        tools = meta.get("tools") or []
        if tools:
            lines.append("    tools:")
            lines.extend(f"      - {_q(t)}" for t in tools)
        else:
            lines.append("    tools: []")
    return "\n".join(lines) + "\n"


def write_registry(vault: Path, registry: dict[str, Any]) -> Path:
    target = vault / REGISTRY_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    _common.write_note_text(target, render_registry(registry), backup=False)
    return target


def read_registry(vault: Path) -> dict[str, dict[str, Any]]:
    path = vault / REGISTRY_REL
    if not path.is_file():
        return {}
    data = ext.load_yaml_file(path)
    servers = data.get("mcp_servers") if isinstance(data.get("mcp_servers"), dict) else {}
    out: dict[str, dict[str, Any]] = {}
    for name, meta in servers.items():
        if not isinstance(meta, dict):
            continue
        meta = dict(meta)
        meta["tools"] = [str(t) for t in meta.get("tools") or []] if isinstance(meta.get("tools"), list) else []
        caps = meta.get("capabilities_provided")
        meta["capabilities_provided"] = [str(c) for c in caps] if isinstance(caps, list) else []
        out[str(name)] = meta
    return out


def registry_age_hours(vault: Path) -> float | None:
    path = vault / REGISTRY_REL
    if not path.is_file():
        return None
    try:
        return (datetime.now().timestamp() - path.stat().st_mtime) / 3600.0
    except OSError:
        return None


def read_preferences(vault: Path) -> dict[str, dict[str, Any]]:
    """Parse the capability preference block in ``_system/integrations.md``.

    Accepts ``cap: { preferred: [a, b], required: true }`` (flow form) and the
    block form with ``preferred:`` / ``required:`` on their own lines.
    """
    path = vault / "_system" / "integrations.md"
    if not path.is_file():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    prefs: dict[str, dict[str, Any]] = {}
    for block in re.findall(r"```ya?ml\s*\n(.*?)\n```", text, re.DOTALL):
        flow = re.compile(r"^\s*([A-Za-z0-9][\w\-]*):\s*\{(.*)\}\s*(?:#.*)?$", re.MULTILINE)
        for match in flow.finditer(block):
            body = match.group(2)
            pref_m = re.search(r"preferred:\s*\[([^\]]*)\]", body)
            req_m = re.search(r"required:\s*(true|false|yes|no)", body, re.IGNORECASE)
            prefs[match.group(1).lower()] = {
                "preferred": [s.strip().strip("'\"") for s in (pref_m.group(1).split(",") if pref_m else []) if s.strip()],
                "required": bool(req_m and req_m.group(1).lower() in {"true", "yes"}),
            }
        parsed = ext.parse_yaml_subset(block)
        caps = parsed.get("capabilities") if isinstance(parsed.get("capabilities"), dict) else {}
        for cap, spec in caps.items():
            if isinstance(spec, dict) and str(cap).lower() not in prefs:
                preferred = spec.get("preferred")
                prefs[str(cap).lower()] = {
                    "preferred": [str(s) for s in preferred] if isinstance(preferred, list) else ([str(preferred)] if preferred else []),
                    "required": spec.get("required") is True,
                }
    return prefs


def _server_matches(preferred: str, server: str) -> bool:
    norm = lambda s: str(s).lower().replace("_", "-")  # noqa: E731
    return norm(preferred) == norm(server) or norm(server).endswith("-" + norm(preferred))


def resolve(vault: Path, capability: str, session_tools: list[str] | None = None) -> dict[str, Any]:
    """Resolve a capability. Returns a dict with ``resolution`` and details."""
    catalog = load_catalog()
    requested = str(capability)
    cap = canonical_capability(capability, catalog)
    registry = read_registry(vault)
    visible: list[str] = list(session_tools or [])
    for meta in registry.values():
        visible.extend(t for t in meta.get("tools", []) if t not in visible)
    prefs = read_preferences(vault)
    pref = prefs.get(cap) or prefs.get(requested.lower()) or {"preferred": [], "required": False}
    base = {
        "capability": cap,
        "requested": requested,
        "required": bool(pref.get("required")),
        "preferred": pref.get("preferred", []),
    }

    # 1. Extensions that provide the capability.
    providers = []
    for manifest in ext.enabled_extension_manifests(vault):
        if cap not in ext.provided_capabilities(manifest):
            continue
        patterns = ext.provided_tool_patterns(manifest, cap)
        owns = manifest.get("owns") if isinstance(manifest.get("owns"), dict) else {}
        patterns = patterns or [str(p) for p in ext._list(owns.get("provider_tools"))]
        tools = sorted({t for t in visible for p in patterns if ext.tool_pattern_matches(p, t)})
        providers.append({"extension_id": manifest.get("_extension_id"), "patterns": patterns, "tools": tools,
                          "flags": ext.provider_flags(manifest, cap)})
    if len(providers) == 1:
        p = providers[0]
        return {
            **base,
            "resolution": RESOLVED,
            "source": f"extension:{p['extension_id']}",
            "extension_id": p["extension_id"],
            "server": _servers_of(p["tools"])[0] if len(_servers_of(p["tools"])) == 1 else None,
            "tools": p["tools"],
            "tool_patterns": p["patterns"],
            **p["flags"],
            "note": "Load the extension instructions with read_extension before calling these tools.",
        }
    if len(providers) > 1:
        return {
            **base,
            "resolution": AMBIGUOUS,
            "source": "extensions",
            "candidates": providers,
            "reason": "more than one enabled extension provides this capability; ask the user which to use",
        }

    # 2. Preferences in integrations.md, matched against the registry.
    for preferred in pref.get("preferred", []):
        for server, meta in registry.items():
            if _server_matches(preferred, server):
                return {
                    **base,
                    "resolution": RESOLVED,
                    "source": f"preference:{meta.get('status', 'declared')}",
                    "server": server,
                    "tools": meta.get("tools", []),
                }

    # 3. Registry classification.
    candidates = [
        {"server": server, "status": meta.get("status"), "tools": meta.get("tools", [])}
        for server, meta in registry.items()
        if cap in meta.get("capabilities_provided", []) and server != "host"
    ]
    connected = [c for c in candidates if c["status"] == "connected"] or candidates
    if len(connected) == 1:
        c = connected[0]
        return {**base, "resolution": RESOLVED, "source": "registry", "server": c["server"], "tools": c["tools"]}
    if len(connected) > 1:
        return {
            **base,
            "resolution": AMBIGUOUS,
            "source": "registry",
            "candidates": connected,
            "reason": "several connectors look like they provide this capability; set a preference in _system/integrations.md or install an extension",
        }
    if cap == "sessions":
        return {**base, "resolution": RESOLVED, "source": "builtin", "tools": ["session_digest"],
                "note": "Built in: hooks mark every session; read them with the TARS helper's session_digest tool."}
    reason = "no extension, preference, or discovered connector provides this capability"
    if not registry:
        reason += "; the tools registry is empty — call refresh_integrations(session_tools=[...]) with the tools you can see"
    return {**base, "resolution": UNRESOLVED, "source": "none", "tools": [], "reason": reason}


def _servers_of(tools: list[str]) -> list[str]:
    return sorted({split_tool_name(t)[0] for t in tools}) or [None]  # type: ignore[list-item]
