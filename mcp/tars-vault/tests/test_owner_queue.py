#!/usr/bin/env python3
"""4.1.0 owner queue: questions and confirmations in the proposals ledger.

Covers staging with context and de-duplication across runs, the queue's own
caps, the grouped and numbered pending listing, answering by number with a
route to the owning skill, aging (re-ask once, then close; only silent-tier
defaults apply), the queue check the answer skill makes, and the sessions
safety net and backfill for scheduled runs that left questions unstaged. Every name
and id is fictional.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "mcp" / "tars-vault" / "src"))

from tars_vault import server, state  # noqa: E402
from tars_vault.tools.scaffold_workspace import scaffold_workspace  # noqa: E402

STORE = "_system/proposals.json"


def _question(title: str, **extra) -> dict:
    return {"kind": "question", "title": title, "context": "Seen in a fictional status mail",
            "source": "email", "source_link": "mail://fictional-1",
            "on_answer": "Update the owner line of the project note",
            "options": ["Robin", "Sam"], "recommended": "Robin", "skill": "learn", **extra}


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

    def stage(self, items: list, run_id: str = "") -> dict:
        args = {"action": "stage", "items": items}
        if run_id:
            args["run_id"] = run_id
        return self.ok("proposals", **args)

    def backdate(self, item_id: str, days: float, field: str = "aging_from") -> None:
        path = self.vault / STORE
        data = json.loads(path.read_text())
        stamp = (datetime.now().astimezone() - timedelta(days=days)).isoformat(timespec="seconds")
        for item in data["items"]:
            if item["id"] == item_id:
                item[field] = stamp
                if field == "aging_from":
                    item["first_seen"] = stamp
        path.write_text(json.dumps(data))


class StageQueue(Base):
    def test_question_carries_context_and_needs_no_sweep_run(self) -> None:
        r = self.stage([_question("Who owns the pricing review now?")], run_id="briefing-prepare 2026-12-17")
        self.assertEqual(len(r["staged"]), 1)
        item = self.ok("proposals", action="list", kind="question")["proposals"][0]
        for key in ("context", "source_link", "on_answer", "options", "recommended", "run_id",
                    "first_seen", "last_seen", "seen_count", "skill", "default_tier"):
            self.assertIn(key, item)
        self.assertEqual(item["seen_count"], 1)
        self.assertEqual(item["default_tier"], "confirm")
        self.assertEqual(item["run_id"], "briefing-prepare 2026-12-17")

    def test_same_question_from_four_runs_is_one_item(self) -> None:
        wordings = ["Who owns the pricing review now?", "Who owns the pricing review now",
                    "who owns the pricing review now?", "Who now owns the pricing review?"]
        for n, title in enumerate(wordings):
            self.stage([_question(title)], run_id=f"sweep-{n}")
        rows = self.ok("proposals", action="list", kind="question")["proposals"]
        self.assertEqual(len(rows), 1, rows)
        self.assertEqual(rows[0]["seen_count"], 4)
        self.assertEqual(rows[0]["runs"], ["sweep-0", "sweep-1", "sweep-2", "sweep-3"])

    def test_long_context_is_kept_and_ends_between_words(self) -> None:
        asks = "Asks:\n1. **Robin**: send the plan\n2. **Sam**: " + "check the numbers " * 45
        self.stage([_question("Who sends the plan?", context=asks), _question("What is the budget?", context="word " * 900)])
        kept, cut = [i["context"] for i in json.loads((self.vault / STORE).read_text())["items"]]
        self.assertEqual(kept, asks.strip())
        self.assertTrue(cut.endswith("word…") and len(cut) <= 2000, cut[-20:])
        self.assertIn("\n     1. **Robin**", self.ok("proposals", action="pending")["markdown"])

    def test_context_cut_by_an_older_version_is_replaced_when_asked_again(self) -> None:
        self.stage([_question("Who sends the plan?", context="x" * 600)])
        self.stage([_question("Who sends the plan?", context="The whole story")])
        self.stage([_question("Who sends the plan?", context="Other words")])
        self.assertEqual([i["context"] for i in json.loads((self.vault / STORE).read_text())["items"]], ["The whole story"])

    def test_different_questions_stay_apart(self) -> None:
        self.stage([_question("Who owns the pricing review now?"),
                    _question("Is the vendor workshop still on for March?", source_link="mail://fictional-2")])
        self.assertEqual(self.ok("proposals", action="list")["count"], 2)

    def test_confirm_is_always_confirm_tier_with_default_options(self) -> None:
        self.stage([{"kind": "confirm", "title": "Morgan Example is now Director of Ops",
                     "context": "Forwarded org mail; the person note says Senior Manager",
                     "target": "memory/people/Morgan Example.md", "default_tier": "silent"}])
        item = self.ok("proposals", action="list", kind="confirm")["proposals"][0]
        self.assertEqual(item["default_tier"], "confirm")
        self.assertEqual(item["options"], ["yes", "no"])
        self.assertEqual(item["skill"], "learn")

    def test_queue_caps_are_separate_from_task_caps(self) -> None:
        self.ok("write_setting", key="queue.caps.per_run", value=2)
        self.ok("write_setting", key="sweep.caps.per_run", value=1)
        run = self.ok("sweep_state", action="start", mode="unattended", sources=["email"])["run_id"]
        r = self.stage([_question(f"Question number {w} about topic {w}", source_link=f"mail://q{w}")
                        for w in ("alpha", "bravo", "charlie")]
                       + [{"kind": "task", "title": "Send the fictional deck", "source": "email"}], run_id=run)
        self.assertEqual(len(r["staged"]), 3, r)  # two questions plus one task
        self.assertTrue(any("queue per-run cap" in x["reason"] for x in r["rejected"]), r)

    def test_open_cap(self) -> None:
        self.ok("write_setting", key="queue.caps.open", value=1)
        r = self.stage([_question("First fictional question here"),
                        _question("Second unrelated matter entirely", source_link="mail://x")])
        self.assertEqual(len(r["staged"]), 1)
        self.assertIn("queue full", r["rejected"][0]["reason"])

    def test_question_raised_again_after_an_answer_is_a_new_entry(self) -> None:
        first = self.stage([_question("Who owns the pricing review now?")])["staged"][0]
        self.ok("proposals", action="resolve", decision="answer", ids=[first], answer="Robin")
        r = self.stage([_question("Who owns the pricing review now?")])
        self.assertEqual(r["staged"], [], "the same mail does not ask twice")
        self.assertIn("Robin", r["rejected"][0]["reason"])
        again = self.stage([_question("Who owns the pricing review now?", source_link="mail://fictional-2")])["staged"]
        self.assertEqual(len(again), 1)
        self.assertNotEqual(again[0], first)
        self.stage([_question("Who owns the pricing review now?")])
        rows = self.ok("proposals", action="list", kind="question")["proposals"]
        self.assertEqual([r["seen_count"] for r in rows], [2])

    def test_task_staging_still_needs_a_sweep_run(self) -> None:
        r = self.call("proposals", action="stage", run_id="not-a-run",
                      items=[{"kind": "task", "title": "Send the fictional deck"}])
        self.assertEqual(r["status"], "error")


class PendingAndResolve(Base):
    def _fill(self) -> None:
        run = self.ok("sweep_state", action="start", mode="unattended", sources=["email"])["run_id"]
        self.stage([{"kind": "task", "title": "Send the fictional budget", "source": "email"},
                    {"kind": "discussion", "title": "Raise the offsite date", "person": "Sam Example",
                     "source": "email"}], run_id=run)
        self.stage([_question("Who owns the pricing review now?")])
        self.stage([{"kind": "confirm", "title": "Morgan Example is now Director of Ops",
                     "context": "Forwarded org mail", "target": "memory/people/Morgan Example.md"}])
        self.stage([_question("Is the vendor workshop still on for March?", source_link="mail://fictional-2",
                              options=["yes", "moved", "cancelled"], recommended="yes")])

    def test_grouped_numbered_oldest_first(self) -> None:
        self._fill()
        r = self.ok("proposals", action="pending")
        kinds = [g["kind"] for g in r["groups"]]
        self.assertEqual(kinds, ["question", "confirm", "task", "discussion"])
        flat = [row for g in r["groups"] for row in g["items"]]
        self.assertEqual([row["n"] for row in flat], [1, 2, 3, 4, 5])
        self.assertEqual(flat[0]["title"], "Who owns the pricing review now?")
        self.assertEqual(r["counts"]["total"], 5)
        self.assertEqual(r["counts"]["question"], 2)
        self.assertEqual(len(r["top"]), 3)
        self.assertIn("## Questions (2)", r["markdown"])
        self.assertIn("Options: Robin / Sam (recommended: Robin)", r["markdown"])
        self.assertIn("Source: mail://fictional-1", r["markdown"])
        self.assertEqual(r["visibility"], "owner only")

    def test_limit_keeps_counts_complete(self) -> None:
        self._fill()
        r = self.ok("proposals", action="pending", limit=3)
        self.assertEqual(sum(len(g["items"]) for g in r["groups"]), 3)
        self.assertEqual(r["counts"]["total"], 5)

    def test_one_reply_answers_by_number_and_routes(self) -> None:
        self._fill()
        self.ok("proposals", action="pending")
        r = self.ok("proposals", action="resolve", decision="answer",
                    answers={"1": "Robin", "2": "yes", "3": "moved to April"})
        self.assertEqual(len(r["items"]), 3, r)
        routes = {i["title"]: i["route"] for i in r["items"]}
        self.assertEqual(routes["Who owns the pricing review now?"]["skill"], "learn")
        self.assertEqual(routes["Who owns the pricing review now?"]["answer"], "Robin")
        self.assertEqual(routes["Morgan Example is now Director of Ops"]["target"], "memory/people/Morgan Example.md")
        self.assertIn("review gates", routes["Morgan Example is now Director of Ops"]["gate"])
        skipped = self.ok("proposals", action="resolve", decision="skip", numbers=[5])
        self.assertEqual(skipped["items"][0]["status"], "dismissed")
        left = self.ok("proposals", action="pending")
        self.assertEqual(left["counts"]["total"], 1)  # only the task remains
        self.assertEqual(left["counts"]["task"], 1)

    def test_answer_refused_for_tasks_and_promote_refused_for_questions(self) -> None:
        self._fill()
        self.ok("proposals", action="pending")
        r = self.ok("proposals", action="resolve", decision="answer", numbers=[4], answer="yes")
        self.assertEqual(r["items"], [])
        self.assertIn("only questions", r["refused"][0]["reason"])
        r = self.ok("proposals", action="resolve", decision="promote", approved=True, numbers=[1])
        self.assertIn("only tasks are promoted", r["refused"][0]["reason"])

    def test_unknown_number_is_reported(self) -> None:
        self._fill()
        self.ok("proposals", action="pending")
        r = self.ok("proposals", action="resolve", decision="skip", numbers=[1, 99])
        self.assertEqual(r["unknown_numbers"], [99])


class Aging(Base):
    def test_reask_once_then_close_without_applying(self) -> None:
        self.ok("write_setting", key="queue.stale_days", value=7)
        qid = self.stage([_question("Who owns the pricing review now?")])["staged"][0]
        self.backdate(qid, 8)
        first = self.ok("proposals", action="age")
        self.assertEqual([x["id"] for x in first["reask"]], [qid])
        self.assertEqual(first["closed"], [])
        again = self.ok("proposals", action="age")
        self.assertEqual(again["reask"], [])  # asked again only once
        listing = self.ok("proposals", action="pending")
        self.assertTrue(listing["groups"][0]["items"][0]["asked_again"])
        self.backdate(qid, 8, field="reasked_at")
        closed = self.ok("proposals", action="age")
        self.assertEqual(closed["closed"][0]["status"], "no-answer")
        self.assertEqual(closed["apply_default"], [])

    def test_silent_default_applies_after_no_answer(self) -> None:
        qid = self.stage([_question("Link the fictional offsite note to the planning note?",
                                    options=["link", "leave"], recommended="link",
                                    default_tier="silent", skill="maintain")])["staged"][0]
        self.backdate(qid, 40)
        self.ok("proposals", action="age")
        self.backdate(qid, 40, field="reasked_at")
        r = self.ok("proposals", action="age")
        self.assertEqual(r["closed"][0]["status"], "defaulted")
        self.assertEqual(r["apply_default"][0]["answer"], "link")
        self.assertEqual(r["apply_default"][0]["skill"], "maintain")

    def test_defer_restarts_the_clock(self) -> None:
        qid = self.stage([_question("Who owns the pricing review now?")])["staged"][0]
        self.backdate(qid, 40)
        self.ok("proposals", action="resolve", decision="defer", ids=[qid])
        self.assertEqual(self.ok("proposals", action="age")["reask"], [])


class SettingsAndLookup(Base):
    def test_queue_settings_have_defaults(self) -> None:
        r = self.ok("read_setting", key="queue")
        self.assertEqual(r["value"], {"stale_days": 30, "caps.per_run": 10, "caps.open": 50})

    def test_no_scheduled_review_job(self) -> None:
        self.ok("write_setting", key="schedule", value={"owner-review": "0 17 * * 1-5"})
        plan = self.ok("scheduled_jobs", action="plan")
        self.assertEqual(plan["jobs"], [])
        self.assertIn("unknown job", plan["problems"][0])
        self.assertEqual(self.call("proposals", action="review")["status"], "error")

    def test_scheduled_prompt_requires_staging(self) -> None:
        self.ok("write_setting", key="schedule", value={"sweep": "0 7 * * 1-5"})
        prompt = self.ok("scheduled_jobs", action="plan")["jobs"][0]["prompt"]
        self.assertIn("added to your queue", prompt)
        self.assertIn('proposals(action="stage"', prompt)

    def test_list_query_finds_unsettled_facts_about_a_subject(self) -> None:
        self.stage([_question("Who owns the pricing review now?"),
                    {"kind": "confirm", "title": "Morgan Example is now Director of Ops",
                     "context": "Forwarded org mail", "target": "memory/people/Morgan Example.md"}])
        hits = self.ok("proposals", action="list", query="morgan example")["proposals"]
        self.assertEqual([h["kind"] for h in hits], ["confirm"])
        self.assertEqual(self.ok("proposals", action="list", query="pricing")["count"], 1)
        self.assertEqual(self.ok("proposals", action="list", query="nobody here")["count"], 0)


class SessionsSafetyNet(Base):
    def _marker(self, sid: str, prompt: str, final: str, captured: bool, read: bool = False,
                days_ago: float = 0) -> None:
        transcript = self.tmp / f"{sid}.jsonl"
        lines = [
            {"type": "user", "message": {"role": "user", "content": prompt}, "timestamp": "2026-12-17T07:00:00Z"},
            {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "Working."}]}},
            {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": final}]}},
        ]
        transcript.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
        marker = self.vault / "inbox" / "sessions" / f"{sid}.json"
        marker.parent.mkdir(parents=True, exist_ok=True)
        stamp = (datetime.now().astimezone() - timedelta(days=days_ago)).isoformat(timespec="seconds")
        marker.write_text(json.dumps({"session_id": sid, "started_at": stamp, "ended_at": stamp,
                                      "captured_live": captured, "read_at": stamp if read else None,
                                      "transcript_path": str(transcript), "cwd": str(self.vault)}))

    def test_scheduled_run_with_unstaged_questions_is_returned(self) -> None:
        final = ("Status: partial.\n\n**Open questions**\n1. Is Robin still the pricing owner?\n"
                 "2. Merge the two offsite notes?\n\nHeld for confirmation:\n- Morgan is now Director\n")
        self._marker("sched-1", "# Scheduled run: sweep\n\nThis is an unattended TARS run.", final, True)
        self._marker("live-1", "process my notes", "Done. Open questions:\n- none", True)
        r = self.ok("session_digest", action="list")
        self.assertEqual([s["session_id"] for s in r["sessions"]], ["sched-1"])
        entry = r["sessions"][0]
        self.assertTrue(entry["scheduled"])
        self.assertEqual(entry["check"], "unstaged")
        self.assertEqual(entry["candidates"], ["Is Robin still the pricing owner?", "Merge the two offsite notes?",
                                               "Morgan is now Director"])
        self.assertEqual(entry["queue_line"], "")
        self.assertEqual(r["skipped"]["captured-live"], 1)

    def test_queue_line_is_detected(self) -> None:
        self._marker("sched-2", "# Scheduled run: lint\n\nThis is an unattended TARS run.",
                     "Status: complete. 2 added to your queue.", True)
        entry = self.ok("session_digest", action="list")["sessions"][0]
        self.assertEqual(entry["queue_line"], "2 added to your queue")
        self.assertEqual(entry["candidates"], [])

    def test_backfill_finds_already_digested_runs_once(self) -> None:
        final = "Status: complete.\n\nOpen questions:\n- Which note should the vendor call go to?\n"
        self._marker("old-sched", "# Scheduled run: sweep\n\nThis is an unattended TARS run.", final,
                     True, read=True, days_ago=3)
        self._marker("too-old", "# Scheduled run: sweep\n\nThis is an unattended TARS run.", final,
                     True, read=True, days_ago=45)
        self._marker("chat", "what is on today", "Nothing. Open questions:\n- none", True, read=True)
        r = self.ok("session_digest", action="unstaged")
        self.assertEqual([x["session_id"] for x in r["runs"]], ["old-sched"])
        self.assertEqual(r["runs"][0]["candidates"], ["Which note should the vendor call go to?"])
        self.ok("proposals", action="stage", run_id="old-sched", items=[
            {"kind": "question", "title": r["runs"][0]["candidates"][0], "source": "scheduled run"}])
        self.ok("session_digest", action="checked", session_ids=["old-sched"])
        again = self.ok("session_digest", action="unstaged")
        self.assertEqual(again["runs"], [])
        self.assertEqual(again["scanned"], 0)  # the chat marker was marked checked on the first scan
        self.assertEqual(len(self.ok("session_digest", action="unstaged", days=60)["runs"]), 1)

    def test_record_marks_a_run_checked(self) -> None:
        self._marker("sched-3", "# Scheduled run: lint\n\nThis is an unattended TARS run.",
                     "Open questions:\n- Prune the stale branch?", True)
        self.ok("session_digest", action="list")
        self.ok("session_digest", action="record", session_id="sched-3", outcome="digested")
        self.assertEqual(self.ok("session_digest", action="unstaged")["runs"], [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
