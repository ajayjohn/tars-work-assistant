"""Tool namespace for tars-vault MCP server.

Each tool module exposes a single callable named identically to the module.
"""
import importlib
from typing import Any

# Tool modules load on first use, so hooks that need one helper module do not
# pay for importing every tool (SessionStart has a 300 ms budget).


def __getattr__(name: str) -> Any:
    if name in __all__:
        module = importlib.import_module(f".{name}", __name__)
        globals()[name] = module
        return module
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "lint_scan",
    "housekeeping_state",
    "uninstall_extension",
    "write_setting",
    "away_plan",
    "telemetry_rollup",
    "extract_text",
    "methods",
    "session_log",
    "session_digest",
    "sweep_state",
    "proposals",
    "board",
    "freshness",
    "understanding_check",
    "write_profile",
    "scheduled_jobs",
    "setup_status",
    "append_note",
    "archive_candidates",
    "archive_note",
    "classify_file",
    "context_bundle",
    "context_gaps",
    "create_note",
    "detect_near_duplicates",
    "detect_overlap",
    "entity_timeline",
    "format_wikilink",
    "fts_search",
    "install_extension",
    "list_extensions",
    "merge_notes",
    "move_note",
    "plan_note_migration",
    "read_extension",
    "read_note",
    "read_setting",
    "read_system_file",
    "refresh_hub",
    "refresh_integrations",
    "rename_note",
    "replace_text",
    "rerank",
    "resolve_alias",
    "resolve_capability",
    "resolve_extension",
    "runtime_info",
    "scaffold_extension",
    "scaffold_workspace",
    "scan_secrets",
    "search_by_tag",
    "semantic_search",
    "snapshot_notes",
    "migrate_keys",
    "supersede_note",
    "update_frontmatter",
    "update_section",
    "validate_extension",
    "workspace_map",
    "write_note_from_content",
]
