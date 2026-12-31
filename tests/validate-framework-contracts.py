#!/usr/bin/env python3
"""Fast framework-wide contract checks for skills, commands, docs, and tools."""
from __future__ import annotations

import os
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp" / "tars-vault" / "src"))

from tars_vault.server import TOOL_SCHEMAS


FAIL = 0


def pass_(message: str) -> None:
    print(f"PASS  {message}")


def fail(message: str) -> None:
    global FAIL
    FAIL = 1
    print(f"FAIL  {message}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def files_under(*roots: str) -> list[Path]:
    out: list[Path] = []
    for root in roots:
        base = ROOT / root
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if path.is_file() and path.suffix in {".md", ".py", ".json", ".yaml", ".yml"}:
                out.append(path)
    return out


def validate_tool_references() -> None:
    tools = set(TOOL_SCHEMAS)
    missing: list[str] = []
    bad_args: list[str] = []
    for path in files_under("skills", "commands", "docs"):
        text = read(path)
        for tool in sorted(set(re.findall(r"mcp__tars_vault__([A-Za-z_][A-Za-z0-9_]*)", text))):
            if tool not in tools:
                missing.append(f"{path.relative_to(ROOT)}: {tool}")
        for m in re.finditer(r"mcp__tars_vault__([A-Za-z_][A-Za-z0-9_]*)\((.*?)\)", text, re.DOTALL):
            tool = m.group(1)
            if tool not in tools:
                continue
            props = set(TOOL_SCHEMAS[tool]["inputSchema"].get("properties", {}))
            args = set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=", m.group(2)))
            unknown = sorted(arg for arg in args if arg not in props)
            if unknown:
                bad_args.append(f"{path.relative_to(ROOT)}: {tool} unknown args {unknown}")
    if missing:
        fail("missing tars-vault tools referenced:\n  " + "\n  ".join(missing))
    else:
        pass_("all referenced tars-vault tools exist")
    if bad_args:
        fail("skill examples use unsupported tars-vault args:\n  " + "\n  ".join(bad_args))
    else:
        pass_("tars-vault tool examples match declared argument schemas")


def validate_command_registry() -> None:
    commands = {path.stem for path in (ROOT / "commands").glob("*.md")}
    missing: list[str] = []
    for skill in (ROOT / "skills").iterdir():
        skill_file = skill / "SKILL.md"
        if not skill_file.is_file():
            continue
        text = read(skill_file)
        if "user-invocable: true" in text and skill.name not in commands:
            missing.append(skill.name)
    if missing:
        fail(f"user-invocable skills without command wrappers: {missing}")
    else:
        pass_("every user-invocable skill has a command wrapper")

    table = read(ROOT / "docs" / "COMMANDS.md")
    if "Natural-language example" not in table:
        fail("docs/COMMANDS.md lacks natural-language examples")
    else:
        pass_("command registry includes natural-language examples")

    missing_rows = sorted(cmd for cmd in commands if f"`/{cmd}`" not in table)
    if missing_rows:
        fail(f"commands missing from docs/COMMANDS.md: {missing_rows}")
    else:
        pass_("docs/COMMANDS.md lists every command")


def validate_commands_load_their_skill() -> None:
    """A command that does not read its card runs on whatever the model remembers."""
    bad = [p.name for p in sorted((ROOT / "commands").glob("*.md"))
           if not re.search(r"\$\{CLAUDE_PLUGIN_ROOT\}/skills/[a-z]+/[A-Za-z/.-]+\.md", p.read_text(encoding="utf-8"))]
    if bad:
        fail(f"commands that never read a skill file: {bad}")
    else:
        pass_("every command reads its skill file")


def validate_user_facing_docs() -> None:
    docs = [
        ROOT / "README.md",
        ROOT / "docs" / "GETTING-STARTED.md",
        ROOT / "docs" / "CATALOG.md",
        ROOT / "docs" / "MOBILE-USAGE.md",
        ROOT / ".claude-plugin" / "plugin.json",
        ROOT / ".claude-plugin" / "marketplace.json",
    ]
    forbidden = [
        r"Obsidian-native",
        r"vault required",
        r"Obsidian\s+(is\s+)?required",
        r"requires\s+Obsidian",
        r"obsidian-cli.*required",
        r"install .*tars-vault MCP server",
        r"/tars:",
        r"edit `?INBOX\.md`?",
        r"Add items to `?INBOX\.md`?",
    ]
    hits: list[str] = []
    for path in docs:
        text = read(path)
        for pattern in forbidden:
            if re.search(pattern, text, flags=re.IGNORECASE):
                hits.append(f"{path.relative_to(ROOT)}: {pattern}")
    if hits:
        fail("user-facing docs contain stale setup language:\n  " + "\n  ".join(hits))
    else:
        pass_("user-facing docs avoid Obsidian-required, external-MCP, /tars, and INBOX.md guidance")


def validate_welcome_contract() -> None:
    welcome = read(ROOT / "skills" / "welcome" / "SKILL.md")
    for needle in (
        "Markdown files are\n> plain text files",
        "If you don't know what Obsidian is, leave it disabled",
        "local TARS helper is not connected",
        "not an\nObsidian, calendar, task, email, or chat issue",
        "Paste or upload a meeting transcript, PDF/report excerpt, email thread, or rough notes",
        "memory candidates, journal notes, and\ntasks",
    ):
        if needle not in welcome:
            fail(f"welcome missing required nontechnical setup copy: {needle!r}")
            return
    if "First thing you want TARS to help with" in welcome:
        fail("welcome still asks open-ended first-use-case question")
    else:
        pass_("welcome includes nontechnical helper recovery and prescribed first demo")


def validate_required_tool_surface() -> None:
    required = {
        "scaffold_workspace",
        "read_note",
        "read_system_file",
        "read_setting",
        "write_setting",
        "uninstall_extension",
        "away_plan",
        "telemetry_rollup",
        "extract_text",
        "lint_scan",
        "housekeeping_state",
        "setup_status",
        "methods",
        "session_log",
        "write_note_from_content",
        "create_note",
        "append_note",
        "update_frontmatter",
        "archive_note",
        "workspace_map",
        "context_gaps",
        "entity_timeline",
        "context_bundle",
        "archive_candidates",
        "fts_search",
        "semantic_search",
        "runtime_info",
        "resolve_alias",
        "list_extensions",
        "validate_extension",
        "resolve_extension",
        "read_extension",
        "scaffold_extension",
        "install_extension",
    }
    missing = sorted(required - set(TOOL_SCHEMAS))
    if missing:
        fail(f"required helper tools missing from schema: {missing}")
    else:
        pass_("required helper tools are declared in server schemas")


def validate_extension_preflight_contract() -> None:
    core = read(ROOT / "skills" / "core" / "SKILL.md")
    routing = read(ROOT / "skills" / "core" / "references" / "routing.md")
    inbox = read(ROOT / "skills" / "maintain" / "references" / "inbox.md")
    sync = read(ROOT / "skills" / "maintain" / "references" / "sync.md")
    required_core = [
        "Extension pre-flight",
        "mcp__tars_vault__resolve_extension",
        "mcp__tars_vault__read_extension",
        "mcp__tars_vault__resolve_capability",
        "direct slash commands",
    ]
    missing = [needle for needle in required_core if needle not in core]
    command_missing: list[str] = []
    for path in sorted((ROOT / "commands").glob("*.md")):
        if path.name in {"README.md", "doctor.md", "help.md", "welcome.md"}:
            continue
        text = read(path)
        for needle in ("Extension pre-flight", "resolve_extension", "read_extension", "resolve_capability"):
            if needle not in text:
                command_missing.append(f"{path.relative_to(ROOT)} missing {needle}")
                break
    hooks = read(ROOT / "hooks" / "hooks.json")
    pre_tool = read(ROOT / "hooks" / "pre-tool-use.py")
    ext_docs = read(ROOT / "docs" / "EXTENSIONS.md")
    if command_missing:
        fail("command wrappers missing extension pre-flight:\n  " + "\n  ".join(command_missing))
    elif missing:
        fail(f"core extension pre-flight contract missing markers: {missing}")
    elif "resolve_extension(skill=<target>, mode=<mode>)" not in routing:
        fail("routing reference missing explicit resolve_extension pre-flight step")
    elif "Before scanning `inbox/pending/`" not in inbox:
        fail("maintain inbox reference missing extension pre-flight before scanning")
    elif "Before checking calendar gaps" not in sync:
        fail("maintain sync reference missing extension pre-flight before drift checks")
    elif not any("mcp__.*" in str(entry.get("matcher", "")).split("|")
                 for entry in json.loads(hooks).get("hooks", {}).get("PreToolUse", [])):
        fail("PreToolUse hook must watch provider MCP calls for extension bypass guard")
    elif "enabled_extension_policies" not in pre_tool or "extension_loaded" not in pre_tool:
        fail("PreToolUse hook missing provider bypass guard markers")
    elif "owns:" not in ext_docs or "fail_closed" not in ext_docs:
        fail("extension docs missing ownership enforcement contract")
    else:
        pass_("extension pre-flight and enforcement contracts are mandatory")


def validate_tracking_contract() -> None:
    """4.2.0: clear own tasks are tracked, everything else waits, and closing says why."""
    checks = {
        "skills/core/references/pending.md": ["tasks.tracking", "yours", "involves", 'decision="handled"',
                                              'decision="dismiss"', "Ask before tracking"],
        "skills/tasks/SKILL.md": ["yours", "involves", "tasks.tracking"],
        "skills/maintain/references/sweep.md": ["`yours` and `involves`"],
        "docs/SETTINGS.md": ["tasks.tracking"],
        "docs/CAPTURE.md": ["Picked up without asking", "_system/backups/state/"],
    }
    problems = []
    for rel, needles in checks.items():
        text = " ".join(read(ROOT / rel).split())
        problems += [f"{rel} missing {needle!r}" for needle in needles if needle not in text]
    if problems:
        fail("tracking contract incomplete: " + "; ".join(problems))
    else:
        pass_("clear own tasks are tracked, the rest wait, and closing keeps the reason")


def validate_owner_queue_contract() -> None:
    """4.1.0: unattended runs stage open questions and held items; nothing is left only in prose."""
    def folded(rel: str) -> str:
        return " ".join(read(ROOT / rel).split())

    checks = {
        "skills/core/SKILL.md": ['kind="question"', 'kind="confirm"', "Never leave one only in the reply",
                                 '"N added to your queue"', "references/pending.md"],
        "templates/scheduled-run-prompt.md": ['proposals(action="stage"', '"question" or "confirm"',
                                              "N added to your queue"],
        "skills/core/references/pending.md": ['proposals(action="pending")', 'proposals(action="age")',
                                              'decision="answer"', "numbers", "route", "review gates",
                                              "never stage them in the tasks provider",
                                              'session_digest(action="unstaged")'],
        "skills/maintain/references/sweep.md": ['kind="confirm"', 'kind="question"', 'check: "unstaged"',
                                                "added to your queue", 'proposals(action="pending")'],
        "skills/maintain/SKILL.md": ["owner queue", "added to your queue"],
        "skills/meeting/references/persistence.md": ['kind="confirm"', "added to your queue"],
        "skills/briefing/references/daily.md": ['proposals(action="pending", limit=3)', "Pending on you"],
        "commands/pending.md": ["skills/core/references/pending.md"],
        "skills/answer/SKILL.md": ['proposals(action="list", query=', "Unsettled"],
        "docs/CAPTURE.md": ["seen_count", "queue.stale_days", "Earlier runs too"],
        "docs/SETTINGS.md": ["queue.stale_days", "queue.caps.per_run", "queue.caps.open"],
    }
    problems = [f"{rel} missing {needle!r}" for rel, needles in checks.items()
                for needle in needles if needle not in folded(rel)]
    # No unattended ending may still hand open questions back as prose.
    prose = re.compile(r"\b(?:End|end)\b[^.]{0,80}\b(?:and|,) (?:the |any )?open questions\b")
    for path in sorted((ROOT / "skills").rglob("*.md")) + [ROOT / "templates" / "scheduled-run-prompt.md"]:
        if prose.search(" ".join(read(path).split())):
            problems.append(f"{path.relative_to(ROOT)} still ends a run with prose open questions")
    if problems:
        fail("owner queue contract:\n  " + "\n  ".join(problems))
    else:
        pass_("unattended runs stage open questions and held items in the owner queue")


def validate_board_contract() -> None:
    """4.2.0: the board asks before it exists, never sends, and hands its data through the helper."""
    checks = {
        "skills/board/SKILL.md": ['board(action="status")', "never approves sending a message",
                                  "references/setup.md", "references/refresh.md", "references/content.md",
                                  "references/routes.md", "Closed stays closed"],
        "skills/board/references/routes.md": ['board(action="settle"', "settle(failed=", "only after the provider confirms"],
        "skills/board/references/setup.md": ["Continue only on a yes", '"read": "admin", "write": "admin"', "page_published=true"],
        "skills/board/references/refresh.md": ['board(action="begin"', 'board(action="decide"', 'board(action="apply"', 'board(action="published"', 'state="partial"',
                                               "Deleting them earlier would", 'action="reconcile"'],
        "skills/board/references/content.md": ["asked_again: true", "skipped"],
        "skills/tasks/SKILL.md": ["That tap is their approval for that one task"],
        "commands/board.md": ["skills/board/SKILL.md"], "skills/core/SKILL.md": ["skills/board/"],
        "skills/maintain/references/sweep.md": ["skills/board/references/update.md"],
        "skills/briefing/references/interactive.md": ["skills/board/references/update.md"],
        "README.md": ["set up my board", "docs/BOARD.md"], "docs/GETTING-STARTED.md": ["set up my board"],
        "docs/MOBILE-USAGE.md": ["BOARD.md"], "docs/BOARD.md": ["several minutes", "refresh my board"],
    }
    problems = [f"{rel} missing {needle!r}" for rel, needles in checks.items()
                for needle in needles if needle not in " ".join(read(ROOT / rel).split())]
    if problems:
        fail("board contract:\n  " + "\n  ".join(problems))
    else:
        pass_("the board is set up with consent, refreshed through the helper, and leads the guides")


def main() -> int:
    validate_tool_references()
    validate_command_registry()
    validate_commands_load_their_skill()
    validate_user_facing_docs()
    validate_welcome_contract()
    validate_required_tool_surface()
    validate_extension_preflight_contract()
    validate_owner_queue_contract()
    validate_tracking_contract()
    validate_board_contract()
    if FAIL:
        print("ONE OR MORE CONTRACT CHECKS FAILED")
        return 1
    print("ALL FRAMEWORK CONTRACT CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
