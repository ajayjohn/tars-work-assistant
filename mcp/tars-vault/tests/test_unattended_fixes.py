#!/usr/bin/env python3
"""4.0.3 fixes found while running TARS unattended (generic cases only).

Covers: lint scanners through the helper (lint_scan) and a workspace secrets
scan, lint and maintain recording their own housekeeping state, last_session_at
stamped at session end (but not by scheduled runs), the out-of-scope count for
chat triage, and sweep watermarks that cannot skip undecided items, with
already-recorded ids dropped and hand-filled folder sources checked by ids.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "mcp" / "tars-vault" / "src"))

from tars_vault import _common, server  # noqa: E402
from tars_vault.tools.scaffold_workspace import scaffold_workspace  # noqa: E402


def _write(vault: Path, rel: str, text: str) -> Path:
    path = vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _iso(hours_ago: float) -> str:
    return (datetime.now().astimezone() - timedelta(hours=hours_ago)).replace(microsecond=0).isoformat()


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.pointer = self.tmp / "pointer.json"
        os.environ["TARS_INSTALL_POINTER"] = str(self.pointer)
        self.vault = self.tmp / "ws"
        r = scaffold_workspace(vault=str(self.vault), user_name="Test", obsidian=False)
        self.assertEqual(r["status"], "ok", r)
        self.v = str(self.vault)
        server._DIGEST_SENT.clear()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, name: str, **args) -> dict:
        return server._call_handler_sync(name, {"vault": self.v, **args}, self.v)


class LintScan(Base):
    def test_every_check_runs_through_the_helper(self) -> None:
        _write(self.vault, "memory/people/Dana Reyes.md",
               "---\ntags: [tars/person]\ntars-created: 2026-01-05\n---\n# Dana Reyes\n\nWorks with [[Nobody Here]].\n")
        r = self.call("lint_scan")
        self.assertEqual(r["status"], "ok", r)
        self.assertEqual(r["failed"], [], r["results"])
        self.assertEqual(set(r["results"]), {"knowledge", "schema", "health", "wikilinks", "heal", "hydration", "secrets"})
        self.assertIn("hydration", r["results"]["hydration"]["output"])

    def test_apply_is_limited_to_the_repair_tier(self) -> None:
        self.assertEqual(self.call("lint_scan", check="schema", apply=True)["status"], "error")
        self.assertEqual(self.call("lint_scan", apply=True)["status"], "error")
        r = self.call("lint_scan", check="wikilinks", apply=True)
        self.assertEqual(r["status"], "ok", r)
        _write(self.vault, "memory/people/Dana Reyes.md", "---\ntags: [tars/person]\n---\n# Dana Reyes\n")
        r = self.call("lint_scan", check="hydration", apply=True)
        self.assertEqual(r["results"]["hydration"]["written"], "_system/maturity.yaml", r)
        maturity = _common.parse_simple_yaml((self.vault / "_system" / "maturity.yaml").read_text(encoding="utf-8"))
        self.assertEqual(maturity["hydration"]["people_count"], 1)
        self.assertIn("onboarding", maturity)

    def test_workspace_secret_scan_gives_locations_only(self) -> None:
        secret = "AKIA" + "ABCDEFGHIJKLMNOP"
        _write(self.vault, "journal/2026-01/2026-01-05-notes.md", f"# Notes\n\nline two\nkey {secret}\n")
        r = self.call("scan_secrets", path=".")
        self.assertEqual(r["status"], "ok", r)
        self.assertGreaterEqual(r["total"], 1, r)
        hit = r["hits"][0]
        self.assertEqual((hit["file"], hit["line"]), ("journal/2026-01/2026-01-05-notes.md", 4))
        self.assertNotIn(secret, json.dumps(r))
        self.assertEqual(self.call("scan_secrets", path="../outside")["status"], "error")
        self.assertEqual(self.call("lint_scan", check="secrets")["results"]["secrets"]["output"]["total"], r["total"])
        self.assertEqual(self.call("scan_secrets", content="plain text")["classification"], "clean")


class Housekeeping(Base):
    def test_lint_records_its_own_health_check(self) -> None:
        path = self.vault / "_system" / "housekeeping-state.yaml"
        before = path.read_text(encoding="utf-8")
        r = self.call("housekeeping_state", action="record", section="last_health_check",
                      values={"broken_links": 3, "schema_errors": 0})
        self.assertEqual(r["status"], "ok", r)
        state = self.call("housekeeping_state")["state"]
        self.assertEqual(str(state["last_health_check"]["date"]), date.today().isoformat())
        self.assertEqual(state["last_health_check"]["broken_links"], 3)
        after = path.read_text(encoding="utf-8")
        self.assertIn("# TARS Housekeeping State", after)
        self.assertEqual(state["plugin_version"], _common.parse_simple_yaml(before)["plugin_version"])

    def test_record_rejects_other_keys_and_bad_values(self) -> None:
        self.assertEqual(self.call("housekeeping_state", action="record", section="plugin_version", values="9")["status"], "error")
        self.assertEqual(self.call("housekeeping_state", action="record", section="last_health_check",
                                   values={"owner": "x"})["status"], "error")
        self.assertEqual(self.call("housekeeping_state", action="record", section="last_health_check",
                                   values={"broken_links": "many"})["status"], "error")
        r = self.call("housekeeping_state", action="record", section="last_run", values={"persona_drift_check": "today"})
        self.assertEqual(r["written"], {"last_run.persona_drift_check": date.today().isoformat()})
        r = self.call("housekeeping_state", action="record", section="tasknotes_title_backfill_done", values=True)
        self.assertEqual(self.call("housekeeping_state")["state"]["tasknotes_title_backfill_done"], True)


class LastSession(Base):
    def _end(self, first_prompt: str) -> str:
        install = self.vault / "_system" / "install.yaml"
        text = install.read_text(encoding="utf-8")
        import re
        install.write_text(re.sub(r"^last_session_at:.*$", 'last_session_at: "2026-01-02"', text, flags=re.M), encoding="utf-8")
        transcript = self.tmp / "t.jsonl"
        transcript.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": first_prompt}}) + "\n",
                              encoding="utf-8")
        event = {"session_id": "s-1", "cwd": self.v, "transcript_path": str(transcript), "reason": "exit"}
        env = {**os.environ, "TARS_VAULT_PATH": self.v}
        subprocess.run([sys.executable, str(REPO / "hooks" / "session-end.py")], input=json.dumps(event),
                       text=True, capture_output=True, env=env, timeout=30, check=True)
        return _common.parse_simple_yaml(install.read_text(encoding="utf-8"))["last_session_at"]

    def test_real_session_stamps_today(self) -> None:
        self.assertEqual(str(self._end("Prepare my briefing")), date.today().isoformat())

    def test_scheduled_run_does_not_count(self) -> None:
        prompt = (REPO / "templates" / "scheduled-run-prompt.md").read_text(encoding="utf-8")
        self.assertEqual(str(self._end(prompt.replace("{{job}}", "lint"))), "2026-01-02")


class Sweep(Base):
    def start(self) -> str:
        # These cases start overlapping runs on purpose; the run claim is tested in test_weekly_sweep_fixes.
        return self.call("sweep_state", action="start", mode="unattended", acknowledge_active=True)["run_id"]

    def test_watermark_cannot_pass_the_last_decided_item(self) -> None:
        run = self.start()
        items = [{"id": f"m{i}", "sender": "pat@example.org", "subject": f"Item {i}", "at": _iso(10 - i)} for i in range(5)]
        self.call("sweep_state", action="triage", run_id=run, source="email", kind="message", items=items)
        # Capped run: only the two oldest were decided.
        self.call("sweep_state", action="record", run_id=run, source="email", items=items[:2])
        r = self.call("sweep_state", action="finish", run_id=run, watermarks={"email": _iso(0)}, health={"email": "ok"})
        self.assertIn("email", r["watermarks_refused"])
        self.assertEqual(r["health"]["email"]["ahead"], 3)
        self.assertNotIn("email", self.call("sweep_state")["watermarks"])
        run = self.start()
        self.call("sweep_state", action="record", run_id=run, source="email", items=items[:2])
        r = self.call("sweep_state", action="finish", run_id=run, watermarks={"email": items[1]["at"]})
        self.assertEqual(r["watermarks_accepted"], {"email": datetime.fromisoformat(items[1]["at"]).isoformat()})

    def test_exhausted_listing_may_advance_to_run_start_only(self) -> None:
        run = self.start()
        r = self.call("sweep_state", action="finish", run_id=run, watermarks={"email": _iso(-1)}, exhausted=["email"])
        self.assertIn("email", r["watermarks_refused"])
        run = self.start()
        r = self.call("sweep_state", action="finish", run_id=run, watermarks={"email": _iso(0.01)}, exhausted=["email"])
        self.assertIn("email", r["watermarks_accepted"])

    def test_recorded_ids_are_not_read_again(self) -> None:
        run = self.start()
        items = [{"id": "a1", "sender": "pat@example.org", "subject": "Plan", "at": _iso(3)},
                 {"id": "a2", "sender": "no-reply@example.org", "subject": "Digest", "at": _iso(2)}]
        r = self.call("sweep_state", action="triage", run_id=run, source="email", kind="message", items=items)
        self.assertEqual([x["decision"] for x in r["results"]], ["metadata", "skip"])
        self.call("sweep_state", action="record", run_id=run, source="email", items=[items[0]])
        run = self.start()
        r = self.call("sweep_state", action="triage", run_id=run, source="email", kind="message", items=items)
        self.assertEqual([x["decision"] for x in r["results"]], ["seen", "seen"])
        self.assertEqual(r["counts"]["seen"], 2)

    def test_folder_source_uses_ids_and_counts(self) -> None:
        run = self.start()
        self.call("sweep_state", action="record", run_id=run, source="flagged", items=[{"id": "f1"}, {"id": "f2"}])
        r = self.call("sweep_state", action="finish", run_id=run, watermarks={"flagged": _iso(0)},
                      folders={"flagged": {"ids": ["f1", "f2", "f3"]}})
        self.assertIn("flagged", r["watermarks_refused"])
        self.assertEqual(r["health"]["flagged"]["unrecorded"], 1)
        r = self.call("sweep_state", action="finish", run_id=self.start(), folders={"flagged": {"total": 5}})
        self.assertEqual(r["health"]["flagged"]["unrecorded"], 3)

    def test_chat_triage_counts_out_of_scope(self) -> None:
        r = self.call("sweep_state", action="triage", kind="chat",
                      items=[{"id": "c1", "conversation_id": "other-chat", "sender": "pat@example.org"}])
        self.assertEqual(r["counts"].get("out_of_scope"), 1)


if __name__ == "__main__":
    unittest.main()
