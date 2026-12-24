#!/usr/bin/env python3
"""4.2.0 day board: composing the page's documents, applying taps, refresh state.

Every name, id and message is fictional.
"""
from __future__ import annotations

import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_owner_queue import _question  # noqa: E402
from test_tracking import QueueCase, _task  # noqa: E402

from tars_vault.tools import board as board_mod  # noqa: E402

TODAY = date.today()


def _in(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


class BoardCase(QueueCase):
    n = 0

    def board(self, action: str, **args) -> dict:
        return self.ok("board", action=action, **args)

    def docs(self) -> dict:
        self.last = self.board("build")
        out = {}
        for name in board_mod.DOCS:
            path = self.vault / board_mod.OUT_REL / f"{name}.json"
            out[name] = json.loads(path.read_text())
        return out

    def tap(self, act: str, item: str = "", value: str = "", **extra) -> dict:
        BoardCase.n += 1
        t = {"id": f"tap-{BoardCase.n:04d}", "act": act, "item": item, "value": value, "at": f"2027-01-01T{BoardCase.n:05d}", **extra}
        r = self.board("apply", taps=[t])
        self.sent = t
        return r

    def note(self, rel: str, fm: dict, body: str = "") -> None:
        path = self.vault / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"{k}: {json.dumps(v)}" for k, v in fm.items()]
        path.write_text("---\n" + "\n".join(lines) + "\n---\n\n" + body)

    def task_note(self, slug: str = "2027-01-02-send-plan", **extra) -> str:
        rel = f"tasks/{slug}.md"
        self.note(rel, {"tags": ["tars/task"], "title": "Send the launch plan", "tars-status": "open", "tars-owner": "Test",
                        "tars-priority": "high", "tars-source": "meeting", "tars-created": _in(-3), "tars-due": _in(0), **extra})
        return rel

    def area(self, name: str = "Checkout redesign") -> str:
        rel = f"memory/focus-areas/{name.lower().replace(' ', '-')}.md"
        self.note(rel, {"tags": ["tars/focus-area"], "tars-summary": "Fewer abandoned carts", "tars-ownership": "owned",
                        "tars-status": "active", "tars-owner": "Test", "tars-created": _in(-9), "tars-modified": _in(-1)})
        return rel


class Build(BoardCase):
    def test_empty_workspace_gives_a_calm_board(self) -> None:
        d = self.docs()
        self.assertEqual(d["day"]["title"], "Nothing needs you right now.")
        self.assertEqual(d["items"]["byId"], {})
        self.assertEqual(d["meta"]["stage"], {"calendar": False, "mail": False, "schedule": False, "areas": False})
        self.assertEqual(d["meta"]["refresh"]["state"], "idle")

    def test_every_open_item_lands_somewhere(self) -> None:
        self.task_note()
        self.stage([_task("Reply to Robin", due=_in(-1)), _task("Book the venue", "mail://f-2", due=_in(3), person=""),
                    _task("Someday idea", "mail://f-3", due="", person=""), _task("Risky", "mail://f-4", involves=["money"]),
                    _task("Share the numbers", "mail://f-5", yours=False, owed_by="them", person="Sam Sample"),
                    {"kind": "discussion", "title": "Hiring plan", "person": "Robin Example"}, _question("Who owns pricing?")])
        d = self.docs()
        titles = lambda ids: {d["items"]["byId"][i]["title"] for i in ids}  # noqa: E731
        self.assertEqual(titles(d["day"]["first"]), {"Reply to Robin", "Send the launch plan"})
        self.assertIn("Book the venue", titles(d["day"]["later"]))
        self.assertIn("Risky", titles(d["day"]["later"]))
        self.assertEqual(titles(d["day"]["quick"]), {"Who owns pricing?"})
        self.assertEqual(titles(d["day"]["held"]), {"Someday idea", "Share the numbers"})
        people = {p["name"]: p for p in d["people"]["people"]}
        self.assertEqual(len(people["Robin Example"]["owe"]), 2)
        self.assertEqual(len(people["Robin Example"]["raise"]), 1)
        self.assertEqual(titles(i["id"] for i in people["Sam Sample"]["owed"]), {"Share the numbers"})
        self.assertEqual(d["day"]["title"], "Two things need you.")

    def test_what_is_promised_to_the_owner_is_tracked(self) -> None:
        r = self.stage([_task("Share the numbers", yours=False, owed_by="them"),
                        _task("No person named", "mail://f-9", yours=False, owed_by="them", person="")])
        self.assertEqual([t["title"] for t in r["tracked"]], ["Share the numbers"])

    def test_prepared_brief_enriches_the_queue_item(self) -> None:
        ident = self.stage([_task()])["staged"][0]
        self.board("prepare", items=[{"ref": ident, "title": "Robin waits for the pricing summary", "kind": "reply",
                                      "section": "first", "body": ["Robin asked twice."], "draft": "Hi Robin,\n\nHere it is.",
                                      "links": [{"label": "Mail", "url": "https://mail.example.com/1"},
                                                {"label": "Bad", "url": "javascript:alert(1)"}]}])
        d = self.docs()
        item = d["items"]["byId"][ident]
        self.assertEqual((item["kind"], item["draft"]), ("reply", "Hi Robin,\n\nHere it is."))
        self.assertEqual([x["url"] for x in item["links"]], ["https://mail.example.com/1"])
        self.assertEqual(d["day"]["first"], [ident])
        self.assertIn(["Their words", "Can you send me the pricing summary by Friday?"], item["facts"])

    def test_yesterdays_plan_is_not_shown_as_today(self) -> None:
        self.board("prepare", day={"date": _in(-1), "title": "Old headline", "events": [{"start": "9:30", "title": "Old"}]})
        d = self.docs()
        self.assertFalse(d["day"]["prepared"])
        self.assertEqual(d["day"]["events"], [])
        self.assertNotEqual(d["day"]["title"], "Old headline")

    def test_secrets_never_reach_the_page(self) -> None:
        self.board("prepare", items=[{"key": "k1", "title": "Card", "body": ["Pay with 4111 1111 1111 1111 today"]}])
        d = self.docs()
        self.assertNotIn("4111", json.dumps(d))
        self.assertIn(board_mod.REMOVED, json.dumps(d))
        self.assertGreater(self.last["removed_secrets"], 0)

    def test_only_changed_documents_are_returned_with_versions(self) -> None:
        first = self.board("build")
        self.assertEqual(len(first["files"]), 6)
        self.assertNotIn("ifVersion", first["files"][0])
        self.board("published", versions={f["path"]: 1 for f in first["files"]})
        self.stage([_question("Who owns pricing?")])
        second = {f["path"]: f for f in self.board("build")["files"]}
        self.assertIn("board/items", second)
        self.assertNotIn("board/work", second)
        self.assertEqual(second["board/items"]["ifVersion"], 1)

    def test_a_failed_write_is_offered_again(self) -> None:
        self.board("build")
        self.assertEqual(len(self.board("build")["files"]), 6)


class Taps(BoardCase):
    def test_handled_once_and_undo(self) -> None:
        ident = self.stage([_task()])["staged"][0]
        self.assertEqual(self.tap("handled", ident)["results"][0]["status"], "applied")
        self.assertEqual(self.rows("handled")[0]["id"], ident)
        self.assertEqual(self.board("apply", taps=[self.sent])["results"][0]["status"], "already")
        self.tap("undo", ident)
        self.assertEqual(self.rows("tracked")[0]["id"], ident)

    def test_reads_database_rows(self) -> None:
        ident = self.stage([_task()])["staged"][0]
        r = self.board("apply", taps=[{"id": "row-0001", "version": 1, "data": {"act": "drop", "item": ident, "value": "not-mine"}}])
        self.assertEqual(r["counts"], {"applied": 1})
        self.assertEqual(self.rows("dismissed")[0]["reason"], "not-mine")

    def test_answer_goes_to_the_owning_skill_until_settled(self) -> None:
        ident = self.stage([_question("Who owns pricing?")])["staged"][0]
        rev = self.docs()["items"]["byId"][ident]["rev"]
        r = self.tap("answer", ident, "Robin", rev=rev)
        self.assertEqual((r["routes"][0]["skill"], r["routes"][0]["answer"]), ("learn", "Robin"))
        self.assertEqual(len(self.board("status")["routes"]), 1)
        self.assertEqual(self.board("settle", ids=[self.sent["id"]])["open_routes"], 0)

    def test_choice_on_an_old_version_is_refused(self) -> None:
        self.board("prepare", items=[{"key": "clash", "kind": "clash", "title": "Two meetings at 11", "options": ["Go to A", "Go to B"]}])
        items = self.docs()["items"]["byId"]
        ident, rev = next((k, v["rev"]) for k, v in items.items())
        self.board("prepare", items=[{"key": "clash", "kind": "clash", "title": "Two meetings at 11", "options": ["Go to A", "Skip both"]}])
        r = self.tap("choose", ident, "Go to B", rev=rev)
        self.assertEqual(r["results"][0]["status"], "conflict")
        self.assertEqual(r["routes"], [])
        self.assertEqual(self.docs()["meta"]["results"][0]["item"], ident)

    def test_task_note_is_completed_and_reopened(self) -> None:
        rel = self.task_note()
        ident = next(iter(self.docs()["items"]["byId"]))
        self.assertEqual(self.tap("handled", ident)["results"][0]["status"], "applied")
        self.assertIn("tars-status: done", (self.vault / rel).read_text())
        self.assertEqual(self.docs()["items"]["byId"], {})
        self.tap("undo", ident)
        self.assertIn("tars-status: open", (self.vault / rel).read_text())
        self.assertIn(ident, self.docs()["items"]["byId"])

    def test_handled_run_item_stays_away_until_it_changes(self) -> None:
        item = {"key": "mail-7", "kind": "reply", "title": "Reply to Sam", "section": "first"}
        self.board("prepare", items=[item])
        ident = self.docs()["day"]["first"][0]
        self.tap("handled", ident)
        self.board("prepare", items=[item])
        self.assertEqual(self.docs()["day"]["first"], [])
        self.board("prepare", items=[{**item, "title": "Sam asked again"}])
        self.assertEqual(self.docs()["day"]["first"], [ident])

    def test_paste_lands_in_the_inbox_but_a_card_number_does_not(self) -> None:
        self.tap("paste", value="Notes from a fictional call")
        path = self.vault / "inbox" / "pending" / f"board-{self.sent['id']}.md"
        self.assertEqual(path.read_text(), "Notes from a fictional call\n")
        r = self.tap("paste", value="card 4111 1111 1111 1111")
        self.assertEqual(r["results"][0]["status"], "conflict")
        self.assertFalse((path.parent / f"board-{self.sent['id']}.md").exists())
        self.assertNotIn("4111", (self.vault / board_mod.STORE_REL).read_text())

    def test_hostile_ids_and_acts_are_ignored(self) -> None:
        r = self.board("apply", taps=[{"id": "../../x", "act": "paste", "value": "x"}, {"id": "good-id", "act": "rm"}, "junk"])
        self.assertEqual(r["counts"], {"unknown": 3})


class Areas(BoardCase):
    def test_status_move_and_suggestions(self) -> None:
        rel, ident = self.area(), self.stage([_task(area="Checkout redesign", due=_in(-2))])["staged"][0]
        self.board("prepare", work={"suggested": [{"key": "s1", "name": "Vendor review", "why": "Five items"},
                                                  {"key": "s2", "name": "Offsite", "why": "Two items"}]})
        d = self.docs()["work"]
        self.assertEqual((d["areas"][0]["items"], d["areas"][0]["sees"]), ([ident], ["One item past the date."]))
        self.assertEqual(d["promised"][0]["id"], ident)
        self.tap("area_status", rel, "at-risk")
        self.tap("area_skip", "s2", "too small")
        self.assertEqual(self.tap("area_take", "s1")["routes"][0]["skill"], "initiative")
        self.tap("move", ident, "none")
        d = self.docs()["work"]
        self.assertEqual((d["areas"][0]["status"], d["areas"][0]["items"], d["suggested"]), ("at-risk", [], []))
        self.assertEqual(self.tap("area_status", rel, "purple")["results"][0]["status"], "conflict")


    def test_areas_held_by_another_system(self) -> None:
        ident = self.stage([_task(area="Vendor review")])["staged"][0]
        self.board("prepare", work={"areas": [{"id": "focus-areas:7", "name": "Vendor review", "owner": "Sam Sample", "delegated": True}]})
        self.board("prepare", work={"suggested": []})  # a later run that did not read them keeps them
        area = self.docs()["work"]["areas"][0]
        self.assertEqual((area["id"], area["owner"], area["items"]), ("focus-areas:7", "Sam Sample", [ident]))
        self.assertEqual(self.tap("area_status", "focus-areas:7", "on-track")["results"][0]["status"], "applied")
        self.assertEqual(self.tap("area_drop", "focus-areas:7")["routes"][0]["ref"], "focus-areas:7")


class Refresh(BoardCase):
    def test_progress_done_and_partial(self) -> None:
        self.assertEqual(self.call("board", action="refresh", state="done")["status"], "error")
        self.board("refresh", state="start", request="req-1")
        r = self.board("refresh", state="step", step=3)
        self.assertEqual([f["path"] for f in r["files"]], ["board/meta"])
        meta = json.loads((self.vault / board_mod.OUT_REL / "meta.json").read_text())
        self.assertEqual((meta["refresh"]["state"], meta["refresh"]["step"], len(meta["steps"])), ("running", 3, 5))
        r = self.board("refresh", state="partial", note="Mail could not be read")
        self.assertEqual(r["refresh"]["note"], "Mail could not be read")
        self.assertIn("finished_at", r["refresh"])

    def test_connect_status_and_next_run(self) -> None:
        self.assertFalse(self.board("status")["connected"])
        self.board("connect", slug="fictional-slug", url="https://claude.ai/artifact/fictional", page_published=True)
        s = self.board("status")
        self.assertTrue(s["connected"])
        self.assertFalse(s["page_update"])
        self.assertTrue(Path(s["page_file"]).is_file())
        self.assertEqual(s["next_run"], "")
        self.ok("write_setting", key="schedule", value={"sweep": "15 7 * * *"})
        self.ok("scheduled_jobs", action="record", job="sweep", scheduler="fictional", id="1")
        self.assertRegex(self.board("status")["next_run"], r"T07:15")
        self.assertEqual(self.call("board", action="connect", url="http://x")["status"], "error")


if __name__ == "__main__":
    unittest.main()
