#!/usr/bin/env python3
"""The skill evaluations (spec 9.13) stay complete and runnable.

Checks tests/evals/cases.json: every judgment-heavy skill, the board and setup have at least one
case with a rubric and at least one trigger case; checks name real fixture
files; the fixture workspace parses. Running the evaluations themselves needs
the claude CLI (tests/evals/run_evals.py, a release step).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "tests" / "evals"
JUDGMENT_HEAVY = {"think", "ideate", "create", "communicate", "initiative"}
COVERED = JUDGMENT_HEAVY | {"board", "welcome"}  # the ways in: they have to be honest about what works
CHECKS = {"unchanged", "contains", "regex", "tool_called", "min_tool_calls", "log_outcome"}


def main() -> int:
    errors: list[str] = []
    spec = json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))
    ids = set()
    for case in spec.get("cases", []):
        cid = case.get("id", "?")
        if cid in ids:
            errors.append(f"duplicate case id {cid}")
        ids.add(cid)
        if case.get("skill") not in COVERED:
            errors.append(f"{cid}: skill must be one of {sorted(COVERED)}")
        if not case.get("turns") or not all(isinstance(t, str) and t for t in case["turns"]):
            errors.append(f"{cid}: needs at least one user turn")
        if len(case.get("rubric") or []) < 3:
            errors.append(f"{cid}: needs a rubric of three or more criteria")
        unknown = set(case.get("checks", {})) - CHECKS
        if unknown:
            errors.append(f"{cid}: unknown checks {sorted(unknown)}")
        for rel in case.get("checks", {}).get("unchanged", []):
            if not (EVALS / "seed" / rel).is_file():
                errors.append(f"{cid}: fixture file {rel} does not exist")
        for rx in case.get("checks", {}).get("regex", []):
            try:
                re.compile(rx)
            except re.error as exc:
                errors.append(f"{cid}: bad regex {rx!r}: {exc}")
    covered = {c.get("skill") for c in spec.get("cases", [])}
    for skill in sorted(COVERED - covered):
        errors.append(f"no evaluation case for {skill}")
    triggered = {t.get("skill") for t in spec.get("triggers", [])}
    for skill in sorted(COVERED - triggered):
        errors.append(f"no trigger case for {skill}")
    for path in (EVALS / "seed").rglob("*.md"):
        if not path.read_text(encoding="utf-8").startswith("---\n"):
            errors.append(f"fixture {path.relative_to(EVALS)} has no frontmatter")
    for e in errors:
        print(f"FAIL {e}")
    if errors:
        return 1
    print(f"OK {len(ids)} evaluation cases, {len(triggered)} trigger skills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
