#!/usr/bin/env python3
"""scripts/knowledge-lint.py: each knowledge-model check fires on a seeded workspace."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "knowledge-lint.py"


def write(vault: Path, rel: str, text: str) -> Path:
    p = vault / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


class KnowledgeLintTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="tars-klint-"))
        self.vault = self.tmp / "ws"
        (self.vault / "_system").mkdir(parents=True)
        shutil.copy(ROOT / "templates" / "system" / "schemas.yaml", self.vault / "_system" / "schemas.yaml")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lint(self, *extra: str) -> tuple[int, dict]:
        proc = subprocess.run([sys.executable, str(SCRIPT), "--vault", str(self.vault), "--json", *extra],
                              capture_output=True, text=True)
        return proc.returncode, json.loads(proc.stdout)

    def checks(self, result: dict) -> set[str]:
        return {f["check"] for f in result["findings"]}

    def test_clean_workspace_has_no_warnings(self) -> None:
        rc, out = self.lint("--check", "dated_headings,duplicate_subjects,unknown_keys,stray_backups,unconfirmed")
        self.assertEqual(rc, 0)
        self.assertEqual(out["findings"], [])

    def test_each_check_fires(self) -> None:
        write(self.vault, "memory/products/orion.md",
              "---\ntags: [tars/product]\naliases: [Orion Platform]\ntars-staleness: transient\n"
              "tars-last-confirmed: 2020-01-01\ntars-made-up: x\n---\n# Orion\n## Update 2026-03-04\nx\n")
        write(self.vault, "memory/products/orion-platform.md",
              f"---\ntags: [tars/product]\ntars-last-confirmed: {time.strftime('%Y-%m-%d')}\n---\n# Orion Platform\n")
        write(self.vault, "memory/products/orion.md.bak", "old")
        rc, out = self.lint()
        self.assertEqual(rc, 0)
        self.assertTrue({"dated_headings", "duplicate_subjects", "unknown_keys", "stray_backups", "unconfirmed"}
                        <= self.checks(out), out)
        unconfirmed = [f["path"] for f in out["findings"] if f["check"] == "unconfirmed"]
        self.assertEqual(unconfirmed, ["memory/products/orion.md"])

    def test_decisions_are_records_not_linted_as_living(self) -> None:
        write(self.vault, "memory/decisions/d.md", "---\ntags: [tars/decision]\n---\n# D\n## 2026-03-04 call\nx\n")
        _rc, out = self.lint("--check", "dated_headings")
        self.assertEqual(out["findings"], [])

    def test_missing_schema_is_error(self) -> None:
        (self.vault / "_system" / "schemas.yaml").unlink()
        rc, out = self.lint("--check", "missing_schema")
        self.assertEqual(rc, 1)
        self.assertEqual(self.checks(out), {"missing_schema"})

    def test_stale_index(self) -> None:
        sys.path.insert(0, str(ROOT / "mcp" / "tars-vault" / "src"))
        from tars_vault import search_index as si
        note = write(self.vault, "memory/people/ann.md", "---\ntags: [tars/person]\n---\n# Ann\n")
        conn, _ = si.open_index(si.index_path(self.vault), load_vec=False)
        si.init_schema(conn, vec_enabled=False)
        si.upsert_note_fts(conn, si.NoteRecord(path="memory/people/ann.md", title="Ann", body="Ann",
                                               tier="A", source_type="memory"))
        conn.commit()
        conn.close()
        old = time.time() - 3600
        os.utime(note, (old, old))
        _rc, out = self.lint("--check", "stale_index")
        self.assertEqual(out["findings"], [])
        write(self.vault, "memory/people/bo.md", "---\ntags: [tars/person]\n---\n# Bo\n")
        _rc, out = self.lint("--check", "stale_index")
        self.assertEqual(out["findings"][0]["missing"], ["memory/people/bo.md"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
