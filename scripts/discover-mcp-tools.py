#!/usr/bin/env python3
"""discover-mcp-tools — rebuild _system/tools-registry.yaml from the command line.

Thin wrapper over ``tars_vault.integrations`` (the same code the
``refresh_integrations`` helper tool runs).

  --vault <path>          required
  --session-tools <file>  optional JSON list of visible tool names
  --dry-run               print the registry, do not write
  --apply                 write the registry (default when --dry-run absent)
  --json                  print a single-line JSON summary
Exit codes: 0 OK, 2 error, 3 invalid state.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp" / "tars-vault" / "src"))

from tars_vault import integrations  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="discover-mcp-tools")
    parser.add_argument("--vault", required=True)
    parser.add_argument("--session-tools")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    vault = Path(args.vault).expanduser().resolve()
    if not vault.is_dir():
        print(f"error: vault path not a directory: {vault}", file=sys.stderr)
        return 3
    tools: list[str] = []
    if args.session_tools:
        try:
            tools = [str(t) for t in json.loads(Path(args.session_tools).read_text(encoding="utf-8"))]
        except (OSError, ValueError) as exc:
            print(f"error: could not read session tools: {exc}", file=sys.stderr)
            return 2
    registry = integrations.build_registry(vault, tools)
    if not args.dry_run:
        integrations.write_registry(vault, registry)
    if args.json:
        print(json.dumps({
            "status": "dry-run" if args.dry_run else "applied",
            "registry_path": str(vault / integrations.REGISTRY_REL),
            "server_count": len(registry["mcp_servers"]),
        }))
    else:
        print(integrations.render_registry(registry), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
