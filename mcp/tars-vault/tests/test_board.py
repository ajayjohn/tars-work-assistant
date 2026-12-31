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
        self.assertEqual(d["day"]["title"], "Three things need you.")
        self.assertEqual([(r["id"] in d["day"]["quick"], bool(r["why"])) for r in d["day"]["review"]], [(False, True), (False, True), (True, True)])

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
        self.assertEqual(len(first["files"]), 7)
        self.assertNotIn("ifVersion", first["files"][0])
        self.board("published", versions={f["path"]: 1 for f in first["files"]})
        self.stage([_question("Who owns pricing?")])
        second = {f["path"]: f for f in self.board("build")["files"]}
        self.assertIn("board/items", second)
        self.assertNotIn("board/work", second)
        self.assertEqual(second["board/items"]["ifVersion"], 1)

    def test_a_failed_write_is_offered_again(self) -> None:
        self.board("build")
        self.assertEqual(len(self.board("build")["files"]), 7)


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

    def test_handled_run_item_stays_away_until_asked_again(self) -> None:
        item = {"key": "mail-7", "kind": "reply", "title": "Reply to Sam", "section": "first"}
        self.board("prepare", items=[item])
        ident = self.docs()["day"]["first"][0]
        self.tap("handled", ident)
        for change in ({}, {"title": "Sam still waits"}, {"due": _in(1), "options": ["A", "B"]}):
            r = self.board("prepare", items=[{**item, **change}])
            self.assertEqual((r["skipped"][0]["key"], r["skipped"][0]["closed"]), ("mail-7", "handled"))
            self.assertEqual(self.docs()["day"]["first"], [])
        r = self.board("prepare", items=[{**item, "asked_again": True}])
        self.assertEqual(r["skipped"], [])
        self.assertEqual(self.docs()["day"]["first"], [ident])
        self.tap("handled", ident)
        self.board("prepare", items=[item])
        self.assertEqual(self.docs()["day"]["first"], [], "asked again once is not asked again for ever")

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


class ClosedStaysClosed(BoardCase):
    """4.2.1: what the owner taps outlives every rebuild and whatever the next run writes."""

    def prep(self, **extra) -> dict:
        return self.board("prepare", items=[{"title": "Detail", "kind": "reply", "section": "first", "body": ["The story"], **extra}])

    def shown(self) -> dict:
        return self.docs()["items"]["byId"]

    def by_title(self, title: str = "Detail") -> dict:
        return next((i for i in self.shown().values() if i["title"] == title), {})

    def test_enriched_queue_item_stays_closed(self) -> None:
        n = 0
        for act in ("handled", "done", "drop"):
            for key in ({}, {"key": "own-key"}):
                with self.subTest(act=act, key=key):
                    n += 1
                    ident = self.stage([_task(f"Errand number {n}{n}{n} for {act}", f"mail://f-{n}")])["staged"][0]
                    self.prep(ref=ident, **key)
                    self.assertEqual(self.shown()[ident]["title"], "Detail")
                    self.tap(act, ident)
                    self.assertEqual(self.shown(), {})
                    self.assertEqual(self.prep(ref=ident, **key)["skipped"][0]["title"], "Detail")
                    self.assertEqual(self.shown(), {})

    def test_enriched_item_closed_in_a_session_or_answered_or_approved(self) -> None:
        for n, (decision, item) in enumerate((("handled", _task()), ("promote", _task("Order the banner", "mail://f-8")),
                                              ("answer", _question("Is the fair in March?")))):
            with self.subTest(decision):
                ident = self.stage([item])["staged"][0]
                self.prep(ref=ident, key=f"k{n}")
                self.resolve(decision, ident, **({"approved": True} if decision == "promote" else {"answer": "yes"}
                                                 if decision == "answer" else {}))
                self.assertEqual(self.shown(), {})

    def test_enriched_task_note_stays_closed_and_its_own_status_decides(self) -> None:
        rel = self.task_note()
        self.prep(ref=rel, key="own-key")
        ident = self.by_title()["id"]
        self.tap("handled", ident)
        self.prep(ref=rel, key="own-key", title="Said otherwise")
        self.assertEqual(self.shown(), {})
        self.task_note()  # reopened by hand
        self.assertIn(ident, self.shown())

    def test_undo_brings_the_detail_back(self) -> None:
        ident = self.stage([_task()])["staged"][0]
        self.prep(ref=ident)
        self.tap("handled", ident)
        self.assertEqual(self.shown(), {})
        self.tap("undo", ident)
        self.assertEqual(self.shown()[ident]["body"], ["The story"])

    def test_free_standing_item_and_unknown_things(self) -> None:
        self.prep(key="free")
        self.assertEqual(self.by_title()["src"], "run")
        self.prep(key="lost", ref="0123456789ab", title="Its queue entry is gone")
        self.prep(key="gone", ref="tasks/2020-01-01-never.md", title="Its note is gone")
        self.assertEqual([i["title"] for i in self.shown().values()], ["Detail"])
        self.note("journal/2027-01/call.md", {"title": "Call"})
        self.prep(key="j", ref="journal/2027-01/call.md", title="About a journal note")
        self.assertTrue(self.by_title("About a journal note"))

    def test_item_held_elsewhere_stays_closed_under_any_key_or_wording(self) -> None:
        for ref in ("tasks:9", "focus-areas:4"):
            with self.subTest(ref):
                self.prep(ref=ref, key="a")
                self.prep(ref=ref, key="b")
                self.assertEqual(len(self.shown()), 1, "one thing, one item")
                self.tap("handled", self.by_title()["id"])
                self.prep(ref=ref, key="c", title="Said otherwise")
                self.assertEqual(self.shown(), {})
                self.prep(ref=ref, key="c", asked_again=True)
                self.assertTrue(self.by_title())
                self.board("prepare", remove=[ref])
                self.board("prepare", remove=["a", "b", "c"])

    def test_records_written_by_4_2_0_still_count(self) -> None:
        path = self.vault / board_mod.STORE_REL
        self.prep(ref="tasks:9", key="a")
        self.prep(key="free", title="Free")
        data = json.loads(path.read_text())
        data["closed"] = {board_mod._run_id("a"): {"act": "handled", "at": _in(0), "core": "old", "ref": "tasks:9"},
                          board_mod._run_id("free"): {"act": "handled", "at": _in(0), "core": "old", "ref": "free"}}
        path.write_text(json.dumps(data))
        self.prep(ref="tasks:9", key="b", title="Other words")
        self.assertEqual(self.shown(), {})

    def test_queue_entry_and_its_provider_task_are_one_thing(self) -> None:
        ident = self.stage([_task(external_id="9")])["staged"][0]
        self.prep(ref="tasks:9")
        self.assertEqual(list(self.shown()), [ident])
        self.tap("handled", ident)
        self.prep(ref="tasks:9")
        self.assertEqual(self.shown(), {})

    def test_asked_again_after_a_queue_entry_was_closed(self) -> None:
        ident = self.stage([_task()])["staged"][0]
        self.tap("handled", ident)
        path = self.vault / "_system" / "proposals.json"
        data = json.loads(path.read_text())
        data["items"][0]["resolved_at"] = "2020-01-01T08:00:00+00:00"
        path.write_text(json.dumps(data))
        self.prep(ref=ident)
        self.assertEqual(self.shown(), {})
        self.prep(ref=ident, asked_again=True)
        self.tap("handled", self.by_title()["id"])
        self.prep(ref=ident)
        self.assertEqual(self.shown(), {})

    def test_links_from_the_day_to_a_closed_item_are_empty(self) -> None:
        ident = self.stage([_task()])["staged"][0]
        self.prep(ref=ident, key="k")
        self.board("prepare", day={"date": _in(0), "title": "t", "moved": [{"title": "Moved", "item": "k"}],
                                   "events": [{"start": "11:00", "end": "12:00", "title": "Demo", "item": ident, "clash": True}],
                                   "ahead": [{"date": _in(2), "title": "Fair", "item": ident}]})
        day = self.docs()["day"]
        self.assertEqual((day["moved"][0]["item"], day["ahead"][0]["item"], day["events"][0]["clash"]), (ident, ident, True))
        self.tap("handled", ident)
        day = self.docs()["day"]
        self.assertEqual((day["moved"][0]["item"], day["ahead"][0]["item"], day["events"][0]["item"], day["events"][0]["clash"]),
                         ("", "", "", False))

    def test_a_new_key_for_the_same_thing(self) -> None:
        clash = {"kind": "clash", "title": "Demo and call both at 11"}
        self.prep(key="clash-a", **clash)
        self.board("prepare", day={"date": _in(0), "title": "t", "moved": [{"title": "Moved", "item": "clash-b"}]})
        r = self.prep(key="clash-b", **clash)
        self.assertEqual(r["reused"], {"clash-b": "clash-a"})
        d = self.docs()
        self.assertEqual([d["day"]["moved"][0]["item"]], list(d["items"]["byId"]))
        self.tap("handled", self.by_title(clash["title"])["id"])
        r = self.prep(key="clash-c", **clash)
        self.assertEqual((r["skipped"][0]["key"], self.shown()), ("clash-a", {}))
        self.assertEqual(self.prep(key=f"clash-{_in(1)}", **clash)["reused"], {f"clash-{_in(1)}": "clash-a"})

    def test_different_things_keep_their_own_keys(self) -> None:
        self.prep(key=f"clash-{_in(0)}", kind="clash", title="Two calls at 11")
        self.tap("handled", self.by_title("Two calls at 11")["id"])
        self.assertEqual(self.prep(key=f"clash-{_in(1)}", kind="clash", title="Two calls at 11")["reused"], {})
        self.prep(key="m1", kind="meeting", title="Weekly sync")
        self.assertEqual(self.prep(key="m2", kind="meeting", title="Weekly sync")["reused"], {})
        self.prep(key="r1", title="Reply", who="Sam Sample")
        self.assertEqual(self.prep(key="r2", title="Reply", who="Robin Example")["reused"], {})
        r = self.board("prepare", items=[{"key": "p", "title": "Same words"}, {"key": "q", "title": "Same words"}])
        self.assertEqual(r["reused"], {}, "two items in one call are two things")

    def test_a_tap_on_the_id_an_item_had_before_the_run(self) -> None:
        ident = self.stage([_task()])["staged"][0]
        self.prep(key="k")
        old = next(k for k, v in self.shown().items() if v["title"] == "Detail")
        self.prep(key="k", ref=ident)
        self.assertEqual(self.tap("handled", old)["results"][0]["status"], "applied")
        self.assertEqual(self.shown(), {})
        self.tap("undo", old)
        self.assertEqual(list(self.shown()), [ident])

    def test_two_long_note_paths_do_not_share_a_slot(self) -> None:
        refs = [self.task_note("2027-01-02-" + "a" * 90 + end) for end in ("-one", "-two")]
        self.board("prepare", items=[{"ref": r, "title": r[-6:-3]} for r in refs])
        self.assertEqual({i["title"] for i in self.shown().values()}, {"one", "two"})

    def test_remove_and_status_keys(self) -> None:
        self.prep(key="free")
        self.prep(key="other", title="Other")
        self.tap("handled", self.by_title("Other")["id"])
        s = self.board("status")
        self.assertEqual(([k["key"] for k in s["keys"]], [c["key"] for c in s["closed"]]), (["free"], ["other"]))
        self.assertEqual(self.board("prepare", remove=["free", "nothing"])["removed"], ["free"])
        self.assertEqual(self.shown(), {})


class ChoicesAndLater(BoardCase):
    def choose(self, ref: str) -> dict:
        self.board("prepare", items=[{"ref": ref, "title": "Pick one", "options": ["A", "B"]}])
        item = next(iter(self.docs()["items"]["byId"].values()))
        r = self.tap("choose", item["id"], "A", rev=item["rev"])
        self.assertEqual(r["routes"][-1]["skill"], "core")
        self.board("settle", ids=[self.sent["id"]])
        return item

    def test_a_choice_is_kept_and_the_work_stays_open(self) -> None:
        for ref in (self.stage([_task()])["staged"][0], None, "tasks:9"):
            with self.subTest(ref):
                ref = ref or self.task_note()
                item = self.choose(ref)
                self.board("prepare", items=[{"ref": ref, "title": "Pick one", "options": ["A", "C"]}])
                again = self.docs()["items"]["byId"][item["id"]]
                self.assertNotIn("options", again)
                self.assertEqual(again["facts"][0], ["You chose", "A"])
                self.board("prepare", items=[{"ref": ref, "title": "Pick one", "options": ["A", "C"], "asked_again": True}])
                self.assertEqual(len(self.docs()["items"]["byId"][item["id"]]["options"]), 2)
                self.tap("handled", item["id"])

    def test_undo_takes_a_choice_and_its_follow_up_back(self) -> None:
        ident = self.stage([_task()])["staged"][0]
        self.board("prepare", items=[{"ref": ident, "title": "Pick one", "options": ["A", "B"]}])
        self.tap("choose", ident, "A", rev=self.docs()["items"]["byId"][ident]["rev"])
        self.assertEqual(self.tap("undo", ident)["routes"], [])
        self.assertEqual(len(self.docs()["items"]["byId"][ident]["options"]), 2)

    def test_undo_takes_an_answer_and_its_follow_up_back(self) -> None:
        ident = self.stage([_question("Who owns pricing?")])["staged"][0]
        self.tap("answer", ident, "Robin", rev=self.docs()["items"]["byId"][ident]["rev"])
        self.assertEqual(self.tap("undo", ident)["routes"], [])
        self.assertEqual(self.docs()["day"]["quick"], [ident])

    def test_ask_me_later_waits_until_tomorrow(self) -> None:
        ident = self.stage([_question("Who owns pricing?")])["staged"][0]
        self.board("prepare", items=[{"key": "q", "kind": "question", "title": "Which room?", "section": "first"}])
        free = self.docs()["day"]["first"][0]
        self.tap("next", ident)
        self.tap("next", free)
        day = self.docs()["day"]
        self.assertEqual((day["quick"], day["first"], sorted(day["held"])), ([], [], sorted([ident, free])))
        path = self.vault / board_mod.STORE_REL
        path.write_text(path.read_text().replace(f'"{ident}": "{_in(1)}"', f'"{ident}": "{_in(0)}"'))
        self.assertEqual(self.docs()["day"]["quick"], [ident])
        data = json.loads(path.read_text())
        data["until"], data["later"] = {}, {ident: _in(0)}  # as 4.2 wrote it: the day of the tap
        path.write_text(json.dumps(data))
        self.assertEqual(self.docs()["day"]["quick"], [])


class FollowUps(BoardCase):
    def test_a_failed_follow_up_stays_and_is_named(self) -> None:
        ident = self.stage([_task(external_id="9")])["staged"][0]
        self.tap("handled", ident)
        route = self.sent["id"]
        self.assertEqual([(p["id"], p["state"]) for p in self.docs()["day"]["progress"]], [(route, "working")])
        r = self.board("settle", ids=[route], failed={route: "the task list could not be reached."})
        self.assertEqual((r["settled"], r["open_routes"]), (0, 1))
        row = self.docs()["day"]["progress"][0]
        self.assertEqual((row["state"], row["note"]), ("failed", "the task list could not be reached"))
        self.assertIn("pricing summary", row["title"])
        self.tap("retry", route)
        self.assertEqual(self.docs()["day"]["progress"][0]["state"], "working")
        self.assertEqual([r["id"] for r in self.board("status")["routes"]], [route], "a retry keeps the first tap's id")
        self.board("settle", ids=[route])
        self.assertEqual(self.docs()["day"]["progress"], [])

    def test_a_follow_up_nobody_finished_is_named_after_a_day(self) -> None:
        self.tap("tell", value="Call the printer")
        path = self.vault / board_mod.STORE_REL
        data = json.loads(path.read_text())
        data["routes"][0]["at"] = f"{_in(-2)}T08:00:00+00:00"
        path.write_text(json.dumps(data))
        self.assertIn("Call the printer", self.docs()["meta"]["notices"][0])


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

    def test_a_refused_suggestion_stays_refused_in_other_words(self) -> None:
        self.board("prepare", work={"suggested": [{"name": "Brake recall", "why": "w"}]})
        key = self.docs()["work"]["suggested"][0]["key"]
        self.tap("area_skip", key)
        again = {"name": "The brake recall", "why": "w"}
        self.assertEqual(self.board("prepare", work={"suggested": [again]})["skipped"][0]["closed"], "area_skip")
        self.assertEqual(self.docs()["work"]["suggested"], [])
        self.board("prepare", work={"suggested": [{**again, "asked_again": True}]})
        self.assertEqual(len(self.docs()["work"]["suggested"]), 1)

    def test_a_dropped_area_stays_away(self) -> None:
        listing = {"areas": [{"id": "focus-areas:7", "name": "Vendor review"}]}
        rel = self.area()
        self.board("prepare", work=listing)
        for ident in ("focus-areas:7", rel):
            self.tap("area_drop", ident)
        self.assertEqual(self.docs()["work"]["areas"], [])
        self.tap("undo", rel)
        self.assertEqual([a["id"] for a in self.docs()["work"]["areas"]], [rel])
        self.board("settle", ids=[r["id"] for r in self.board("status")["routes"]])
        self.board("prepare", work=listing)
        self.assertEqual([a["id"] for a in self.docs()["work"]["areas"]], [rel])
        self.board("prepare", work={"areas": []})   # the other system closed it
        self.board("prepare", work=listing)         # and later opened it again
        self.assertEqual(len(self.docs()["work"]["areas"]), 2)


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

    MAIL = {"mail": {"items": [{"id": "m1", "at": _in(0)}, {"id": "m2", "at": _in(0)}], "complete": True}}

    def finish(self, state: str = "done", **extra) -> dict:
        return self.board("refresh", state=state, **extra)

    def test_first_run_is_morning_then_light_and_a_quiet_one_stops_at_decide(self) -> None:
        run = self.board("begin", auto=True)
        self.assertEqual((run["started"], run["mode"], len(run["steps"])), (True, "morning", 5))
        self.assertTrue(run["sweep"]["started"])
        self.assertEqual(self.board("begin")["reason"], "running")
        first = self.board("decide", listings=self.MAIL)
        self.assertEqual((first["nothing_new"], first["new"]), (False, {"mail": ["m1", "m2"]}))
        self.ok("sweep_state", action="finish", run_id=run["sweep"]["run_id"])
        self.finish()
        run = self.board("begin")
        self.assertEqual((run["mode"], len(run["steps"])), ("light", 3))
        second = self.board("decide", listings=self.MAIL)
        self.assertTrue(second["nothing_new"])
        self.assertEqual((second["new"], second["changed"], second["partial"]), ({}, {}, []))
        self.finish()
        runs = json.loads((self.vault / board_mod.STORE_REL).read_text())["runs"]
        self.assertEqual([(r["mode"], r["auto"], r["state"]) for r in runs], [("morning", True, "done"), ("light", False, "done")])
        self.assertIsInstance(runs[0]["seconds"], int)

    def test_unread_failed_and_cut_off_listings_stay_new(self) -> None:
        self.board("begin", mode="light")
        self.board("decide", listings=self.MAIL)
        self.finish("failed", note="Stopped")
        self.board("begin", mode="light")
        cut = {"mail": {**self.MAIL["mail"], "complete": False}}
        r = self.board("decide", listings=cut)
        self.assertEqual((r["new"], r["partial"]), ({"mail": ["m1", "m2"]}, ["mail"]))
        self.finish("partial", carried={"mail": ["m2"]})
        self.board("begin", mode="light")
        self.assertEqual(self.board("decide", listings=self.MAIL)["new"], {"mail": ["m2"]})
        self.finish("partial")  # does not say what it left, so nothing counts as handled
        self.board("begin", mode="light")
        self.assertEqual(self.board("decide", listings=self.MAIL)["new"], {"mail": ["m2"]})

    def test_a_moved_or_cancelled_meeting_is_seen_and_a_past_one_is_not(self) -> None:
        rows = [{"id": "past", "at": _in(-1)}, {"id": "moved", "at": _in(2)}, {"id": "off", "at": _in(3)}]
        self.board("begin", mode="light")
        self.board("decide", listings={"calendar": {"items": rows, "complete": True, "whole": True}})
        self.finish()
        self.board("begin", mode="light")
        r = self.board("decide", listings={"calendar": {"items": [{"id": "moved", "at": _in(4)}], "complete": True, "whole": True}})
        self.assertEqual((r["new"], r["changed"], r["gone"]), ({}, {"calendar": ["moved"]}, {"calendar": ["off"]}))

    def test_automatic_runs_stop_at_the_limit_and_when_away_but_refresh_does_not(self) -> None:
        self.ok("write_setting", key="board.auto_runs_per_day", value=1)
        self.board("begin", auto=True, mode="taps")
        self.finish()
        stopped = self.board("begin", auto=True)
        self.assertEqual((stopped["started"], stopped["reason"]), (False, "daily_limit"))
        self.assertTrue(self.board("begin", mode="taps")["started"])
        self.finish()
        self.ok("write_setting", key="board.auto_runs_per_day", value=6)
        self.board("prepare", away=[{"start": _in(-1), "end": _in(1)}])
        self.assertEqual(self.board("begin", auto=True)["reason"], "away")
        self.assertTrue(self.board("begin")["started"])

    def test_same_evidence_keeps_the_text_except_in_a_rebuild(self) -> None:
        item = {"key": "reply-1", "kind": "reply", "title": "Answer Ilse", "body": ["First words"], "evidence": ["m1"]}
        self.board("prepare", items=[item, {"key": "other", "title": "Other", "evidence": ["m9"]}])
        before = self.docs()
        r = self.board("prepare", items=[{**item, "title": "Reply to Ilse", "body": ["New words"]}])
        self.assertEqual(r["unchanged"], ["reply-1"])
        after = self.docs()
        for name in ("day", "people", "work", "items"):
            self.assertEqual(before[name], after[name])
        self.board("prepare", items=[{**item, "body": ["Later words"], "evidence": ["m1", "m2"]}])
        self.assertIn("Later words", json.dumps(self.docs()["items"]))
        self.board("begin", mode="rebuild")
        self.board("prepare", items=[{**item, "body": ["Rebuilt"], "evidence": ["m1", "m2"]}])
        self.assertIn("Rebuilt", json.dumps(self.docs()["items"]))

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
