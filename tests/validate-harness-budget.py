#!/usr/bin/env python3
"""Validate the skill-writing canon's hard limits (spec 9.13, workstream F).

- Root CLAUDE.md stays under 10 KB (it loads every session).
- Every skill card and every reference or resource file stays under the hard
  limit of about 3,000 tokens (12,000 characters at ~4 characters per token).
- No ``legacy-full-protocol.md`` remains.
- No pinned model names in shipped behaviour files: describe the need instead
  ("a fast model is sufficient").
- Descriptions follow the canon: a five-to-eight word summary, then
  ``Use when the user says`` with quoted trigger phrases.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLAUDE_BUDGET = 10_000
FILE_BUDGET = 12_000  # ~3,000 tokens
MODEL_NAME = re.compile(r"\b(haiku|sonnet|opus)\b", re.I)
MODEL_SCAN = ("skills", "commands", "hooks", "templates")
DESCRIPTION = re.compile(r'^(?P<summary>[^.]+)\.\s+Use when the user says "[^"]+"')
INTERNAL_SKILLS = {"core"}  # loaded by routing, never by a user phrase


def frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    out: dict[str, str] = {}
    if match:
        for line in match.group(1).splitlines():
            if ":" in line and not line.startswith((" ", "\t", "-")):
                key, value = line.split(":", 1)
                out[key.strip()] = value.strip().strip("'\"")
    return out


def main() -> int:
    errors: list[str] = []
    claude = ROOT / "CLAUDE.md"
    if claude.is_file() and claude.stat().st_size > CLAUDE_BUDGET:
        errors.append(f"CLAUDE.md exceeds budget: {claude.stat().st_size} > {CLAUDE_BUDGET}")

    for skill_dir in sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir()):
        card = skill_dir / "SKILL.md"
        if not card.is_file():
            continue
        for path in [card, *sorted(skill_dir.glob("references/*.md")), *sorted(skill_dir.glob("resources/*.md"))]:
            rel = path.relative_to(ROOT).as_posix()
            if path.name == "legacy-full-protocol.md":
                errors.append(f"{rel}: legacy protocol files are retired; move what is correct into a focused reference")
                continue
            size = len(path.read_text(encoding="utf-8"))
            if size > FILE_BUDGET:
                errors.append(f"{rel} exceeds the {FILE_BUDGET}-character hard limit: {size}")
        fm = frontmatter(card.read_text(encoding="utf-8"))
        desc = fm.get("description", "")
        if skill_dir.name not in INTERNAL_SKILLS:
            match = DESCRIPTION.match(desc)
            if not match:
                errors.append(f"skills/{skill_dir.name}/SKILL.md: description must be a short summary, then "
                              'Use when the user says "..." with quoted phrases')
            elif not 5 <= len(match.group("summary").split()) <= 8:
                errors.append(f"skills/{skill_dir.name}/SKILL.md: description summary should be 5-8 words "
                              f"({len(match.group('summary').split())})")

    scan = [ROOT / "CLAUDE.md"] + [p for d in MODEL_SCAN for p in (ROOT / d).rglob("*") if p.is_file()
                                   and p.suffix in (".md", ".py", ".yaml", ".json")]
    for path in scan:
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if MODEL_NAME.search(line):
                errors.append(f"{path.relative_to(ROOT).as_posix()}:{n}: pinned model name; describe the need instead")

    if errors:
        print("Harness budget validation failed:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("Harness budget validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
