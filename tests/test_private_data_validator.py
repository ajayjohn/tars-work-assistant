#!/usr/bin/env python3
"""Acceptance test for validate-no-private-data: passes on clean content and
fails on each kind of planted private string."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VALIDATOR = Path(__file__).resolve().parent / "validate-no-private-data.py"


class PrivateDataValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="tars-private-"))
        (self.root / "skills" / "demo").mkdir(parents=True)
        (self.root / "skills" / "demo" / "SKILL.md").write_text(
            "# Demo\nResolve the calendar capability. Contact jane@example.com.\n"
            "Fixture connector mcp__00000000-0000-4000-8000-000000000001__list_events.\n"
        )
        self.denylist = self.root / "denylist.txt"
        self.denylist.write_text("# local terms\nQuasarbank\n")

    def tearDown(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def run_validator(self, *extra: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, TARS_PRIVATE_DENYLIST=str(self.denylist))
        return subprocess.run([sys.executable, str(VALIDATOR), "--root", str(self.root), *extra],
                              capture_output=True, text=True, env=env)

    def plant(self, text: str, rel: str = "skills/demo/SKILL.md") -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as fh:
            fh.write(text + "\n")

    def test_clean_tree_passes(self) -> None:
        r = self.run_validator()
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_each_planted_string_fails(self) -> None:
        cases = {
            "email": "Ping someone@realcorp.co for access.",  # tars:allow-private-data (planted fixture)
            "user path": "Notes live in /Users/pat/Notes/work.",  # tars:allow-private-data (planted fixture)
            "uuid": "Server 7f3e9a1c-0b2d-4c5e-8f60-112233445566 is the connector.",  # tars:allow-private-data (planted fixture)
            "record id": "Base appA1b2C3d4E5f6G7 holds tasks.",  # tars:allow-private-data (planted fixture)
            "provider": "Read the Outlook calendar first.",  # tars:allow-private-data (planted fixture)
            "denylist": "Prepare the Quasarbank renewal.",  # tars:allow-private-data (planted fixture)
        }
        for label, text in cases.items():
            with self.subTest(label):
                self.setUp()
                self.plant(text)
                r = self.run_validator()
                self.assertEqual(r.returncode, 1, f"{label} not caught:\n{r.stdout}")

    def test_provider_names_allowed_outside_behaviour_files(self) -> None:
        self.plant("Example extension for a fictional Outlook-like provider.", rel="docs/CATALOG.md")
        self.assertEqual(self.run_validator().returncode, 0)

    def test_branch_name_and_pull_request_text_are_checked(self) -> None:
        self.assertEqual(self.run_validator("--branch", "release-9.9.9").returncode, 0)
        r = self.run_validator("--branch", "pat-quasarbank-board-text")  # tars:allow-private-data (planted fixture)
        self.assertEqual(r.returncode, 1)
        self.assertIn("branch name", r.stdout)
        text = self.root.parent / f"{self.root.name}-pr.txt"
        self.addCleanup(text.unlink)
        text.write_text("Board text is formatted. Co-authored-by: Pat <pat@example.com>\n")
        self.assertEqual(self.run_validator("--pr-text", str(text)).returncode, 0)
        text.write_text("Built for quasarbank, ask someone@realcorp.co\n")  # tars:allow-private-data (planted fixture)
        r = self.run_validator("--pr-text", str(text))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.count("FAIL"), 2, r.stdout)

    def test_commit_addresses_and_messages_are_checked(self) -> None:
        repo = self.root / "repo"
        (repo / "tests").mkdir(parents=True)
        shutil.copy(VALIDATOR, repo / "tests" / VALIDATOR.name)

        def git(*args: str, email: str = "dev@example.com") -> None:
            subprocess.run(["git", "-c", "user.name=Dev", "-c", f"user.email={email}",
                            "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
                           cwd=repo, check=True, capture_output=True)

        def check() -> subprocess.CompletedProcess:
            return subprocess.run(
                [sys.executable, str(repo / "tests" / VALIDATOR.name), "--commits", "HEAD"],
                capture_output=True, text=True,
                env=dict(os.environ, TARS_PRIVATE_DENYLIST=str(self.denylist)))

        git("init", "-q")
        git("add", "-A")
        git("commit", "-qm", "first")
        self.assertEqual(check().returncode, 0, check().stdout)
        git("commit", "-q", "--allow-empty", "-m", "Prepare the Quasarbank renewal")  # tars:allow-private-data (planted fixture)
        self.assertIn("in message", check().stdout)
        git("commit", "-q", "--allow-empty", "-m", "second", email="dev@quasarbank.example")  # tars:allow-private-data (planted fixture)
        self.assertIn("in author address", check().stdout)
        self.assertEqual(check().returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
