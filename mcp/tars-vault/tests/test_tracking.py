#!/usr/bin/env python3
"""4.2.0 board foundations: tracking without approval, handled, reasons, backups.

Every name, id and message is fictional.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_owner_queue import REPO, STORE, Base, _question  # noqa: E402

BACKUPS = "_system/backups/state"


def _task(title: str = "Send Robin the pricing summary", link: str = "mail://fictional-1", **extra) -> dict:
    return {"kind": "task", "title": title, "person": "Robin Example", "due": "2027-01-08", "source": "email",
            "source_link": link, "evidence": "Can you send me the pricing summary by Friday?",
            "yours": True, "involves": [], **extra}


class QueueCase(Base):
    def resolve(self, decision: str, *ids: str, **extra) -> dict:
        return self.ok("proposals", action="resolve", decision=decision, ids=list(ids), **extra)

    def rows(self, status: str = "all") -> list:
        return self.ok("proposals", action="list", status=status)["proposals"]


class Tracking(QueueCase):
    def test_clearly_yours_is_tracked_by_default(self) -> None:
        r = self.stage([_task()])
        self.assertEqual(len(r["tracked"]), 1, r)
        self.assertEqual(self.rows("tracked")[0]["status"], "tracked")
        self.assertEqual(self.rows("open"), [])
        self.assertEqual(self.ok("proposals", action="pending")["counts"]["total"], 0)

    def test_anything_less_than_clear_waits_for_a_yes(self) -> None:
        cases = {
            "not clearly yours": {"yours": "yes"},
            "involves money": {"involves": ["money"]},
            "not declared": {"involves": None},
            "no exact words": {"evidence": " "},
            "no source": {"source": "", "source_link": ""},
        }
        for n, (why, change) in enumerate(cases.items()):
            with self.subTest(why):
                r = self.stage([_task(f"Fictional errand number {n}", **change)])
                self.assertEqual(r["tracked"], [])
                self.assertIn(why, r["waiting"][0]["why"])

    def test_ask_setting_turns_tracking_off(self) -> None:
        self.ok("write_setting", key="tasks.tracking", value="ask")
        r = self.stage([_task()])
        self.assertEqual((r["tracked"], len(r["waiting"])), ([], 1))

    def test_a_tracked_item_is_not_staged_twice(self) -> None:
        self.stage([_task()])
        r = self.stage([_task(link="mail://fictional-2")])
        self.assertEqual(r["rejected"][0]["reason"], "already tracked")

    def test_discussion_points_and_questions_are_never_tracked(self) -> None:
        r = self.stage([{**_task(), "kind": "discussion"}, _question("Who owns the pricing review now?")])
        self.assertEqual(r["tracked"], [])
        self.assertEqual({i["status"] for i in self.rows()}, {"open"})

    def test_picked_up_and_notice_show_once_in_the_full_listing(self) -> None:
        self.stage([_task(), _question("Who owns the pricing review now?")])
        short = self.ok("proposals", action="pending", limit=3)
        self.assertEqual((short["counts"]["total"], short["counts"]["picked_up"]), (1, 1))
        full = self.ok("proposals", action="pending")
        self.assertIn("Picked up without asking (1)", full["markdown"])
        self.assertIn("ask before tracking", full["markdown"])
        self.assertEqual(full["picked_up"][0]["n"], 2)
        r = self.ok("proposals", action="resolve", decision="dismiss", numbers=[2], reason="not-mine")
        self.assertEqual(r["items"][0]["reason"], "not-mine")
        self.stage([_task("Book the fictional demo room")])
        later = self.ok("proposals", action="pending")
        self.assertEqual([p["title"] for p in later["picked_up"]], ["Book the fictional demo room"])
        self.assertEqual(later["notices"], [])

    def test_track_takes_an_open_task_and_promote_still_needs_a_yes(self) -> None:
        item = self.stage([_task(yours=False)])["staged"][0]
        self.resolve("track", item)
        self.assertEqual(self.rows("tracked")[0]["id"], item)
        self.assertEqual(self.call("proposals", action="resolve", decision="promote", ids=[item])["status"], "error")
        self.assertEqual(self.resolve("promote", item, approved=True)["items"][0]["status"], "promoted")

    def test_reconcile_and_duplicates_see_tracked_items(self) -> None:
        self.stage([_task(external_id="T-1"), _task("Send Robin a pricing summary draft")])
        self.assertEqual(self.ok("proposals", action="duplicates")["count"], 1)
        r = self.ok("proposals", action="reconcile", provider_items=[], provider_items_complete=True)
        self.assertEqual(r["counts"]["orphaned_now"], 1)


class Closing(QueueCase):
    def test_handled_closes_any_kind_and_takes_no_reason(self) -> None:
        ids = self.stage([_task(external_id="T-1"), _question("Who owns the pricing review now?")])["staged"]
        self.assertEqual(self.call("proposals", action="resolve", decision="handled", ids=ids,
                                   reason="not-mine")["status"], "error")
        r = self.resolve("handled", *ids)
        self.assertEqual({i["status"] for i in r["items"]}, {"handled"})
        self.assertIn("tasks provider", r["next"])
        self.assertEqual(self.rows("active"), [])

    def test_unknown_reason_is_refused(self) -> None:
        item = self.stage([_task()])["staged"][0]
        r = self.call("proposals", action="resolve", decision="dismiss", ids=[item], reason="meh")
        self.assertEqual(r["status"], "error")
        self.assertEqual(self.rows("tracked")[0]["id"], item)

    def test_closed_item_returns_only_when_a_new_source_asks(self) -> None:
        first = self.stage([_task()])["staged"][0]
        self.resolve("handled", first)
        self.assertIn("already handled", self.stage([_task()])["rejected"][0]["reason"])
        again = self.stage([_task(link="mail://fictional-9")])
        self.assertEqual(len(again["tracked"]), 1)
        self.assertNotEqual(again["staged"][0], first)
        self.assertEqual(self.rows("tracked")[0]["previously"]["status"], "handled")
        self.assertIn("you marked it handled", self.ok("proposals", action="pending")["markdown"])

    def test_dismissed_item_asked_again_waits_for_a_yes(self) -> None:
        self.resolve("dismiss", self.stage([_task()])["staged"][0], reason="not-worth-it")
        r = self.stage([_task(link="mail://fictional-9")])
        self.assertEqual((r["tracked"], r["waiting"][0]["why"]), ([], "you dismissed it before"))

    def test_skipped_question_does_not_come_back_from_the_same_source(self) -> None:
        self.resolve("skip", self.stage([_question("Who owns the pricing review now?")])["staged"][0])
        self.assertEqual(self.stage([_question("Who now owns the pricing review?")])["staged"], [])
        self.assertEqual(len(self.stage([_question("Who owns the pricing review now?", source_link="mail://f-7")])["staged"]), 1)

    def test_approved_task_does_not_come_back_from_the_same_source(self) -> None:
        self.resolve("promote", self.stage([_task()])["staged"][0], approved=True)
        self.assertEqual(self.stage([_task()])["staged"], [])
        self.assertEqual(len(self.stage([_task(link="mail://fictional-9")])["staged"]), 1)

    def test_closed_task_in_other_words_from_the_same_message(self) -> None:
        self.resolve("handled", self.stage([_task()])["staged"][0])
        other = _task("Please send Robin the pricing summary soon")
        r = self.stage([other])
        self.assertEqual((r["staged"], r["rejected"][0]["similar_to"]), ([], "Send Robin the pricing summary"))
        self.assertIn("distinct", r["rejected"][0]["reason"])
        self.assertEqual(len(self.stage([{**other, "distinct": True}])["staged"]), 1)

    def test_answer_without_a_source_is_kept_until_it_is_old(self) -> None:
        asked = _question("Is the fair in March?", source_link="")
        self.resolve("answer", self.stage([asked])["staged"][0], answer="yes")
        self.assertEqual(self.stage([asked])["staged"], [])
        path = self.vault / STORE
        data = json.loads(path.read_text())
        data["items"][0]["resolved_at"] = "2020-01-01T08:00:00+00:00"
        path.write_text(json.dumps(data))
        self.assertEqual(len(self.stage([asked])["staged"]), 1)

    def test_reopen_restores_what_it_was(self) -> None:
        item = self.stage([_task()])["staged"][0]
        self.resolve("dismiss", item, reason="wrong", note="misread")
        self.resolve("reopen", item)
        row = self.rows("tracked")[0]
        self.assertNotIn("reason", row)
        self.assertNotIn("resolved_at", row)

    def test_reopen_refuses_when_a_newer_entry_is_active(self) -> None:
        first = self.stage([_task()])["staged"][0]
        self.resolve("handled", first)
        self.stage([_task(link="mail://fictional-9")])
        r = self.resolve("reopen", first)
        self.assertEqual((r["items"], len(r["refused"])), ([], 1))

    def test_done_is_for_tasks(self) -> None:
        ids = self.stage([_task(), _question("Who owns the pricing review now?")])["staged"]
        r = self.resolve("done", *ids)
        self.assertEqual((len(r["items"]), len(r["refused"])), (1, 1))


class Backups(QueueCase):
    def damage(self, text: str) -> None:
        (self.vault / STORE).write_text(text)

    def test_damaged_queue_is_restored_and_reported(self) -> None:
        for n, bad in enumerate(['{"items": [', "", "[]", '{"items": null}', "{}"]):
            with self.subTest(bad):
                title = f"Fictional errand number {n}"
                self.stage([_task(title)])
                self.damage(bad)
                self.assertIn(title, [i["title"] for i in self.rows("tracked")])
                self.assertTrue(any(p.read_text() == bad for p in (self.vault / BACKUPS).glob("*.damaged-*")))
        shown = self.ok("proposals", action="pending")
        self.assertIn("restored it from the copy", shown["markdown"])
        self.assertEqual(self.ok("proposals", action="pending")["notices"], [])

    def test_missing_queue_is_restored(self) -> None:
        self.stage([_task()])
        (self.vault / STORE).unlink()
        self.assertEqual(len(self.rows("tracked")), 1)

    def test_older_copy_is_used_when_the_newest_is_damaged_too(self) -> None:
        self.stage([_task()])
        self.damage("x")
        (self.vault / BACKUPS / "proposals-latest.json").write_text("x")
        self.assertEqual(len(self.rows("tracked")), 1)

    def test_damage_with_no_copy_keeps_the_file_and_says_so(self) -> None:
        self.damage("not json")
        r = self.ok("proposals", action="pending")
        self.assertIn("no good copy exists", r["markdown"])
        self.assertEqual([p.read_text() for p in (self.vault / BACKUPS).glob("*.damaged-*")], ["not json"])

    def test_a_new_workspace_reports_nothing(self) -> None:
        r = self.ok("proposals", action="pending")
        self.assertEqual((r["notices"], r["counts"]["total"]), ([], 0))

    def test_daily_copies_are_pruned(self) -> None:
        folder = self.vault / BACKUPS
        folder.mkdir(parents=True)
        for day in range(1, 21):
            (folder / f"proposals-2026-01-{day:02d}.json").write_text('{"items": []}')
        self.stage([_task()])
        self.assertEqual(len(list(folder.glob("proposals-????-??-??.json"))), 14)

    def test_runs_at_the_same_time_lose_nothing(self) -> None:
        code = ("import sys; sys.path.insert(0, sys.argv[1]); from tars_vault.tools.proposals import proposals\n"
                "for n in range(8):\n"
                "    r = proposals(vault=sys.argv[2], action='stage', items=[{'kind': 'task', 'title': f'Errand {sys.argv[3]} {n}'}])\n"
                "    assert r['status'] == 'ok', r\n")
        src = str(REPO / "mcp" / "tars-vault" / "src")
        procs = [subprocess.Popen([sys.executable, "-c", code, src, self.v, name]) for name in "abcd"]
        self.assertEqual([p.wait() for p in procs], [0, 0, 0, 0])
        self.assertEqual(len(json.loads((self.vault / STORE).read_text())["items"]), 32)


if __name__ == "__main__":
    unittest.main()
