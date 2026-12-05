#!/usr/bin/env python3
"""Learning and capture contract tests (spec section 10, phase 3).

Session markers and telemetry run through the real hooks as subprocesses; the
sweep, proposals, freshness, understanding check, profile and schedule tools are
called in-process. All names are fictional.
"""
from __future__ import annotations

import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_extension_hooks import ContractBase, ROOT, manifest  # noqa: E402

from tars_vault.tools.freshness import freshness  # noqa: E402
from tars_vault.tools.migrate_keys import migrate_keys  # noqa: E402
from tars_vault.tools.proposals import proposals  # noqa: E402
from tars_vault.tools.resolve_capability import resolve_capability  # noqa: E402
from tars_vault.tools.scheduled_jobs import scheduled_jobs  # noqa: E402
from tars_vault.tools.session_digest import session_digest  # noqa: E402
from tars_vault.tools.sweep_state import sweep_state  # noqa: E402
from tars_vault.tools.understanding_check import understanding_check  # noqa: E402
from tars_vault.tools.update_section import update_section  # noqa: E402
from tars_vault.tools.validate_extension import validate_extension  # noqa: E402
from tars_vault.tools.write_profile import write_profile  # noqa: E402


def transcript(path: Path, turns: list[tuple[str, str]]) -> Path:
    lines = []
    for i, (role, text) in enumerate(turns):
        lines.append(json.dumps({"type": role, "timestamp": f"2026-11-30T10:0{i}:00Z",
                                 "message": {"role": role, "content": [{"type": "text", "text": text}]}}))
    lines.append(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": "SECRET TOOL OUTPUT"}]}}))
    path.write_text("\n".join(lines) + "\n")
    return path


class CaptureBase(ContractBase):
    def settings(self, text: str) -> None:
        path = self.vault / "_system" / "settings.yaml"
        path.write_text(path.read_text() + "\n" + text if path.exists() else text)

    def v(self) -> str:
        return str(self.vault)


class SessionMarkerTests(CaptureBase):
    def test_marker_for_session_outside_workspace_then_digest_once(self) -> None:
        t = transcript(self.outside / "s1.jsonl", [
            ("user", "<system-reminder>ignore me</system-reminder>FYI the Orion launch moved to 2027-02-01."),
            ("assistant", "Noted."),
        ])
        event = {"session_id": "sess-outside-1", "transcript_path": str(t), "cwd": str(self.outside)}
        self.hook("session-start.py", event, cwd=self.outside, env_vault=False)
        marker = self.vault / "inbox" / "sessions" / "sess-outside-1.json"
        self.assertTrue(marker.is_file(), "session outside the workspace is marked via the install pointer")
        self.hook("session-end.py", {**event, "reason": "exit"}, cwd=self.outside, env_vault=False)
        data = json.loads(marker.read_text())
        self.assertTrue(data["ended_at"])
        self.assertEqual(data["cwd"], str(self.outside))

        listed = session_digest(vault=self.v(), action="list")
        self.assertEqual([s["session_id"] for s in listed["sessions"]], ["sess-outside-1"])
        read = session_digest(vault=self.v(), action="read", session_id="sess-outside-1")
        self.assertIn("Orion launch moved", read["text"])
        self.assertNotIn("ignore me", read["text"])
        self.assertNotIn("SECRET TOOL OUTPUT", read["text"])

        # The sweep applies the fact (silent tier: changelog) and records the session.
        (self.vault / "memory" / "products").mkdir(parents=True, exist_ok=True)
        (self.vault / "memory" / "products" / "orion.md").write_text(
            "---\ntags: [tars/product]\ntars-summary: Orion\ntars-status: active\ntars-created: 2026-01-01\n"
            "tars-modified: 2026-01-01\n---\n\n## Summary\n\nOrion.\n\n## Current state\n\nLaunch 2026-12-01.\n")
        up = update_section(vault=self.v(), file="memory/products/orion.md", heading="Current state",
                            content="Launch moved to 2027-02-01.", source="session sess-out")
        self.assertEqual(up["status"], "ok", up)
        rec = session_digest(vault=self.v(), action="record", session_id="sess-outside-1",
                             summary="Orion launch date changed", applied=["Orion: launch 2027-02-01"])
        self.assertEqual(rec["status"], "ok", rec)
        digest = (self.vault / rec["record"]).read_text()
        self.assertIn("Orion launch date changed", digest)
        log = "".join(p.read_text() for p in (self.vault / "_system" / "changelog").glob("*.md"))
        self.assertIn("memory/products/orion.md", log)
        self.assertIn("session_digest", log)
        self.assertEqual(session_digest(vault=self.v(), action="list")["sessions"], [], "read once")

    def test_live_capture_and_excluded_projects_are_skipped(self) -> None:
        t = transcript(self.outside / "s2.jsonl", [("user", "remember X")])
        live = {"session_id": "sess-live", "transcript_path": str(t), "cwd": str(self.vault)}
        self.hook("session-start.py", live)
        self.hook("post-tool-use.py", {**live, "tool_name": "mcp__plugin_tars_tars-vault__update_section",
                                       "tool_input": {"file": "memory/x.md"}, "tool_response": {"status": "ok"}})
        self.hook("session-end.py", live)
        self.settings(f"sessions:\n  excluded_projects:\n    - {self.outside / 'private'}\n")
        (self.outside / "private").mkdir()
        hidden = {"session_id": "sess-private", "transcript_path": str(t), "cwd": str(self.outside / "private")}
        self.hook("session-start.py", hidden, cwd=self.outside / "private", env_vault=False)
        self.assertFalse((self.vault / "inbox" / "sessions" / "sess-private.json").exists())
        listed = session_digest(vault=self.v(), action="list")
        self.assertEqual(listed["sessions"], [])
        self.assertEqual(listed["skipped"]["captured-live"], 1)

    def test_listing_proposals_does_not_count_as_live_capture(self) -> None:
        ev = {"session_id": "sess-read", "transcript_path": "", "cwd": str(self.vault)}
        self.hook("session-start.py", ev)
        self.hook("post-tool-use.py", {**ev, "tool_name": "mcp__x__proposals", "tool_input": {"action": "list"},
                                       "tool_response": {"status": "ok"}})
        data = json.loads((self.vault / "inbox" / "sessions" / "sess-read.json").read_text())
        self.assertFalse(data["captured_live"])


class TelemetryTests(CaptureBase):
    def test_hooks_record_session_and_skill_events(self) -> None:
        ev = {"session_id": "sess-tel", "cwd": str(self.vault)}
        self.hook("session-start.py", ev)
        self.hook("post-tool-use.py", {**ev, "tool_name": "Skill", "tool_input": {"skill": "tars:briefing"}})
        self.hook("session-end.py", ev)
        events = []
        for path in (self.vault / "_system" / "telemetry").glob("*.jsonl"):
            events += [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        kinds = {e["event"] for e in events}
        self.assertIn("session_start", kinds, "no session events recorded")
        self.assertIn("session_end", kinds)
        skills = [e for e in events if e["event"] == "skill_invoked"]
        self.assertTrue(skills, "no skill events recorded")
        self.assertEqual(skills[0]["skill"], "briefing")


class SweepTests(CaptureBase):
    def test_triage_never_reads_bulk_mail_and_prefers_relevant_senders(self) -> None:
        self.settings("org:\n  internal_domains:\n    - example.com\n  manager: Pat Example\n")
        run = sweep_state(vault=self.v(), action="start")
        items = [
            {"id": "1", "sender": "news@vendor.example.org", "subject": "Weekly digest", "headers": {"List-Unsubscribe": "<x>"}},
            {"id": "2", "sender": "no-reply@tools.example.net", "subject": "Build passed"},
            {"id": "3", "sender": "lee@example.com", "subject": "Budget question", "to": ["me@example.com"]},
            {"id": "4", "sender": "Pat Example <pat@partner.example.org>", "sender_name": "Pat Example", "subject": "1:1"},
            {"id": "5", "sender": "sam@example.org", "subject": "Hello", "to": ["x@example.org"], "cc": ["me@example.com"]},
            {"id": "6", "sender": "all@example.com", "subject": "Announcement: office move"},
            {"id": "7", "sender": "ceo@example.com", "subject": "Company announcement: all-hands moved",
             "to": ["all-staff@example.com"]},
            {"id": "8", "sender": "kim@example.com", "subject": "Re: prep for all-hands", "to": ["me@example.com"]},
        ]
        out = sweep_state(vault=self.v(), action="triage", kind="message", items=items, owner_addresses=["me@example.com"])
        decisions = {r["id"]: r["decision"] for r in out["results"]}
        self.assertEqual(decisions["1"], "skip")
        self.assertEqual(decisions["2"], "skip")
        self.assertEqual(decisions["3"], "read")
        self.assertEqual(decisions["4"], "read")
        self.assertEqual(decisions["5"], "skip")
        self.assertEqual(decisions["6"], "skip")
        self.assertEqual(decisions["7"], "skip", "distribution list and announcement subject")
        self.assertEqual(decisions["8"], "read")
        self.assertTrue(run["run_id"])

    def test_read_budget_stops_reads(self) -> None:
        self.settings("mail:\n  read_budget:\n    per_run: 2\n    per_day: 3\n")
        run = sweep_state(vault=self.v(), action="start")["run_id"]
        spend = lambda c, r=run: sweep_state(vault=self.v(), action="spend", run_id=r, source="email", conversation_id=c)  # noqa: E731
        self.assertTrue(spend("c1")["allowed"])
        self.assertFalse(spend("c1")["allowed"], "one read per conversation")
        self.assertTrue(spend("c2")["allowed"])
        self.assertFalse(spend("c3")["allowed"], "per-run budget")
        run2 = sweep_state(vault=self.v(), action="start", acknowledge_active=True)["run_id"]
        self.assertTrue(spend("c4", run2)["allowed"])
        blocked = spend("c5", run2)
        self.assertFalse(blocked["allowed"], "per-day budget")
        self.assertIn("daily", blocked["reason"])
        # The watermark may only advance to the last item recorded as decided.
        sweep_state(vault=self.v(), action="record", run_id=run2, source="email",
                    items=[{"id": "c4", "at": "2026-11-30T10:00:00Z"}])
        fin = sweep_state(vault=self.v(), action="finish", run_id=run2, watermarks={"email": "2026-11-30T10:00:00Z"},
                          health={"email": "ok"})
        self.assertEqual(fin["status"], "ok")
        self.assertEqual(sweep_state(vault=self.v(), action="status")["watermarks"]["email"], "2026-11-30T10:00:00+00:00")

    def test_intake_transcripts_go_to_meeting_workflow(self) -> None:
        long = "\n".join(f"Speaker {i % 3}: point number {i} about the plan" for i in range(200))
        out = sweep_state(vault=self.v(), action="triage", kind="intake",
                          items=[{"id": "a", "text": "Call Lee about the budget."}, {"id": "b", "text": long}])
        self.assertEqual([r["decision"] for r in out["results"]], ["note", "transcript"])

    def test_messages_provider_must_declare_scope_and_sweep_respects_it(self) -> None:
        provides = "provides:\n  messages:\n    tools:\n      - \"*__acme_read_channel\"\n"
        self.install("acme-chat", manifest("acme-chat", applies_to="  maintain: [sweep]\n", extra=provides,
                                           provider_tools="    - \"*__acme_read_channel\"\n"))
        bad = validate_extension(vault=self.v(), extension_id="acme-chat")
        self.assertTrue(any("scope" in e for e in bad.get("errors", [])), bad)
        self.install("acme-chat", manifest("acme-chat", applies_to="  maintain: [sweep]\n",
                                           extra=provides + "    scope:\n      - team-room\n",
                                           provider_tools="    - \"*__acme_read_channel\"\n"))
        out = sweep_state(vault=self.v(), action="triage", kind="chat", items=[
            {"id": "m1", "conversation": "team-room", "sender": "lee@example.com"},
            {"id": "m2", "conversation": "random", "sender": "lee@example.com"},
            {"id": "team-room", "name": "Team room"}])  # a conversation listing: its own id is the conversation
        self.assertEqual(out["results"][1]["decision"], "skip")
        self.assertIn("scope", out["results"][1]["reason"])
        self.assertNotEqual(out["results"][2]["decision"], "skip", out["results"][2])


class ProposalTests(CaptureBase):
    def test_capped_owner_only_and_promotion_needs_reply(self) -> None:
        self.settings("sweep:\n  caps:\n    per_item: 2\n    per_run: 3\n")
        run = sweep_state(vault=self.v(), action="start")["run_id"]
        one = proposals(vault=self.v(), action="stage", run_id=run, source_item="mail-1", items=[
            {"kind": "task", "title": "Send Lee the budget"}, {"kind": "task", "title": "Book review"},
            {"kind": "task", "title": "Third from same mail"}])
        self.assertEqual(len(one["staged"]), 2)
        self.assertIn("per-item", one["rejected"][0]["reason"])
        two = proposals(vault=self.v(), action="stage", run_id=run, source_item="mail-2", items=[
            {"kind": "discussion", "title": "Ask about hiring", "person": "Lee Example"},
            {"kind": "task", "title": "Over the run cap"}])
        self.assertEqual(len(two["staged"]), 1)
        self.assertIn("per-run", two["rejected"][0]["reason"])
        dup = proposals(vault=self.v(), action="stage", items=[{"kind": "task", "title": "send lee the budget"}])
        self.assertEqual(dup["rejected"][0]["reason"], "already proposed")
        listed = proposals(vault=self.v(), action="list")
        self.assertEqual(listed["count"], 3)
        self.assertEqual(listed["visibility"], "owner only")
        denied = proposals(vault=self.v(), action="resolve", ids=[one["staged"][0]], decision="promote")
        self.assertEqual(denied["status"], "error")
        ok = proposals(vault=self.v(), action="resolve", ids=[one["staged"][0]], decision="promote", approved=True)
        self.assertEqual(len(ok["items"]), 1)
        # Never indexed or written under shared folders.
        for folder in ("memory", "journal", "contexts"):
            for path in (self.vault / folder).rglob("*.md"):
                self.assertNotIn("Send Lee the budget", path.read_text())

    def test_tasks_provider_declares_supports_proposed(self) -> None:
        provides = "provides:\n  tasks:\n    tools:\n      - \"*__acme_list_tasks\"\n    supports_proposed: true\n"
        self.install("acme-tasks", manifest("acme-tasks", applies_to="  tasks: []\n", extra=provides))
        res = resolve_capability(vault=self.v(), capability="tasks")
        self.assertEqual(res["resolution"], "resolved", res)
        self.assertTrue(res.get("supports_proposed"))

    def test_sessions_capability_is_built_in(self) -> None:
        res = resolve_capability(vault=self.v(), capability="sessions")
        self.assertEqual(res["resolution"], "resolved")
        self.assertEqual(res["source"], "builtin")


class FreshnessTests(CaptureBase):
    def test_hundred_day_item_only_in_weekly_batch(self) -> None:
        today = date(2026, 12, 3)
        items = [{"id": "old", "last_activity": (today - timedelta(days=100)).isoformat()},
                 {"id": "new", "last_activity": (today - timedelta(days=2)).isoformat()},
                 {"id": "mid", "last_activity": (today - timedelta(days=45)).isoformat()}]
        daily = freshness(vault=self.v(), items=items, today=today.isoformat())
        self.assertEqual([r["id"] for r in daily["daily"]], ["new", "mid"], "fades with age; stale excluded")
        self.assertEqual(daily["held_for_weekly"], 1)
        weekly = freshness(vault=self.v(), items=items, mode="weekly", today=today.isoformat())
        self.assertEqual([r["id"] for r in weekly["still_relevant"]], ["old"])
        self.assertEqual(weekly["still_relevant"][0]["band"], "expired")

    def test_focus_area_freshness_from_activity(self) -> None:
        fa = self.vault / "memory" / "focus-areas"
        fa.mkdir(parents=True, exist_ok=True)
        (fa / "renewal.md").write_text("---\ntags: [tars/focus-area]\ntars-status: active\ntars-modified: 2026-08-01\n---\n\n## Summary\n\nx\n")
        out = freshness(vault=self.v(), scope="focus-areas", mode="weekly", today="2026-12-03")
        self.assertEqual(out["still_relevant"][0]["id"], "memory/focus-areas/renewal.md")

    def test_weekly_default_covers_focus_areas_and_open_tasks(self) -> None:
        fa = self.vault / "memory" / "focus-areas"
        fa.mkdir(parents=True, exist_ok=True)
        (fa / "renewal.md").write_text("---\ntags: [tars/focus-area]\ntars-status: active\ntars-modified: 2026-08-25\n---\n\nx\n")
        tasks = self.vault / "tasks"
        tasks.mkdir(parents=True, exist_ok=True)
        (tasks / "old.md").write_text("---\ntitle: Old\ntags: [tars/task]\ntars-status: open\ntars-created: 2026-08-25\n---\n")
        (tasks / "done.md").write_text("---\ntitle: Done\ntags: [tars/task]\ntars-status: done\ntars-created: 2026-08-25\n---\n")
        (tasks / "new.md").write_text("---\ntitle: New\ntags: [tars/task]\ntars-status: open\ntars-created: 2026-12-01\n---\n")
        out = freshness(vault=self.v(), mode="weekly", today="2026-12-03")
        self.assertEqual(sorted(r["id"] for r in out["still_relevant"]), ["memory/focus-areas/renewal.md", "tasks/old.md"])
        self.assertEqual([r["id"] for r in out["daily"]], ["tasks/new.md"])
        self.assertEqual(freshness(vault=self.v(), scope="nope")["status"], "error")


class LearningTests(CaptureBase):
    def test_understanding_check_puts_contradicted_beliefs_first(self) -> None:
        people = self.vault / "memory" / "people"
        people.mkdir(parents=True, exist_ok=True)
        for name, confirmed in (("lee-example", "2026-01-01"), ("sam-example", "2026-06-01")):
            (people / f"{name}.md").write_text(
                f"---\ntags: [tars/person]\ntars-last-confirmed: {confirmed}\n---\n\n## Summary\n\n{name} leads sales.\n")
        j = self.vault / "journal" / "2026-11"
        j.mkdir(parents=True, exist_ok=True)
        (j / "2026-11-20-meeting.md").write_text("---\ntags: [tars/meeting]\ntars-date: 2026-11-20\n---\n\n[[sam-example]] now leads support.\n")
        out = understanding_check(vault=self.v())
        self.assertLessEqual(len(out["beliefs"]), 5)
        self.assertEqual(out["beliefs"][0]["path"], "memory/people/sam-example.md")
        self.assertEqual(out["beliefs"][0]["newer_records"][0]["date"], "2026-11-20")

    def test_profile_needs_review(self) -> None:
        self.assertEqual(write_profile(vault=self.v(), kind="user-model", content="x")["status"], "error")
        ok = write_profile(vault=self.v(), kind="working-agreement", content="Silent: people facts.", approved=True)
        self.assertEqual(ok["path"], "_system/working-agreement.md")
        self.assertIn("Working agreement", (self.vault / ok["path"]).read_text())

    def test_initiative_status_is_retired(self) -> None:
        ini = self.vault / "memory" / "initiatives"
        ini.mkdir(parents=True, exist_ok=True)
        (ini / "alpha.md").write_text("---\ntags: [tars/initiative]\ntars-summary: Alpha\ntars-status: active\n"
                                      "tars-health: red\ntars-created: 2026-01-01\ntars-modified: 2026-01-01\n---\n\n## Summary\n\nAlpha.\n")
        plan = migrate_keys(vault=self.v())["plan"]
        self.assertEqual(plan["retired"].get("initiative.tars-status"), 1)
        self.assertFalse(plan["unmapped"])
        migrate_keys(vault=self.v(), apply=True, approved=True)
        text = (ini / "alpha.md").read_text()
        self.assertNotIn("tars-status", text)
        self.assertNotIn("tars-health", text)


class ScheduleTests(CaptureBase):
    def test_schedule_setting_is_the_single_source(self) -> None:
        self.settings("schedule:\n  sweep: \"0 8-18 * * 1-5\"\n  briefing-prepare: \"30 7 * * 1-5\"\n")
        plan = scheduled_jobs(vault=self.v())
        self.assertEqual({j["job"] for j in plan["register"]}, {"sweep", "briefing-prepare"})
        for job in plan["jobs"]:
            self.assertIn("tars:preflight", job["prompt"])
            self.assertIn("unattended", job["prompt"])
        scheduled_jobs(vault=self.v(), action="record", job="sweep", scheduler="acme-scheduler", id="j1")
        again = scheduled_jobs(vault=self.v())
        self.assertEqual([j["job"] for j in again["register"]], ["briefing-prepare"])
        self.assertFalse(again["update"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
