#!/usr/bin/env python3
"""Every pointer in a skill, command or the root contract resolves (workstream F1).

Checked in skills/**, commands/*.md and CLAUDE.md:
- ``references/<file>.md`` and ``resources/<file>`` resolve inside the same skill
  (or inside the skill named by an explicit ``skills/<name>/...`` path).
- Explicit repository paths in backticks (``skills/...``, ``templates/...``,
  ``scripts/...``, ``docs/...``) exist.
- ``core → "Section"`` names a heading in the core card or a core reference.
- Relative Markdown links ``[text](path)`` resolve.

Everything shipped (skills, commands, hooks, scripts, templates, helper source,
views, docs, CLAUDE.md) cites no document outside the repository: no ``PRD``
or ``§`` section references (workstream F6).
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_REF = re.compile(r"(?<![\w/])(references|resources)/([A-Za-z0-9_.-]+\.[a-z]+)")
REPO_PATH = re.compile(r"`((?:skills|templates|scripts|docs|hooks|commands)/[A-Za-z0-9_./{}<>*-]+)`")
CORE_SECTION = re.compile(r'core (?:→|->) "([^"]+)"')
MD_LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
PLACEHOLDER = re.compile(r"[{}<>*]")
EXTERNAL_CITATION = re.compile(r"\bPRD\b|§")
SHIPPED = ("skills", "commands", "hooks", "scripts", "templates", "mcp/tars-vault/src", "_views", "docs")


def headings(paths: list[Path]) -> set[str]:
    out: set[str] = set()
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#"):
                out.add(line.lstrip("#").strip().lower())
    return out


def main() -> int:
    errors: list[str] = []
    core_dir = ROOT / "skills" / "core"
    core_heads = headings([core_dir / "SKILL.md", *core_dir.glob("references/*.md")])
    files = [p for p in (ROOT / "skills").rglob("*.md")] + list((ROOT / "commands").glob("*.md")) + [ROOT / "CLAUDE.md"]
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        skill_dir = ROOT / "skills" / rel.split("/")[1] if rel.startswith("skills/") else None
        for n, line in enumerate(text.splitlines(), 1):
            for match in LOCAL_REF.finditer(line):
                prefix = line[: match.start()]
                explicit = re.search(r"skills/([a-z-]+)/$", prefix)
                base = ROOT / "skills" / explicit.group(1) if explicit else skill_dir
                if base is None:
                    continue  # commands and CLAUDE.md name references only through explicit paths
                target = base / match.group(1) / match.group(2)
                if not target.is_file():
                    errors.append(f"{rel}:{n}: {match.group(0)} does not exist in {base.relative_to(ROOT)}")
            for match in REPO_PATH.finditer(line):
                value = match.group(1)
                if PLACEHOLDER.search(value):
                    continue
                if not (ROOT / value.rstrip("/")).exists():
                    errors.append(f"{rel}:{n}: `{value}` does not exist")
            for match in CORE_SECTION.finditer(line):
                if match.group(1).lower() not in core_heads:
                    errors.append(f'{rel}:{n}: core → "{match.group(1)}" is not a heading in the core skill')
            for match in MD_LINK.finditer(line):
                target = match.group(1)
                if "://" in target or target.startswith(("mailto:", "#")):
                    continue
                if not (path.parent / target).exists():
                    errors.append(f"{rel}:{n}: link target {target} does not exist")
    shipped = [ROOT / "CLAUDE.md", ROOT / "README.md"] + [p for d in SHIPPED for p in (ROOT / d).rglob("*")
                                         if p.is_file() and p.suffix in (".md", ".py", ".sh", ".yaml", ".base", ".json")]
    for path in shipped:
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if EXTERNAL_CITATION.search(line):
                errors.append(f"{path.relative_to(ROOT).as_posix()}:{n}: cites a document outside the repository")
    if errors:
        print("Skill link validation failed:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("Skill link validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
