#!/usr/bin/env python3
"""Maintenance scripts write notes only through the local TARS helper.

fix-wikilinks, heal-wikilinks and health-check --fix-prefixes must leave a
backup under _system/backups/, a changelog line, no sidecar backup beside the
note, and must refuse protected paths.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp" / "tars-vault" / "src"))
from tars_vault.script_writes import rewrite_note  # noqa: E402
from tars_vault.tools.scaffold_workspace import scaffold_workspace  # noqa: E402


class ScriptWriteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="tars-script-writes-"))
        self.vault = self.tmp / "ws"
        os.environ["TARS_INSTALL_POINTER"] = str(self.tmp / "install.json")
        self.assertEqual(scaffold_workspace(vault=str(self.vault), user_name="Alex Example")["status"], "ok")
        (self.vault / "memory" / "people").mkdir(parents=True, exist_ok=True)
        (self.vault / "memory" / "people" / "Dana Reyes.md").write_text(
            "---\ntags: [tars/person]\ntars-created: 2026-12-01\n---\n# Dana Reyes\n")

    def tearDown(self) -> None:
        os.environ.pop("TARS_INSTALL_POINTER", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, name: str, *args: str) -> dict:
        env = dict(os.environ, TARS_VAULT_PATH=str(self.vault))
        out = subprocess.run([sys.executable, str(ROOT / "scripts" / name), "--vault", str(self.vault), *args],
                             capture_output=True, text=True, env=env, check=True).stdout
        return json.loads(out)

    def changelog(self) -> str:
        return "".join(p.read_text() for p in (self.vault / "_system" / "changelog").glob("*.md"))

    def backups(self, rel: str) -> list[Path]:
        return list((self.vault / "_system" / "backups" / rel).glob("*.md"))

    def test_fix_wikilinks_goes_through_helper(self) -> None:
        note = self.vault / "journal" / "2026-12-01-note.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("---\ntags: [tars/journal]\ntars-created: 2026-12-01\n---\nMet [[[[Dana Reyes]]|Dana]].\n")
        r = self.run_script("fix-wikilinks.py", "--apply", "--json")
        self.assertEqual(r["files_modified"], 1)
        self.assertIn("[[Dana Reyes|Dana]]", note.read_text())
        self.assertEqual(len(self.backups("journal/2026-12-01-note.md")), 1)
        self.assertIn("fix-wikilinks `journal/2026-12-01-note.md`", self.changelog())
        self.assertEqual(sorted(p.name for p in note.parent.iterdir()), ["2026-12-01-note.md"])

    def test_heal_wikilinks_goes_through_helper(self) -> None:
        note = self.vault / "journal" / "2026-12-02-note.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("---\ntags: [tars/journal]\ntars-created: 2026-12-02\n---\nMet [[Dana Reyez]].\n")
        self.run_script("heal-wikilinks.py", "--apply", "--json")
        self.assertIn("[[Dana Reyes", note.read_text())
        self.assertIn("heal-wikilinks `journal/2026-12-02-note.md`", self.changelog())
        self.assertEqual(len(self.backups("journal/2026-12-02-note.md")), 1)

    def test_fix_prefixes_goes_through_helper(self) -> None:
        note = self.vault / "memory" / "people" / "Lee.md"
        note.write_text("---\ntags: [person]\ntars-created: 2026-12-01\n---\n# Lee\n")
        self.run_script("health-check.py", "--fix-prefixes", "--apply", "--json")
        self.assertIn("tars/person", note.read_text())
        self.assertIn("health-check `memory/people/Lee.md`", self.changelog())
        self.assertFalse(any(p.name.endswith(".pre-migration") for p in note.parent.iterdir()))

    def test_protected_paths_are_refused(self) -> None:
        r = rewrite_note(self.vault, self.vault / "_system" / "config.md", "x", tool="test", summary="x")
        self.assertEqual(r["status"], "error")
        self.assertIn("managed by TARS", r["reason"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
