#!/usr/bin/env python3
"""Validate that the shared extension pre-flight block appears verbatim in every
skill card, every command wrapper, and the scheduled-run prompt template, and
that every subagent brief (a file with a "Return only" schema) either carries
the loaded extension instructions or says the main agent makes all provider
calls.

  python3 tests/validate-preflight.py          # check (exit 1 on drift)
  python3 tests/validate-preflight.py --sync   # rewrite copies from the canonical text
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "skills" / "core" / "references" / "preflight.md"
BLOCK_RE = re.compile(r"<!-- tars:preflight -->\n.*?<!-- tars:preflight:end -->", re.DOTALL)


def canonical_block() -> str:
    match = BLOCK_RE.search(CANONICAL.read_text(encoding="utf-8"))
    if not match:
        sys.exit(f"canonical pre-flight block missing in {CANONICAL.relative_to(ROOT)}")
    return match.group(0)


def targets() -> list[Path]:
    files = sorted((ROOT / "skills").glob("*/SKILL.md"))
    files += sorted(p for p in (ROOT / "commands").glob("*.md") if p.name != "README.md")
    files.append(ROOT / "templates" / "scheduled-run-prompt.md")
    return files


BRIEF_RE = re.compile(r"\bReturn only\b")
PROVIDER_RULE = re.compile(
    r"main agent makes all provider calls|makes no provider calls|loaded extension instructions",
    re.IGNORECASE,
)
# Files that describe the brief rule rather than containing a brief.
RULE_FILES = {"skills/core/references/harness.md"}


def brief_errors() -> list[str]:
    errors = []
    for path in sorted((ROOT / "skills").rglob("*.md")):
        rel = path.relative_to(ROOT).as_posix()
        if rel in RULE_FILES:
            continue
        text = path.read_text(encoding="utf-8")
        if BRIEF_RE.search(text) and not PROVIDER_RULE.search(" ".join(text.split())):
            errors.append(f"{rel}: subagent brief neither carries extension instructions "
                          "nor says the main agent makes all provider calls")
    return errors


def main(argv: list[str]) -> int:
    block = canonical_block()
    sync = "--sync" in argv
    errors: list[str] = []
    for path in targets():
        text = path.read_text(encoding="utf-8")
        found = BLOCK_RE.findall(text)
        rel = path.relative_to(ROOT)
        if len(found) != 1:
            errors.append(f"{rel}: expected exactly one pre-flight block, found {len(found)}")
            continue
        if found[0] != block:
            if sync:
                path.write_text(BLOCK_RE.sub(lambda _m: block, text), encoding="utf-8")
                print(f"synced {rel}")
            else:
                errors.append(f"{rel}: pre-flight block differs from {CANONICAL.relative_to(ROOT)}")
    errors += brief_errors()
    for err in errors:
        print(f"FAIL {err}")
    if errors:
        return 1
    print(f"OK pre-flight block present in {len(targets())} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
