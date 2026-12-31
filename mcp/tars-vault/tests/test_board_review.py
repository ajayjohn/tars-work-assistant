#!/usr/bin/env python3
"""4.3.0 day board: the review, what changed, receipts, answers, history and preferences.

The last class walks through whole situations the way a host would: read the
page's documents, run, write back. Every name, id and message is fictional.
"""
from __future__ import annotations

import json
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_board import TODAY, BoardCase, _in  # noqa: E402
from test_owner_queue import _question  # noqa: E402
from test_tracking import _task  # noqa: E402

from tars_vault.tools import board as board_mod  # noqa: E402
from tars_vault.tools import board_review as review  # noqa: E402


def _now(minutes: int = 0) -> str:
    return (datetime.now().astimezone() + timedelta(minutes=minutes)).isoformat()


class Case(BoardCase):
    def item(self, title: str) -> dict:
        return next((i for i in self.docs()["items"]["byId"].values() if i["title"] == title), {})

    def store(self) -> dict:
        return json.loads((self.vault / board_mod.STORE_REL).read_text())

    def edit(self, change) -> None:
        data = self.store()
        change(data)
        (self.vault / board_mod.STORE_REL).write_text(json.dumps(data))

    def one(self, title: str = "Send the plan", **extra) -> str:
        return self.stage([_task(title, f"mail://{title}", **extra)])["staged"][0]


class Review(Case):
    def test_seven_at_most_questions_keep_a_place_and_nothing_is_lost(self) -> None:
        self.stage([_task(f"Errand number {n} {'abcdefghijkl'[n] * 5}", f"mail://f-{n}", due=_in(-1)) for n in range(9)])
        self.stage([_question("Who owns pricing?"), _question("Which hall is booked?")])
        day = self.docs()["day"]
        ids = [r["id"] for r in day["review"]]
        self.assertEqual(len(ids), 7)
        self.assertEqual(ids[-2:], day["quick"])
        shown = ids + day["later"] + day["held"]
        self.assertEqual(len(set(shown)), 11)
        self.assertEqual(len(shown), 11, "each item has one place")
        self.ok("write_setting", key="board.review_limit", value=5)
        self.assertEqual(len(self.docs()["day"]["review"]), 5)

    def test_one_matter_shows_once(self) -> None:
        self.board("prepare", items=[{"key": "a", "kind": "reply", "title": "Send Robin the price list", "who": "Robin Example", "section": "first"},
                                     {"key": "b", "kind": "task", "title": "Send Robin price list", "who": "Robin Example", "section": "first"}])
        day = self.docs()["day"]
        self.assertEqual((len(day["review"]), len(day["later"])), (1, 1))

    def test_a_wait_comes_up_only_when_late_or_blocking(self) -> None:
        late = self.one("Share the numbers", yours=False, owed_by="them", due=_in(-2))
        early = self.one("Share the photos", yours=False, owed_by="them", due=_in(5))
        day = self.docs()["day"]
        self.assertEqual([(r["id"], "is late" in r["why"]) for r in day["review"]], [(late, True)])
        self.assertEqual(day["held"], [early])
        self.board("prepare", items=[{"ref": early, "title": "Share the photos", "blocks": "the catalogue"},
                                     {"ref": late, "title": "Share the numbers", "next_check": _in(3)}])
        day = self.docs()["day"]
        self.assertEqual([r["why"].endswith("holds up the catalogue") for r in day["review"]], [True])
        self.assertEqual(day["held"], [late])

    def test_later_means_tomorrow_next_week_or_the_next_meeting(self) -> None:
        ident = self.one(due=_in(-1), person="Robin Example")
        self.board("prepare", people=[{"name": "Robin Example", "next": _in(5)}])
        monday = (TODAY + timedelta(days=7 - TODAY.weekday())).isoformat()
        for value, back in (("", _in(1)), ("tomorrow", _in(1)), ("week", monday), ("meeting", _in(4)), ("nonsense", _in(1))):
            with self.subTest(value):
                self.tap("next", ident, value)
                self.assertEqual(self.store()["until"][ident], back)
                self.assertEqual(self.docs()["day"]["review"], [])
        self.tap("undo", ident)
        self.assertEqual(len(self.docs()["day"]["review"]), 1)


class Changes(Case):
    def test_a_moved_date_is_news_other_words_are_not(self) -> None:
        self.board("prepare", items=[{"key": "k", "title": "Send the plan", "due": _in(1), "section": "first", "evidence": ["m1"]}])
        self.assertNotIn("changed", self.item("Send the plan"))
        self.board("prepare", items=[{"key": "k", "title": "Send them the plan", "due": _in(1), "body": ["More"], "evidence": ["m1", "m2"]}])
        self.assertNotIn("changed", self.item("Send them the plan"))
        self.board("prepare", items=[{"key": "k", "title": "Send them the plan", "due": _in(2), "evidence": ["m3"]}])
        self.assertEqual(self.item("Send them the plan")["changed"]["what"], [["due", _in(1), _in(2)]])
        before = self.docs()["items"]
        self.assertEqual(before, self.docs()["items"], "building again invents no change")

    def test_a_change_line_needs_evidence(self) -> None:
        self.board("prepare", items=[{"key": "k", "title": "Send the plan", "change": "Robin cut the budget"}])
        self.assertNotIn("change", self.item("Send the plan"))
        self.board("prepare", items=[{"key": "k", "title": "Send the plan", "change": "Robin cut the budget", "evidence": ["m1"]}])
        self.assertEqual(self.item("Send the plan")["changed"]["line"], "Robin cut the budget")

    def test_the_owners_own_change_is_not_news(self) -> None:
        ident = self.one(due=_in(1))
        self.docs()
        self.assertEqual(self.tap("due", ident, _in(9))["results"][0]["status"], "applied")
        item = self.item("Send the plan")
        self.assertEqual(item["due"], _in(9))
        self.assertNotIn("changed", item)

    def test_a_choice_made_before_the_date_moved_is_asked_again_an_old_mark_counts(self) -> None:
        raw = {"key": "k", "kind": "decision", "title": "Pick a hall", "options": ["A", "B"], "due": _in(3)}
        self.board("prepare", items=[raw])
        item = self.item("Pick a hall")
        self.board("prepare", items=[{**raw, "due": _in(1)}])
        self.assertEqual(self.tap("choose", item["id"], "A", rev=item["rev"])["results"][0]["status"], "conflict")
        self.assertEqual(self.docs()["day"]["progress"][0]["state"], "changed")
        old = board_mod._hash(["Pick a hall", ["A", "B"]])  # as 4.2 wrote it
        self.assertEqual(self.tap("choose", item["id"], "A", rev=old)["results"][0]["status"], "routed")


class Receipts(Case):
    def test_a_linked_task_is_done_only_when_its_system_says_so(self) -> None:
        ident = self.one(external_id="9")
        self.tap("handled", ident)
        tap = self.sent
        self.assertEqual(self.store()["receipts"][tap["id"]]["state"], "working")
        for _ in range(2):
            self.board("settle", failed={tap["id"]: "the task list did not answer"})
        self.assertEqual(self.docs()["day"]["progress"][0]["state"], "failed")
        self.tap("retry", tap["id"])
        self.assertEqual(self.board("apply", taps=[tap])["results"][0]["status"], "already")
        self.assertEqual(len(self.board("status")["routes"]), 1)
        self.board("settle", ids=[tap["id"]])
        self.assertEqual(self.store()["receipts"][tap["id"]]["state"], "done")
        self.assertEqual(self.tap("retry", tap["id"])["results"][0]["status"], "unknown")

    def test_a_date_on_a_linked_task_goes_to_its_system(self) -> None:
        ident = self.one(external_id="9", due=_in(1))
        route = self.tap("due", ident, _in(4))["routes"][0]
        self.assertEqual((route["skill"], route["decision"], route["due"], route["external_id"]), ("tasks", "due", _in(4), "9"))
        self.assertEqual(self.tap("due", ident, "soon")["results"][0]["status"], "conflict")
        rel = self.task_note()
        self.tap("due", self.item("Send the launch plan")["id"], _in(6))
        self.assertIn(f"tars-due: {_in(6)}", (self.vault / rel).read_text().replace('"', "").replace("'", ""))

    def test_a_batch_reports_each_item(self) -> None:
        a, b = self.one("Order the banner"), self.one("Call the printer")
        self.resolve("done", b)
        r = self.board("apply", taps=[{"id": f"tap-g{n}", "act": "handled", "item": i, "at": f"2027-01-01T0{n}", "group": "g1"}
                                      for n, i in enumerate((a, b))])
        self.assertEqual([x["status"] for x in r["results"]], ["applied", "unknown"])
        self.assertEqual([x["group"] for x in self.store()["receipts"].values()], ["g1", "g1"])
        self.tap("undo", a)
        self.assertTrue(self.item("Order the banner"))

    def test_an_undone_tap_is_not_in_progress(self) -> None:
        ident = self.one()
        self.board("prepare", items=[{"ref": ident, "title": "Pick one", "options": ["A", "B"]}])
        self.tap("choose", ident, "A", rev=self.docs()["items"]["byId"][ident]["rev"])
        self.assertEqual(len(self.docs()["day"]["progress"]), 1)
        self.tap("undo", ident)
        self.assertEqual(self.docs()["day"]["progress"], [])


class AskAndCorrect(Case):
    def test_an_answer_stays_on_the_item_and_in_the_history(self) -> None:
        ident = self.one()
        route = self.tap("ask", ident, "Who else has seen this?")["routes"][0]
        self.assertEqual((route["skill"], route["title"]), ("answer", "Send the plan"))
        self.board("settle", replies={route["id"]: {"text": "Robin and Sam. Based on mail only.", "links": ["https://mail.example.com/1", "javascript:x"],
                                                    "run_link": "https://claude.ai/chat/fictional"}})
        reply = self.docs()["items"]["byId"][ident]["replies"][0]
        self.assertEqual((reply["q"], reply["a"], len(reply["links"]), reply["run"]),
                         ("Who else has seen this?", "Robin and Sam. Based on mail only.", 1, "https://claude.ai/chat/fictional"))
        self.assertEqual(self.docs()["history"]["entries"][0]["line"], "Robin and Sam. Based on mail only.")
        for n in range(9):
            r = self.tap("ask", ident, f"Question {n}")["routes"][0]
            self.board("settle", replies={r["id"]: "x" * 9000})
        rows = self.docs()["items"]["byId"][ident]["replies"]
        self.assertEqual(len(rows), review.REPLIES_KEPT)
        self.assertLessEqual(max(len(r["a"]) for r in rows), review.REPLY_LIMIT + 20)

    def test_an_answer_without_an_item_is_shown_until_it_is_old(self) -> None:
        route = self.tap("tell", value="What did we agree with Robin?")["routes"][0]
        self.board("settle", replies={route["id"]: "To meet in March."})
        self.assertEqual(self.docs()["day"]["progress"][0]["reply"], "To meet in March.")
        self.edit(lambda d: d["receipts"][route["id"]].update(at=f"{_in(-3)}T08:00:00+00:00"))
        self.assertEqual(self.docs()["day"]["progress"], [])

    def test_follow_up_correction_note_and_check(self) -> None:
        ident = self.one(person="Robin Example")
        self.tap("add", ident, json.dumps({"title": "Book the small hall", "due": _in(6)}))
        added = self.item("Book the small hall")
        self.assertEqual((added["state"], added["due"], added["who"]["name"]), ("tracked", _in(6), "Robin Example"))
        self.assertEqual(self.tap("add", ident, "Book the small hall")["results"][0]["status"], "conflict")
        self.ok("write_setting", key="tasks.tracking", value="ask")
        self.tap("add", value="Water the plants")
        self.assertEqual(self.item("Water the plants")["state"], "tracked", "the owner's own words are the yes")
        self.assertEqual(self.tap("correct", ident, "Sam owns this now")["routes"][-1]["skill"], "learn")
        self.assertEqual(self.tap("check", ident)["routes"][-1]["skill"], "board")
        route = self.tap("note", "person:Robin Example", "We agreed on March")["routes"][-1]
        self.assertEqual((route["skill"], route["person"], route["title"]), ("meeting", "Robin Example", "With Robin Example"))
        self.assertEqual(self.tap("note", "gone", "x")["results"][0]["status"], "unknown")

    def test_no_new_tap_carries_a_card_number(self) -> None:
        ident = self.one()
        for act in ("ask", "add", "correct", "note", "answer"):
            with self.subTest(act):
                self.assertEqual(self.tap(act, ident, "it is 4111 1111 1111 1111")["results"][0]["status"], "conflict")
        self.board("result", kind="create", title="Paper", line="Card 4111 1111 1111 1111")
        self.assertNotIn("4111", json.dumps(self.docs()))
        self.assertNotIn("4111", json.dumps(self.store()["receipts"]))

    def test_old_against_new(self) -> None:
        self.stage([{"kind": "confirm", "title": "Sam owns pricing", "target": "memory/people/sam.md", "old": "Robin owns pricing", "new": "Sam owns pricing",
                     "old_at": _in(-40), "new_at": _in(-1), "old_source": "project note", "new_source": "status mail"}])
        day = self.docs()
        item = self.item("Sam owns pricing")
        self.assertEqual((item["old"], item["was_at"], item["new_source"]), ("Robin owns pricing", _in(-40), "status mail"))
        self.assertEqual(day["day"]["review"][0]["why"], "Two sources disagree")
        route = self.tap("correct", item["id"], "Sam, but only from March")["routes"][0]
        self.assertEqual((route["skill"], route["answer"]), ("learn", "Sam, but only from March"))


class HistoryAndPreferences(Case):
    def test_results_are_kept_and_the_document_stays_small(self) -> None:
        self.board("result", kind="meeting", title="Weekly sync", line="Three decisions", person="Robin Example", run_link="https://claude.ai/chat/x")
        self.assertEqual(self.call("board", action="result", kind="other", title="x")["status"], "error")
        self.resolve("handled", self.one())
        kinds = {e["type"] for e in self.docs()["history"]["entries"]}
        self.assertEqual(kinds, {"meeting", "closed"})
        self.edit(lambda d: d.update(history=[{"at": _now(), "type": "create", "title": f"R{n}", "line": "y" * 1400} for n in range(400)]))
        doc = self.docs()["history"]
        self.assertTrue(doc["more"])
        self.assertLess(len(json.dumps(doc)), review.HISTORY_CHARS + 1000)

    def test_only_listed_settings_and_choices(self) -> None:
        self.assertEqual(self.tap("set", "questions.per_day", "1")["results"][0]["status"], "applied")
        self.assertEqual(self.ok("read_setting", key="questions.per_day")["value"], 1)
        pref = next(p for p in self.docs()["tars"]["prefs"] if p["key"] == "questions.per_day")
        self.assertEqual(pref["value"], 1)
        for key, value in (("user.name", '"X"'), ("mail.read_budget.per_day", "999"), ("questions.per_day", "50"), ("questions.per_day", "true")):
            self.assertEqual(self.tap("set", key, value)["results"][0]["status"], "conflict", key)
        self.assertEqual(self.ok("read_setting", key="questions.per_day")["value"], 1)

    def test_what_tars_learned_can_be_corrected_and_forgotten(self) -> None:
        self.assertEqual(self.docs()["tars"]["learned"], [])
        self.ok("write_profile", kind="user-model", content="## Rhythm\n- Prefers short mornings\n- Likes tables", approved=True)
        rows = self.docs()["tars"]["learned"]
        self.assertEqual([r["text"] for r in rows], ["Prefers short mornings", "Likes tables"])
        route = self.tap("forget", rows[1]["id"])["routes"][-1]
        self.assertEqual((route["skill"], route["remembered"], route["ref"]), ("learn", "Likes tables", "_system/user-model.md"))
        self.assertEqual(len(self.docs()["tars"]["learned"]), 1)
        self.assertEqual(self.tap("correct", rows[0]["id"], "Long mornings")["routes"][-1]["skill"], "learn")

    def test_a_failed_read_does_not_hide_the_last_good_one(self) -> None:
        self.board("begin", mode="light")
        self.board("decide", listings={"mail": {"items": [], "complete": True}})
        good = self.store()["sources"]["mail"]["ok_at"]
        self.board("refresh", state="partial", note="Mail could not be read", sources_failed={"Mail": "It did not answer"}, carried={})
        self.docs()
        row = next(r for r in json.loads((self.vault / board_mod.OUT_REL / "meta.json").read_text())["sources"] if r["name"] == "Mail")
        self.assertEqual((row["state"], row["ok_at"], row["note"]), ("missing", good, "It did not answer"))

    def test_background_only_for_people_on_the_board_and_never_from_flagged_notes(self) -> None:
        for name, flagged in (("Robin Example", False), ("Sam Sample", True), ("Kim Unseen", False)):
            self.note(f"memory/people/{name.lower().replace(' ', '-')}.md", {
                "tags": ["tars/person"], "tars-summary": f"About {name}", "tars-staleness": "seasonal", "tars-created": _in(-9),
                "tars-modified": _in(-3), "tars-has-flagged-content": flagged})
        self.one(person="Robin Example")
        self.one("Ask Sam", person="Sam Sample")
        docs = self.docs()
        self.assertEqual({p["name"]: p.get("about") for p in docs["people"]["people"]},
                         {"Robin Example": {"text": "About Robin Example", "at": _in(-3)}, "Sam Sample": None})
        self.assertNotIn("Kim Unseen", json.dumps(docs))

    def test_area_lines_say_who_says_so(self) -> None:
        rel = self.area()
        self.board("prepare", work={"plan": {rel: {"next": {"text": "Pilot starts", "date": _in(9), "from": "tasks"},
                                                   "blockers": [{"text": "No test shop", "from": "someone"}], "decisions": []}}})
        area = self.docs()["work"]["areas"][0]
        self.assertEqual((area["next"], area["blockers"]), ([{"text": "Pilot starts", "from": "tasks", "date": _in(9)}], [{"text": "No test shop", "from": "tars"}]))


class ContextQuestions(Case):
    def gap(self, title: str = "Did anything come of the call with Robin?", **extra) -> dict:
        return {"kind": "question", "gap": "meeting_no_notes", "title": title, "subject": title, "context": "It ended at 11:00. I see no notes.",
                "assume": "Nothing needs keeping", "source": "calendar", "on_answer": "Keep a note", **extra}

    def test_they_wait_for_the_evening_card_and_count_in_the_limit(self) -> None:
        self.stage([self.gap(), self.gap("Did anything come of the walk with Sam?")])
        self.stage([_task(f"Errand number {n} {'abcdefghijkl'[n] * 5}", f"mail://f-{n}", due=_in(-1)) for n in range(9)])
        day = self.docs()["day"]
        self.assertEqual((len(day["evening"]["ids"]), day["evening"]["at"], len(day["review"])), (2, "16:00", 5))
        item = self.docs()["items"]["byId"][day["evening"]["ids"][0]]
        self.assertEqual((item["assume"], [o["label"] for o in item["options"]]),
                         ("Nothing needs keeping", ["Nothing to add", "It's handled", "Still open"]))

    def test_less_of_this_kind_and_back(self) -> None:
        self.stage([self.gap()])
        self.tap("less", self.docs()["day"]["evening"]["ids"][0])
        docs = self.docs()
        self.assertEqual((docs["day"]["evening"]["ids"], [a["label"] for a in docs["tars"]["asks"]]), ([], ["Meetings without notes"]))
        self.tap("ask_more", "meeting_no_notes")
        self.assertEqual(self.docs()["tars"]["asks"], [])

    def test_a_note_worth_knowing_can_be_put_away(self) -> None:
        r = self.ok("proposals", action="insights", items=[{"title": "The hall closes before the fair ends", "next": "Ask Sam to extend the booking",
                    "evidence": [{"text": "Fair ends 18:00", "source": "calendar"}, {"text": "Hall closes 17:00", "source": "mail", "link": "https://mail.example.com/3"}]}])
        self.assertEqual(r["rejected"], [])
        note = self.docs()["day"]["insights"][0]
        self.assertEqual((len(note["evidence"]), note["next"]), (2, "Ask Sam to extend the booking"))
        self.tap("hush", note["id"])
        self.assertEqual(self.docs()["day"]["insights"], [])


class Host:
    """Stands in for Claude: keeps the page's documents and runs the board as the skill describes."""

    def __init__(self, case: Case) -> None:
        self.case, self.page, self.version, self.writes = case, {}, {}, []
        case.board("connect", slug="fictional", url="https://claude.ai/artifact/fictional", page_published=True)

    def write(self, files: list[dict]) -> None:
        for f in files:
            assert f.get("ifVersion") == self.version.get(f["path"]), f["path"]
            self.page[f["path"]] = json.loads(Path(f["file_path"]).read_text())
            self.version[f["path"]] = self.version.get(f["path"], 0) + 1
            self.writes.append(f["path"])
        if files:
            self.case.board("published", versions={f["path"]: self.version[f["path"]] for f in files})

    def tap(self, act: str, item: str = "", value: str = "", **extra) -> str:
        Host.n = getattr(Host, "n", 0) + 1
        ident = f"host-{Host.n:04d}"
        rev = (self.page.get("board/items", {}).get("byId", {}).get(item) or {}).get("rev", "")
        self.page[f"taps/{ident}"] = {"id": ident, "act": act, "item": item, "value": value, "at": _now(Host.n), "rev": rev, **extra}
        return ident

    def run(self, listings: dict | None = None, prepare: dict | None = None, settle: dict | None = None, state: str = "done", **begin) -> dict:
        """One run. ``started`` and ``decided`` say how far it went."""
        run = self.case.board("begin", **begin)
        if not run["started"]:
            return run
        self.write(run["files"])
        taps = [v for k, v in self.page.items() if k.startswith("taps/")]
        applied = self.case.board("apply", taps=taps) if taps else {"results": []}
        out = {**run, "applied": applied}
        if listings is not None:
            out["decided"] = self.case.board("decide", listings=listings)
            if out["decided"]["nothing_new"] and not taps:
                self.write(self.case.board("refresh", state="partial" if out["decided"]["partial"] else state, carried={})["files"])
                return self.end(out)
        if prepare:
            self.case.board("prepare", **prepare)
        if settle:
            self.case.board("settle", **settle)
        self.case.board("refresh", state=state, carried={})
        self.write(self.case.board("build")["files"])
        for t in taps:
            del self.page[f"taps/{t['id']}"]
        return self.end(out)

    def end(self, out: dict) -> dict:
        if out.get("sweep", {}).get("run_id"):
            self.case.ok("sweep_state", action="finish", run_id=out["sweep"]["run_id"])
        return out

    @property
    def day(self) -> dict:
        return self.page["board/day"]


class OrdinaryDays(Case):
    """Seven situations from first look to final state."""

    MAIL = {"mail": {"items": [{"id": "m1", "at": _in(0)}], "complete": True}, "chat": {"items": [], "complete": True}}
    ITEM = {"key": "hall", "kind": "decision", "title": "Pick a hall for the fair", "section": "first", "options": ["North", "South"],
            "due": _in(2), "evidence": ["m1"], "body": ["The organiser needs an answer."]}

    def test_1_morning_check_with_a_source_gap(self) -> None:
        host = Host(self)
        cut = {**self.MAIL, "chat": {"items": [], "complete": False}}
        host.run(cut, {"items": [self.ITEM], "day": {"date": _in(0), "title": "One decision.", "sources": [
            {"name": "Mail", "state": "ok"}, {"name": "Chat", "state": "partial", "note": "one channel could not be read"}]}}, state="partial")
        self.assertEqual([r["why"] for r in host.day["review"]], [f"Due {review.short(TODAY + timedelta(days=2))}"])
        self.assertEqual([s["state"] for s in host.day["sources"]], ["ok", "partial"])
        before, host.writes = {k: json.dumps(v) for k, v in host.page.items() if k != "board/meta"}, []
        again = host.run(cut)
        self.assertEqual((again["mode"], again["decided"]["nothing_new"], again["decided"]["partial"]), ("light", True, ["chat"]))
        self.assertEqual(set(host.writes), {"board/meta"}, "a quiet refresh touches nothing but the time")
        self.assertEqual(before, {k: json.dumps(v) for k, v in host.page.items() if k != "board/meta"})

    def test_2_review_across_devices(self) -> None:
        host = Host(self)
        first = self.stage([_question("Who owns pricing?"), _question("Which hall is booked?")])["staged"]
        host.run(self.MAIL, {"items": [self.ITEM]})
        hall = next(r["id"] for r in host.day["review"] if r["id"] not in first)
        host.tap("answer", first[0], "Robin")
        host.tap("choose", hall, "North")
        self.board("prepare", items=[{**self.ITEM, "options": ["South", "East"], "evidence": ["m1", "m2"]}])
        out = host.run(mode="taps")
        self.assertEqual([r["status"] for r in out["applied"]["results"]], ["applied", "conflict"])
        self.assertEqual(self.rows("answered")[0]["answer"], "Robin")
        self.assertEqual({r["id"] for r in host.day["review"]}, {first[1], hall})
        self.assertIn(("changed", hall), {(p["state"], p["item"]) for p in host.day["progress"]})

    def test_3_linked_task_while_its_system_is_down(self) -> None:
        host, ident = Host(self), self.one(external_id="9", due=_in(0))
        host.run(self.MAIL)
        tap = host.tap("handled", ident)
        host.run(mode="taps", settle={"failed": {tap: "the task list did not answer"}})
        self.assertEqual([(p["id"], p["state"]) for p in host.day["progress"]], [(tap, "failed")])
        host.tap("retry", tap)
        out = host.run(mode="taps", settle={"ids": [tap]})
        self.assertEqual([r["id"] for r in out["applied"]["routes"]], [tap])
        self.assertEqual((host.day["progress"], host.day["review"], host.page["board/people"]["people"]), ([], [], []))

    def test_4_a_decision_worked_out_on_the_board(self) -> None:
        host = Host(self)
        host.run(self.MAIL, {"items": [{**self.ITEM, "draft": "Hello, we take North.", "draft_kind": "email"}]})
        hall = host.day["review"][0]["id"]
        host.page[f"drafts/{hall}"] = {"text": "Hi, North please."}
        ask, fix = host.tap("ask", hall, "What does North cost?"), host.tap("correct", hall, "Sam signs, not Robin")
        out = host.run(mode="taps", settle={"replies": {ask: {"text": "I see no price in mail."}}, "ids": [fix]})
        self.assertEqual([r["skill"] for r in out["applied"]["routes"]], ["answer", "learn"])
        item = host.page["board/items"]["byId"][hall]
        self.assertEqual((item["replies"][0]["a"], item["draft"]), ("I see no price in mail.", "Hello, we take North."))
        self.assertEqual(host.page[f"drafts/{hall}"]["text"], "Hi, North please.", "a run never touches the owner's wording")
        self.assertEqual(host.page["board/history"]["entries"][0]["q"], "What does North cost?")

    def test_5_a_moved_meeting_and_what_follows(self) -> None:
        host, point = Host(self), self.stage([{"kind": "discussion", "title": "Hiring plan", "person": "Robin Example"}])["staged"][0]
        meeting = {"key": "one-robin", "kind": "meeting", "title": "1:1 with Robin", "who": "Robin Example", "time": "10:00", "event": "ev-1",
                   "purpose": "Agree the budget", "last_agreed": "Robin sends the numbers", "talk": ["Budget"], "evidence": ["ev-1"]}
        day = {"date": _in(0), "title": "A 1:1.", "events": [{"start": "10:00", "end": "10:30", "title": "1:1", "item": "one-robin"}]}
        host.run(self.MAIL, {"items": [meeting], "day": day})
        host.run({**self.MAIL, "calendar": {"items": [{"id": "ev-1", "at": _in(0), "state": "14:00"}], "complete": True, "whole": True}},
                 {"items": [{**meeting, "time": "14:00", "moved_from": "10:00", "evidence": ["ev-1", "14:00"]}], "day": day}, mode="light")
        shown = host.page["board/items"]["byId"][host.day["meetings"][0]]
        self.assertEqual((shown["moved_from"], shown["changed"]["what"]), ("10:00", [["time", "10:00", "14:00"]]))
        host.tap("discussed", point)
        note = host.tap("note", shown["id"], "Robin sends the numbers on Friday")
        out = host.run(mode="taps", settle={"replies": {note: "Kept. One promise from Robin added."}})
        route = out["applied"]["routes"][0]
        self.assertEqual((route["skill"], route["event"]), ("meeting", "ev-1"))
        self.assertEqual(self.rows("discussed")[0]["id"], point)

    def test_6_back_after_time_away(self) -> None:
        host, rel = Host(self), self.area()
        done = self.one("Order the banner", area="Checkout redesign")
        host.run(self.MAIL, {"items": [self.ITEM]})
        self.board("prepare", away=[{"start": _in(-1), "end": _in(1)}])
        self.assertEqual(self.board("begin", auto=True)["reason"], "away")
        self.resolve("handled", done)
        self.board("result", kind="briefing", title="Weekly plan", line="Two deadlines", run_link="https://claude.ai/chat/w")
        self.board("prepare", work={"sees": {rel: ["The pilot started."]}}, away=[])
        host.run({**self.MAIL, "mail": {"items": [{"id": "m2", "at": _in(0)}], "complete": True}},
                 {"items": [{**self.ITEM, "due": _in(1), "evidence": ["m2"]}]})
        self.assertEqual({e["title"] for e in host.page["board/history"]["entries"]}, {"Order the banner", "Weekly plan"})
        self.assertNotIn(done, json.dumps(host.day))
        hall = host.day["review"][0]["id"]
        self.assertEqual(host.page["board/items"]["byId"][hall]["changed"]["what"], [["due", _in(2), _in(1)]])
        self.assertEqual(host.page["board/work"]["areas"][0]["sees"], ["The pilot started."])

    def test_7_when_claude_cannot_read_or_run(self) -> None:
        host = Host(self)
        host.run(self.MAIL, {"items": [self.ITEM]})
        kept = json.dumps(host.page["board/items"])
        self.board("begin")
        host.write(self.board("refresh", state="failed", note="Mail could not be read", sources_failed={"mail": "It asked to sign in again"})["files"])
        self.assertEqual(json.dumps(host.page["board/items"]), kept, "the last good picture stays")
        meta = host.page["board/meta"]
        self.assertEqual(meta["refresh"]["state"], "failed")
        self.assertTrue(next(s for s in meta["sources"] if s["name"] == "Mail")["ok_at"])
        tap = host.tap("handled", host.day["review"][0]["id"])
        self.assertIn(f"taps/{tap}", host.page, "saved on the page until a run takes it")
        out = host.run(mode="taps")  # the phrase the page gives, said in Claude
        self.assertEqual(out["applied"]["counts"], {"applied": 1})


class AutomaticRuns(Case):
    def ask(self, **extra) -> dict:
        return {"id": f"req-{len(json.dumps(extra))}-{extra.get('n', 0)}", "at": _now(), "auto": True, **extra}

    def end(self) -> None:
        self.board("refresh", state="done")

    def test_the_request_names_the_mode_and_an_old_one_is_ignored(self) -> None:
        ident = self.one()
        run = self.board("begin", request=self.ask(mode="check", item=ident))
        self.assertEqual((run["mode"], run["item"]["title"], "sweep" in run), ("check", "Send the plan", False))
        self.end()
        self.assertEqual(self.board("begin", request=self.ask(mode="check", item=ident))["mode"], "morning", "the same request counts once")
        self.end()
        old = {**self.ask(mode="taps", n=2), "at": _now(-60 * 13)}
        self.assertEqual(self.board("begin", request=old)["mode"], "light")

    def test_scheduled_runs_first_then_questions_then_catching_up(self) -> None:
        self.ok("write_setting", key="board.auto_runs_per_day", value=2)
        self.board("begin", auto=True)
        self.end()
        self.assertEqual(self.board("begin", request=self.ask(mode="light", n=1))["reason"], "daily_limit")
        self.assertTrue(self.board("begin", request=self.ask(mode="taps", n=2))["started"])
        self.end()
        self.assertEqual(self.board("begin", request=self.ask(mode="taps", n=3))["reason"], "daily_limit")
        self.assertTrue(self.board("begin", request={**self.ask(n=4), "auto": False})["started"], "Refresh always works")

    def test_opening_times_are_offered_once_after_two_weeks(self) -> None:
        self.ok("write_setting", key="schedule", value={"board-refresh": "0 5 * * 1-5"})
        self.ok("scheduled_jobs", action="record", job="board-refresh", scheduler="fictional", id="1")
        opened = [f"{_in(-n)}T{h}" for n in range(0, 16) for h in ("08", "13")]
        self.assertEqual(self.board("begin", opened=opened[:12])["offered"], [])
        self.end()
        offered = self.board("begin", opened=opened)["offered"]
        self.assertEqual(len(offered), 1)
        self.assertIn("08:00 and 13:00", self.docs()["items"]["byId"][offered[0]]["body"][0])
        self.end()
        self.assertEqual(self.board("begin", opened=opened)["offered"], [])


class Prepared(Case):
    """What a later run leaves out stays as the first one wrote it."""

    DAY = {"date": str(TODAY), "title": "Two meetings and a deadline", "sub": "The afternoon is free.",
           "events": [{"start": "09:00", "end": "09:30", "title": "Stand-up"}], "sources": [{"name": "Calendar", "state": "ok"}]}

    def kept(self) -> dict:
        return self.store()["prepared"]

    def test_a_later_run_changes_only_what_it_names(self) -> None:
        self.board("begin", mode="morning")
        self.board("prepare", day=self.DAY, people=[{"name": "Robin Example", "line": "Waits for the plan"}, {"name": "Kim Example", "line": "Meets you at 14:00"}],
                   work={"areas": [{"id": "fa-1", "name": "Onboarding"}], "suggested": [{"name": "Supplier review", "why": "Three meetings about it"}]})
        self.board("refresh", state="done")
        before = self.kept()
        self.board("begin", mode="light")
        self.board("prepare", day={"date": str(TODAY), "sub": "One meeting moved."}, people=[{"name": "Kim Example", "line": "Meets you at 15:00"}],
                   work={"areas": [{"id": "fa-1", "name": "Onboarding", "summary": "The pilot started."}]})
        after = self.kept()
        self.assertEqual((after["day"]["title"], after["day"]["events"], after["day"]["sub"]),
                         (self.DAY["title"], before["day"]["events"], "One meeting moved."))
        self.assertEqual({p["name"]: p["line"] for p in after["people"]},
                         {"Robin Example": "Waits for the plan", "Kim Example": "Meets you at 15:00"})
        self.assertEqual([s["name"] for s in after["work"]["suggested"]], ["Supplier review"])

    def test_a_new_day_and_a_morning_run_start_clean(self) -> None:
        self.board("begin", mode="morning")
        self.board("prepare", day={**self.DAY, "date": _in(-1)}, people=[{"name": "Robin Example", "line": "Old"}])
        self.board("prepare", day={"date": str(TODAY), "title": "A quiet day"}, people=[{"name": "Kim Example", "line": "New"}])
        after = self.kept()
        self.assertEqual((after["day"]["events"], after["day"]["sub"]), ([], ""))
        self.assertEqual([p["name"] for p in after["people"]], ["Kim Example"])

    def test_the_briefing_note_is_written_from_the_prepared_day(self) -> None:
        self.assertIn("no day is prepared", str(self.call("board", action="briefing")))
        self.board("prepare", day=self.DAY)
        note = self.board("briefing")
        self.assertEqual(note["day"], str(TODAY))
        self.assertIn("Stand-up", note["body"])


class Instructions(unittest.TestCase):
    """What a run has to load before it starts. A quiet run happens many times a day."""

    SKILLS = Path(__file__).resolve().parents[3] / "skills"

    def size(self, *names: str) -> int:
        return sum(len((self.SKILLS / n).read_text(encoding="utf-8")) for n in names)

    def test_each_mode_stays_small(self) -> None:
        base = ("board/SKILL.md", "board/references/refresh.md")
        self.assertLess(self.size(*base), 13_000, "a run that finds nothing new")
        self.assertLess(self.size(*base, "board/references/routes.md"), 16_500, "taps")
        light = self.size(*base, "board/references/routes.md", "board/references/content.md", "maintain/references/sweep-light.md")
        self.assertLess(light, 26_000, "a light run with news")

    def test_a_light_run_is_never_sent_to_the_full_sweep(self) -> None:
        text = (self.SKILLS / "board/references/refresh.md").read_text(encoding="utf-8")
        self.assertIn("Never load\n  the full sweep for it", text)


if __name__ == "__main__":
    unittest.main()
