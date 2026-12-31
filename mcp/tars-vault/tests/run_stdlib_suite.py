"""Deterministic stdlib-only MCP test runner.

Used by the regression suite when `pytest` is unavailable. It executes the
existing standalone test entrypoints in subprocesses instead of importing them
in-process, which keeps path and environment behavior aligned with the way the
tests are documented to run.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
FIXTURE_VAULT = TESTS / "fixtures" / "fixture-vault"


def _run_script(path: Path) -> int:
    env = os.environ.copy()
    env.setdefault("TARS_VAULT_PATH", str(FIXTURE_VAULT))
    # Never let a test write the user's real install pointer.
    env.setdefault("TARS_INSTALL_POINTER", str(Path(tempfile.gettempdir()) / "tars-stdlib-suite-pointer.json"))
    print(f"==> {path.name}")
    proc = subprocess.run(
        [sys.executable, str(path)],
        cwd=str(ROOT),
        env=env,
        text=True,
        capture_output=True,
    )
    if proc.stdout:
        print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, end="", file=sys.stderr)
    if proc.returncode != 0:
        print(f"FAILED {path.name} (rc={proc.returncode})", file=sys.stderr)
    return proc.returncode


def main() -> int:
    for name in ("test_tools.py", "test_skeleton.py", "test_search_index.py", "test_knowledge_model.py",
                 "test_thinking_tools.py", "test_schema_upgrade.py",
                 "test_install_fixes.py", "test_unattended_fixes.py", "test_weekly_sweep_fixes.py",
                 "test_owner_queue.py", "test_tracking.py", "test_board.py", "test_board_review.py", "test_setup.py", "test_context_schedule.py"):
        rc = _run_script(TESTS / name)
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
