#!/usr/bin/env python3
"""4.0.4 fixes from the first weekly review and repeated sweeps (generic cases only).

One test class per item (20 to 37) plus the design principle. Items that are
documentation only are covered by doc-contract assertions on the shipped
skill references. All names, addresses and ids are fictional; card-like
numbers are built at runtime with a Luhn computation, never written as
literals.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "mcp" / "tars-vault" / "src"))

from tars_vault import server, state  # noqa: E402
from tars_vault.tools.scaffold_workspace import _plugin_version, scaffold_workspace  # noqa: E402


def _write(vault: Path, rel: str, text: str) -> Path:
    path = vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _iso(hours_ago: float) -> str:
    return (datetime.now().astimezone() - timedelta(hours=hours_ago)).replace(microsecond=0).isoformat()


def _doc(rel: str) -> str:
    """A shipped doc with line wrapping folded to single spaces."""
    return " ".join((REPO / rel).read_text(encoding="utf-8").split())


def _luhn_number(prefix: str = "4000", length: int = 16) -> str:
    """A checksum-valid test number built at runtime."""
    body = prefix + "0" * (length - len(prefix) - 1)
    total = 0
    for i, ch in enumerate(reversed(body)):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return body + str((10 - total % 10) % 10)


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        os.environ["TARS_INSTALL_POINTER"] = str(self.tmp / "pointer.json")
        self.vault = self.tmp / "ws"
        r = scaffold_workspace(vault=str(self.vault), user_name="Test", obsidian=False)
        self.assertEqual(r["status"], "ok", r)
        self.v = str(self.vault)
        server._DIGEST_SENT.clear()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, name: str, **args) -> dict:
        return server._call_handler_sync(name, {"vault": self.v, **args}, self.v)

    def ok(self, name: str, **args) -> dict:
        r = self.call(name, **args)
        self.assertEqual(r.get("status"), "ok", r)
        return r

    def setting(self, key: str, value) -> None:
        self.ok("write_setting", key=key, value=value)

    def start(self, **args) -> str:
        r = self.ok("sweep_state", action="start", **args)
        self.assertTrue(r["started"], r)
        return r["run_id"]


class Item20TelemetryRollup(Base):
    def test_tool_runs_without_a_shell(self) -> None:
        r = self.ok("telemetry_rollup", days=7)
        self.assertEqual(r["format"], "json")
        self.assertIsInstance(r["output"], dict)
        self.assertIsInstance(self.ok("telemetry_rollup", format="text")["output"], str)

    def test_skills_point_at_the_tool(self) -> None:
        for rel in ("skills/maintain/references/weekly.md", "skills/learn/references/patterns.md",
                    "skills/briefing/references/daily.md"):
            text = _doc(rel)
            self.assertIn("telemetry_rollup", text, rel)
            self.assertNotIn("python3 scripts/telemetry-rollup.py", text, rel)


class Item21HousekeepingFields(Base):
    def test_new_fields_are_accepted(self) -> None:
        self.ok("housekeeping_state", action="record", section="last_maintenance", values={"note": "weekly"})
        self.ok("housekeeping_state", action="record", section="inbox",
                values={"last_items_processed": 4, "last_batch_id": "b-1", "note": "stubs moved"})
        self.ok("housekeeping_state", action="record", section="last_sync",
                values={"calendar_window": "2026-01-01..2026-01-07", "note": "ok"})
        state_ = self.ok("housekeeping_state")["state"]
        self.assertEqual(state_["inbox"]["last_items_processed"], 4)
        self.assertEqual(state_["last_sync"]["calendar_window"], "2026-01-01..2026-01-07")
        r = self.call("housekeeping_state", action="record", section="inbox", values={"last_items_processed": "four"})
        self.assertEqual(r["status"], "error")


class Item22SessionStubs(Base):
    STUB = ("---\ntags:\n  - tars/inbox\ntars-source: claude-session\ntars-trigger: session-end\n"
            "tars-transcript-path: \"\"\ntars-status: pending\n---\n# Claude session captured\n\nRun inbox to triage.\n")

    def test_intake_triage_marks_pointer_stubs(self) -> None:
        r = self.ok("sweep_state", action="triage", kind="intake",
                    items=[{"id": "s1", "text": self.STUB}, {"id": "n1", "text": "Short note: call Dana about the pilot."}])
        decisions = {x["id"]: x["decision"] for x in r["results"]}
        self.assertEqual(decisions, {"s1": "stub", "n1": "note"})
        self.assertEqual(r["counts"]["stub"], 1)

    def test_hooks_write_no_pending_stubs(self) -> None:
        for path in (REPO / "hooks").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("claude-session-", text, f"{path.name} must not write session stubs to the inbox")

    def test_inbox_doc_names_the_only_consumer(self) -> None:
        text = _doc("skills/maintain/references/inbox.md")
        self.assertIn("decision `stub`", text)
        self.assertIn("only consumer", text)


class Item23SecretClasses(Base):
    def test_hits_are_classed_named_and_never_carry_text(self) -> None:
        number = _luhn_number()
        _write(self.vault, "memory/people/Dana Reyes.md",
               f"---\ntitle: Dana Reyes\n---\nDana mentioned a salary review and a lawsuit.\nCard {number}\n")
        r = self.ok("scan_secrets", path=".")
        classes = {h["class"] for h in r["hits"]}
        self.assertEqual(classes, {"credential", "flagged_content"})
        self.assertTrue(all(h["name"] for h in r["hits"]), "every hit is named")
        self.assertNotIn(number, json.dumps(r))
        self.assertGreaterEqual(r["by_class"]["credential"], 1)
        cred = self.ok("scan_secrets", path=".", **{"class": "credential"})
        self.assertTrue(cred["hits"])
        self.assertEqual({h["class"] for h in cred["hits"]}, {"credential"})

    def test_non_checksum_numbers_are_not_cards(self) -> None:
        bad = _luhn_number()[:-1] + str((int(_luhn_number()[-1]) + 1) % 10)
        _write(self.vault, "journal/2026-01/order.md", f"Order {bad}\n")
        r = self.ok("scan_secrets", path="journal", **{"class": "credential"})
        self.assertEqual(r["hits"], [])

    def test_weekly_reports_only_credentials(self) -> None:
        self.assertIn('class="credential"', _doc("skills/maintain/references/weekly.md"))


class Item24Reconcile(Base):
    def stage(self, items, **kw) -> dict:
        return self.ok("proposals", action="stage", items=items, **kw)

    def test_vanished_ids_are_orphaned_never_deleted(self) -> None:
        self.stage([{"kind": "task", "title": "Send pilot plan", "external_id": "t-1"},
                    {"kind": "task", "title": "Book review room", "external_id": "t-2"}], source_item="m1")
        r = self.ok("proposals", action="reconcile", provider_items=[{"id": "t-1", "title": "Send pilot plan"},
                                                                     {"id": "t-9", "title": "Unknown item"}],
                    provider_items_complete=True)
        self.assertEqual([o["external_id"] for o in r["orphaned"]], ["t-2"])
        self.assertEqual([u["id"] for u in r["unknown"]], ["t-9"])
        self.assertEqual(r["counts"]["orphaned_now"], 1)
        listed = self.ok("proposals", action="list", status="all")
        self.assertEqual(len(listed.get("items") or listed.get("proposals") or []), 2, "nothing deleted")

    def test_partial_listing_only_orphans_on_failed_lookup(self) -> None:
        self.stage([{"kind": "task", "title": "Draft budget", "external_id": "t-3"}], source_item="m2")
        r = self.ok("proposals", action="reconcile", provider_items=[])
        self.assertEqual(r["orphaned"], [])
        self.assertEqual(r["counts"]["unchecked"], 1)
        r = self.ok("proposals", action="reconcile", provider_items=[], lookups={"t-3": False})
        self.assertEqual(len(r["orphaned"]), 1)

    def test_finished_in_the_provider_closes_here(self) -> None:
        a, b, c = self.stage([{"kind": "task", "title": t, "external_id": x} for t, x in
                              (("Draft budget", "t-1"), ("Book review room", "t-2"), ("Order badges", "t-3"))], source_item="m9")["staged"]
        r = self.ok("proposals", action="reconcile", provider_items=[{"id": "t-1", "done": True}, {"id": "t-3", "done": False}],
                    lookups={"t-2": "done"})
        self.assertEqual(([f["id"] for f in r["finished"]], r["orphaned"], r["counts"]["linked_present"]), ([a, b], [], 1))
        row = self.ok("proposals", action="list", status="handled")["proposals"][0]
        self.assertEqual((row["closed_by"], row["note"]), ("provider", "Closed in the tasks system"))
        # Reopened here: the provider's old state must not close it again.
        self.ok("proposals", action="resolve", decision="reopen", ids=[a])
        done = [{"id": "t-1", "done": True}]
        r = self.ok("proposals", action="reconcile", provider_items=done)
        self.assertEqual(([x["id"] for x in r["conflicts"]], r["finished"]), ([a], []))
        self.ok("proposals", action="reconcile", provider_items=[{"id": "t-1", "done": False}])
        self.assertEqual(len(self.ok("proposals", action="reconcile", provider_items=done)["finished"]), 1)

    def test_stage_rejects_duplicate_provider_id_and_links_covered_items(self) -> None:
        self.stage([{"kind": "task", "title": "Share the roadmap draft"}], source_item="m3")
        r = self.stage([{"kind": "task", "title": "Share roadmap draft", "external_id": "t-5"}], source_item="m3")
        self.assertEqual(r["staged"], [])
        self.assertEqual(r["linked"][0]["external_id"], "t-5")
        r = self.stage([{"kind": "task", "title": "Something else", "external_id": "t-5"}], source_item="m4")
        self.assertEqual(r["staged"], [])
        self.assertIn("provider id already staged", r["rejected"][0]["reason"])

    def test_weekly_runs_reconcile_before_duplicates(self) -> None:
        text = _doc("skills/maintain/references/weekly.md")
        self.assertLess(text.index('action="reconcile"'), text.index('action="duplicates"'))


class Item25Duplicates(Base):
    def test_pairs_only_where_both_sides_exist(self) -> None:
        self.ok("proposals", action="stage", source_item="a",
                items=[{"kind": "task", "title": "Prepare quarterly review deck", "external_id": "t-1"}])
        self.ok("proposals", action="stage", source_item="b",
                items=[{"kind": "task", "title": "Prepare the quarterly review deck", "external_id": "t-2"}])
        self.assertEqual(self.ok("proposals", action="duplicates")["count"], 1)
        self.ok("proposals", action="reconcile", provider_items=[{"id": "t-1"}], provider_items_complete=True)
        self.assertEqual(self.ok("proposals", action="duplicates")["count"], 0)


class Item26ActionableNumbering(unittest.TestCase):
    def test_weekly_numbers_only_actionable_items(self) -> None:
        text = _doc("skills/maintain/references/weekly.md")
        self.assertIn("Number only actionable items", text)
        self.assertNotIn("Number items continuously", text)
        self.assertIn("[queue]", text)
        self.assertIn("[waiting]", text)


class Item27WeeklyLastRun(Base):
    def test_weekly_review_fields(self) -> None:
        self.ok("housekeeping_state", action="record", section="last_run",
                values={"weekly_review": "today", "weekly_review_items": 7,
                        "weekly_review_path": "journal/2026-01/weekly-review.md"})
        last = self.ok("housekeeping_state")["state"]["last_run"]
        self.assertEqual(str(last["weekly_review"]), date.today().isoformat())
        self.assertEqual(last["weekly_review_items"], 7)
        self.assertIn("weekly_review", _doc("skills/maintain/references/weekly.md"))


class Item28LintVersion(Base):
    def test_lint_record_stamps_plugin_version(self) -> None:
        self.ok("housekeeping_state", action="record", section="last_health_check", values={"schema_errors": 0})
        hc = self.ok("housekeeping_state")["state"]["last_health_check"]
        self.assertEqual(str(hc["plugin_version"]), _plugin_version())

    def test_harness_review_ignores_older_lint(self) -> None:
        self.assertIn("older plugin version", _doc("skills/maintain/references/weekly.md"))


class Item29CalendarGaps(Base):
    def test_capture_start_defaults_to_install_date_and_setting_wins(self) -> None:
        r = self.ok("context_gaps")
        self.assertEqual(r["capture_start"], date.today().isoformat())
        self.setting("capture.start_date", "2026-02-01")
        self.assertEqual(self.ok("context_gaps")["capture_start"], "2026-02-01")

    def test_sync_doc(self) -> None:
        text = _doc("skills/maintain/references/sync.md")
        self.assertIn("capture_start", text)
        self.assertIn("one line", text)


class Item30RunClaims(Base):
    def test_start_refuses_while_a_run_is_active_until_acknowledged(self) -> None:
        first = self.start(sources=["email"])
        r = self.ok("sweep_state", action="start")
        self.assertFalse(r["started"])
        self.assertNotIn("run_id", r)
        self.assertEqual(r["active_runs"][0]["run_id"], first)
        second = self.start(acknowledge_active=True)
        self.assertNotEqual(second, first)
        status = self.ok("sweep_state")
        self.assertEqual({u["run_id"] for u in status["unfinished_runs"]}, {first, second})
        self.assertIn("age_minutes", status["unfinished_runs"][0])

    def test_runs_on_other_sources_do_not_block(self) -> None:
        self.start(sources=["email"])
        self.start(sources=["chat"])
        self.assertFalse(self.ok("sweep_state", action="start", sources=["chat", "email"])["started"])

    def test_runs_older_than_the_ttl_do_not_block(self) -> None:
        self.setting("sweep.run_ttl_minutes", 1)
        run = self.start()
        data = state.load(self.vault / "_system/sweep-state.json")
        data["runs"][run]["started_at"] = _iso(1)
        state.save(self.vault / "_system/sweep-state.json", data)
        self.start()

    def test_stale_run_writes_no_health(self) -> None:
        fast = self.start()
        items = [{"id": f"m{i}", "sender": "pat@example.org", "subject": f"S{i}", "at": _iso(5 - i)} for i in range(3)]
        self.ok("sweep_state", action="triage", run_id=fast, source="email", kind="message", items=items)
        self.ok("sweep_state", action="record", run_id=fast, source="email", items=items)
        slow = self.start(acknowledge_active=True)
        self.ok("sweep_state", action="triage", run_id=slow, source="email", kind="message", items=items[:1])
        self.ok("sweep_state", action="finish", run_id=fast, watermarks={"email": items[-1]["at"]}, health={"email": "ok"})
        r = self.ok("sweep_state", action="finish", run_id=slow, health={"email": {"status": "ok", "ahead": 40}})
        self.assertTrue(r["stale_run"])
        self.assertIn("email", r["stale_sources"])
        self.assertEqual(r["health"]["email"]["ahead"], 0, "the stale run did not overwrite health")


class Item31ReadBudget(Base):
    def setUp(self) -> None:
        super().setUp()
        self.setting("mail.read_budget.per_run", 10)
        self.setting("mail.read_budget.per_day", 3)
        self.setting("mail.read_budget.reserve", 1)
        self.setting("mail.read_budget.override_max", 1)

    def spend(self, conv: str, **kw) -> dict:
        return self.ok("sweep_state", action="spend", source="email", conversation_id=conv, **kw)

    def test_reserve_override_and_breakdown(self) -> None:
        self.assertTrue(self.spend("q1", purpose="answer")["allowed"])
        self.assertTrue(self.spend("q2", purpose="answer")["allowed"])
        blocked = self.spend("q3", purpose="answer")
        self.assertFalse(blocked["allowed"], "ad hoc reads cannot take the reserve")
        self.assertIn("reserved for the sweep", blocked["reason"])
        self.assertFalse(self.spend("q3")["allowed"], "no purpose and no run is not a sweep")
        run = self.start()
        self.assertTrue(self.spend("c1", run_id=run)["allowed"], "the sweep may use the reserve")
        self.assertFalse(self.spend("c2", run_id=run)["allowed"], "daily limit")
        self.assertEqual(self.call("sweep_state", action="spend", source="email", conversation_id="q3",
                                   purpose="answer", override=True)["status"], "error", "override needs a reason")
        r = self.spend("q3", purpose="answer", override=True, reason="owner asked for this thread")
        self.assertTrue(r["allowed"])
        self.assertFalse(self.spend("q4", purpose="answer", override=True, reason="again")["allowed"], "override cap")
        status = self.ok("sweep_state")
        self.assertEqual(status["reads_today"], 4)
        self.assertEqual(status["reads_today_by"]["purpose"], {"answer": 3, "sweep": 1})
        self.assertEqual(status["reads_today_by"]["run"][run], 1)
        self.assertEqual(status["reads_today_by"]["source"], {"email": 4})
        self.assertEqual(status["left_today"], 0)
        self.assertEqual(status["overrides_today"], 1)
        logged = "\n".join(p.read_text(encoding="utf-8") for p in (self.vault / "_system").rglob("*")
                           if p.is_file() and "changelog" in str(p))
        self.assertIn("read budget override", logged)

    def test_ad_hoc_readers_spend_from_the_budget(self) -> None:
        self.assertIn('purpose="answer"', _doc("skills/answer/SKILL.md"))
        self.assertIn('purpose="sweep"', _doc("skills/maintain/references/sweep.md"))

    def test_raised_settings_are_flagged_until_restored(self) -> None:
        self.ok("write_setting", key="mail.read_budget.per_run", value=50, set_by="weekly review")
        raised = self.ok("sweep_state")["settings_raised"]
        self.assertIn("mail.read_budget.per_run", raised)
        self.assertEqual(raised["mail.read_budget.per_run"]["set_by"], "weekly review")
        from tars_vault import settings

        self.setting("mail.read_budget.per_run", settings.SCHEMA["mail.read_budget.per_run"][1])
        self.assertNotIn("mail.read_budget.per_run", self.ok("sweep_state")["settings_raised"])


class Item32ReadCounts(Base):
    def test_reads_from_the_ledger_and_colliding_counts_rejected(self) -> None:
        run = self.start()
        for conv, source in (("c1", "email"), ("c2", "email"), ("c3", "chat")):
            self.ok("sweep_state", action="spend", run_id=run, source=source, conversation_id=conv)
        self.ok("sweep_state", action="spend", run_id=run, source="email", conversation_id="c1")  # refused: same conv
        r = self.ok("sweep_state", action="finish", run_id=run, counts={"reads": 99, "proposals": 2})
        self.assertEqual(r["reads"], 3)
        self.assertEqual(r["reads_by_source"], {"email": 2, "chat": 1})
        self.assertEqual(r["counts_rejected"], ["reads"])
        self.assertEqual(r["counts"]["reads"], 3)
        self.assertEqual(r["counts"]["proposals"], 2)


class Item33HealthAndExhausted(Base):
    def test_health_object_and_advance_exhausted(self) -> None:
        run = self.start()
        items = [{"id": "m1", "sender": "pat@example.org", "subject": "A", "at": _iso(4)},
                 {"id": "m2", "sender": "pat@example.org", "subject": "B", "at": _iso(2)}]
        self.ok("sweep_state", action="record", run_id=run, source="email", items=items)
        r = self.ok("sweep_state", action="finish", run_id=run, exhausted=["email"], advance_exhausted=True,
                    health={"email": {"status": "ok", "ahead": 2, "note": "capped"}, "chat": "unresolved"})
        self.assertEqual(r["watermarks_accepted"]["email"], datetime.fromisoformat(items[1]["at"]).isoformat())
        self.assertEqual(r["health"]["email"]["ahead"], 2)
        self.assertEqual(r["health"]["email"]["note"], "capped")
        self.assertEqual(r["health"]["chat"]["status"], "unresolved")

    def test_sweep_doc(self) -> None:
        text = _doc("skills/maintain/references/sweep.md")
        self.assertIn("advance_exhausted", text)
        self.assertIn("{status, ahead, note}", text)


class Item34BriefingCoverage(unittest.TestCase):
    def test_briefing_reads_sweep_status(self) -> None:
        text = _doc("skills/briefing/references/daily.md")
        self.assertIn("sweep_state", text)
        self.assertIn('never print "not queried"', text)


class Item35MessageSearch(Base):
    def test_chat_allow_list(self) -> None:
        items = [{"id": "x1", "chat_id": "chat-a", "sender": "pat@example.org", "subject": "hi"},
                 {"id": "x2", "chatId": "chat-b", "sender": "pat@example.org", "subject": "hi"}]
        r = self.ok("sweep_state", action="triage", kind="chat", items=items, allow=["chat-a"])
        decisions = {x["id"]: x for x in r["results"]}
        self.assertTrue(decisions["x2"]["reason"].startswith("not_allowed"))
        self.assertNotEqual(decisions["x1"]["reason"].split(":")[0], "not_allowed")
        self.assertEqual(r["counts"]["not_allowed"], 1)

    def test_docs(self) -> None:
        text = _doc("skills/maintain/references/sweep.md")
        for needle in ('query "*"', "allow", "250 characters", "date-filtered search"):
            self.assertIn(needle, text, needle)


class Item36ExtractText(Base):
    def test_strips_markup_and_pages(self) -> None:
        body = "<html><head><style>p{}</style></head><body>" + "<p>Hello Dana.</p>" * 50 + \
               "<script>var x=1;</script></body></html>"
        path = _write(self.vault, "inbox/pending/result.html", body)
        r = self.ok("extract_text", path=str(path), max_chars=100)
        self.assertEqual(r["format"], "html")
        self.assertNotIn("<p>", r["text"])
        self.assertNotIn("var x", r["text"])
        self.assertEqual(len(r["text"]), 100)
        self.assertEqual(r["next_offset"], 100)
        last = self.ok("extract_text", path=str(path), offset=r["chars_total"] - 5)
        self.assertIsNone(last["next_offset"])

    def test_refuses_paths_outside_allowed_places(self) -> None:
        # A system file is outside the vault and every temp root, wherever the
        # repo checkout itself lives (a clean clone may sit under a temp dir).
        r = self.call("extract_text", path="/etc/hosts")
        self.assertEqual(r["status"], "error")

    def test_doc(self) -> None:
        text = _doc("skills/maintain/references/sweep.md")
        self.assertIn("extract_text", text)
        self.assertIn("tokens", text)


class Item37WindowDays(Base):
    def test_no_watermark_reported(self) -> None:
        run = self.start()
        r = self.ok("sweep_state", action="triage", run_id=run, source="email", kind="message",
                    items=[{"id": "m1", "sender": "pat@example.org", "subject": "x", "at": _iso(1)}])
        self.assertTrue(r["no_watermark"])
        self.assertEqual(r["default_window_days"], 7)
        self.assertIn("window_days", _doc("docs/EXTENSIONS.md"))


class DesignPrinciple(unittest.TestCase):
    def test_three_groups_are_documented(self) -> None:
        for rel in ("skills/maintain/SKILL.md", "skills/lint/SKILL.md", "skills/maintain/references/weekly.md"):
            text = _doc(rel).lower()
            for needle in ("run now", "queue for the owner", "wait for"):
                self.assertIn(needle, text, f"{rel}: {needle}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
