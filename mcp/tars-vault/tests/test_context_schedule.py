#!/usr/bin/env python3
"""4.3.0: schedules, light sweeps, run costs, the rendered briefing, and questions
about what TARS cannot see.

Every name, id and message is fictional.
"""
from __future__ import annotations

import json
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_owner_queue import REPO, STORE, Base  # noqa: E402

from tars_vault import server, settings, state  # noqa: E402
from tars_vault.tools import board as board_mod, board_briefing, scheduled_jobs as jobs_mod  # noqa: E402
from tars_vault.tools.telemetry_rollup import read_run  # noqa: E402

sys.path.insert(0, str(REPO / "hooks"))
KINDS = ("meeting_no_notes", "overdue_no_evidence", "unexplained_change", "gone_quiet", "sources_disagree", "area_at_risk")


def _day(days: int = 0) -> str:
    return (datetime.now().astimezone().date() + timedelta(days=days)).isoformat()


def _ask(subject: str = "standup", gap: str = "meeting_no_notes", **extra) -> dict:
    return {"kind": "question", "gap": gap, "subject": subject, "title": f"Anything to keep about {subject}?",
            "context": "I see no notes", "source": "calendar", "assume": "nothing needs following up", **extra}


class Case(Base):
    def setUp(self) -> None:
        super().setUp()
        # One zone for the owner and this computer, unless a test says otherwise.
        settings.write(self.vault, "timezone", settings.system_timezone())

    def at(self, moment: datetime) -> None:
        """Set the owner's clock."""
        patch = mock.patch.object(settings, "owner_now", lambda vault: moment)
        patch.start()
        self.addCleanup(patch.stop)

    def later(self, days: int) -> None:
        self.at(datetime.now().astimezone() + timedelta(days=days))

    def items(self) -> list:
        return json.loads((self.vault / STORE).read_text())["items"]

    def edit(self, change) -> None:
        path = self.vault / STORE
        data = json.loads(path.read_text())
        for item in data["items"]:
            change(item)
        path.write_text(json.dumps(data))

    def write(self, rel: str, text: str) -> Path:
        path = self.vault / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def board_page(self) -> None:
        self.ok("board", action="connect", slug="fictional-page", url="https://example.com/board")

    def notes(self) -> dict:
        return {p.relative_to(self.vault).as_posix(): p.read_text() for root in ("memory", "journal", "tasks", "contexts")
                for p in (self.vault / root).rglob("*.md")}


class Questions(Case):
    def test_daily_limit_holds_across_runs(self) -> None:
        r = self.stage([_ask(f"topic {n}") for n in "abcde"])
        self.assertEqual(len(r["staged"]), 3, r)
        self.assertTrue(all("daily limit" in x["reason"] for x in r["rejected"]), r)
        self.assertEqual(self.stage([_ask("another")])["staged"], [])
        self.assertEqual(self.ok("proposals", action="asks")["today"]["left"], 0)

    def test_the_limit_never_holds_back_an_ordinary_question_or_correction(self) -> None:
        settings.write(self.vault, "questions.per_day", 0)
        r = self.stage([_ask(), {"kind": "question", "title": "Who owns the price list?"},
                        {"kind": "confirm", "title": "Robin owns the price list now"}])
        self.assertEqual((len(r["staged"]), len(r["rejected"])), (2, 1), r)

    def test_one_question_per_subject_and_person(self) -> None:
        self.stage([_ask("pricing", person="Robin Example")])
        r = self.stage([_ask("pricing", "gone_quiet", title="Is pricing still active?"),
                        _ask("contract", "overdue_no_evidence", title="Did the contract go out?", person="Robin Example")])
        self.assertEqual(r["staged"], [], r)
        self.assertTrue(all("already asking" in x["reason"] for x in r["rejected"]), r)

    def test_a_subject_is_not_raised_again_after_it_closed(self) -> None:
        first = self.stage([_ask("pricing")])["staged"]
        self.ok("proposals", action="resolve", decision="answer", ids=first, answer="Still open")
        again = _ask("pricing", "gone_quiet", title="Is the price work alive?")
        self.assertIn("asked about this on", self.stage([again])["rejected"][0]["reason"])
        self.edit(lambda i: i.update(staged_at=(datetime.now().astimezone() - timedelta(days=31)).isoformat()))
        self.assertEqual(len(self.stage([again])["staged"]), 1)

    def test_expiry_is_an_assumption_and_writes_no_fact(self) -> None:
        self.stage([_ask(default_tier="silent", recommended="Nothing to add")])
        before = self.notes()
        self.later(1)
        self.assertEqual(self.ok("proposals", action="list")["count"], 1)  # its last day still counts
        self.later(2)
        aged = self.ok("proposals", action="age")
        self.assertEqual((aged["apply_default"], aged["closed"]), ([], []))
        item = self.items()[0]
        self.assertEqual((item["status"], item["assumed"]), ("assumed", "nothing needs following up"))
        self.assertNotIn("answer", item)
        self.assertEqual(self.notes(), before)
        self.assertEqual(self.ok("proposals", action="pending")["counts"]["total"], 0)

    def test_a_context_question_is_never_aged_into_a_silent_default(self) -> None:
        staged = self.stage([_ask(default_tier="silent", recommended="Still open", expires=_day(10))])["staged"]
        self.backdate(staged[0], 90)
        self.assertEqual(self.ok("proposals", action="age")["reask"], [])
        self.assertEqual(self.items()[0]["default_tier"], "confirm")

    def test_late_answer_replaces_the_assumption(self) -> None:
        ids = self.stage([_ask()])["staged"]
        self.later(3)
        r = self.ok("proposals", action="resolve", decision="answer", ids=ids, answer="Robin will send the plan")
        self.assertEqual(r["items"][0]["route"]["skill"], "meeting")
        self.assertNotIn("assumed", self.items()[0])
        kind = self.ok("proposals", action="asks")["kinds"]["meeting_no_notes"]
        self.assertEqual((kind["answered"], kind["ignored"], kind["less"]), (1, 0, False))

    def test_nothing_to_add_needs_no_skill(self) -> None:
        ids = self.stage([_ask()])["staged"]
        r = self.ok("proposals", action="resolve", decision="answer", ids=ids, answer="Nothing to add")
        self.assertNotIn("route", r["items"][0])

    def test_the_day_is_the_owners_day_late_in_the_evening(self) -> None:
        # 23:30 on the 7th in Auckland, while it is still the morning of the 7th in UTC; then past midnight.
        zone = ZoneInfo("Pacific/Auckland")
        night = datetime(2027, 1, 7, 23, 30, tzinfo=zone)
        with mock.patch.object(settings, "owner_now", lambda vault: night), \
                mock.patch.object(state, "now_iso", lambda: night.astimezone(ZoneInfo("UTC")).isoformat()):
            self.assertEqual(len(self.stage([_ask(f"topic {n}") for n in "abcd"])["staged"]), 3)
            self.assertEqual(self.items()[0]["expires"], "2027-01-08")
            self.assertEqual(self.ok("proposals", action="asks")["today"]["left"], 0)
        with mock.patch.object(settings, "owner_now", lambda vault: night + timedelta(hours=1)):
            self.assertEqual(self.ok("proposals", action="asks")["today"], {"day": "2027-01-08", "asked": 0, "limit": 3, "left": 3})

    def test_incomplete_or_accusing_questions_are_refused(self) -> None:
        for change, why in (({"gap": "mood"}, "gap must be"), ({"assume": ""}, "assume"), ({"expires": "soon"}, "ISO date"),
                            ({"expires": "2020-01-01"}, "past"), ({"title": "Why did you not reply to Robin?"}, "I see no reply"),
                            ({"context": "You didn't reply to Robin"}, "I see no reply"),
                            ({"context": "You haven\u2019t replied"}, "I see no reply")):
            with self.subTest(change):
                r = self.stage([_ask("x", **change)])
                self.assertEqual(r["staged"], [])
                self.assertIn(why, r["rejected"][0]["reason"])

    def test_a_correction_carries_both_sides(self) -> None:
        self.stage([{"kind": "confirm", "title": "The review moved to 2027-01-15", "old": "2027-01-14", "new": "2027-01-15",
                     "old_at": "2027-01-04", "new_at": "2027-01-06T10:00:00+01:00", "old_source": "project note", "new_source": "email"}])
        r = self.ok("proposals", action="pending")
        row = r["groups"][1]["items"][0]
        self.assertEqual((row["old"], row["new"], row["old_at"], row["new_at"]), ("2027-01-14", "2027-01-15", "2027-01-04", "2027-01-06"))
        self.assertIn("Now: 2027-01-14 (project note, 2027-01-04)", r["markdown"])
        self.assertEqual(self.items()[0]["status"], "open")


class AskLess(Case):
    def ignore(self, *subjects: str) -> None:
        for subject in subjects:
            ids = self.stage([_ask(subject)])["staged"]
            self.assertEqual(len(ids), 1, subject)
            self.ok("proposals", action="resolve", decision="dismiss", ids=ids)

    def test_two_ignored_ask_less_and_reset_brings_it_back(self) -> None:
        self.ignore("first")
        self.assertFalse(self.ok("proposals", action="asks")["kinds"]["meeting_no_notes"]["less"])
        self.ignore("second")
        kind = self.ok("proposals", action="asks")["kinds"]["meeting_no_notes"]
        self.assertEqual((kind["ignored"], kind["less"], kind["at_most_every_days"]), (2, True, 7))
        self.assertIn("ignored 2 times", self.stage([_ask("third")])["rejected"][0]["reason"])
        self.assertEqual(len(self.stage([_ask("other", "gone_quiet")])["staged"]), 1)  # other kinds are not affected
        r = self.ok("proposals", action="asks", gap="meeting_no_notes", ask="reset")
        self.assertEqual(r["kinds"]["meeting_no_notes"]["ignored"], 0)
        settings.write(self.vault, "questions.per_day", 9)
        self.assertEqual(len(self.stage([_ask("third")])["staged"]), 1)

    def test_less_still_asks_after_a_week_and_an_answer_ends_it(self) -> None:
        self.ignore("first", "second")
        self.later(7)
        ids = self.stage([_ask("third")])["staged"]
        self.assertEqual(len(ids), 1)
        self.ok("proposals", action="resolve", decision="handled", ids=ids)
        self.assertFalse(self.ok("proposals", action="asks")["kinds"]["meeting_no_notes"]["less"])

    def test_expired_questions_count_as_ignored(self) -> None:
        self.stage([_ask("first"), _ask("second")])
        self.later(3)
        r = self.ok("proposals", action="asks")
        self.assertTrue(r["kinds"]["meeting_no_notes"]["less"])
        self.assertEqual(r["week"], {"asked": 2, "answered": 0, "ignored": 2})

    def test_undo_takes_the_count_back(self) -> None:
        self.ignore("first")
        self.ok("proposals", action="resolve", decision="reopen", ids=[self.items()[0]["id"]])
        self.assertEqual(self.ok("proposals", action="asks")["kinds"]["meeting_no_notes"]["ignored"], 0)

    def test_a_kind_can_be_turned_off(self) -> None:
        self.ok("proposals", action="asks", gap="gone_quiet", ask="off")
        self.assertIn("turned", self.stage([_ask("x", "gone_quiet")])["rejected"][0]["reason"])
        self.ok("proposals", action="asks", gap="gone_quiet", ask="normal")
        self.assertEqual(len(self.stage([_ask("x", "gone_quiet")])["staged"]), 1)
        self.assertEqual(self.call("proposals", action="asks", ask="off")["status"], "error")


class WorthKnowing(Case):
    NOTE = {"title": "The promised draft is due before the data arrives", "next": "Ask Robin for the data today", "subject": "draft",
            "evidence": [{"text": "Draft promised for 2027-01-08", "source": "email"},
                         {"text": "Data comes on 2027-01-11", "source": "calendar"}]}

    def add(self, *notes: dict) -> dict:
        return self.ok("proposals", action="insights", items=list(notes))

    def test_needs_two_pieces_of_evidence_and_a_next_step(self) -> None:
        r = self.add({**self.NOTE, "evidence": self.NOTE["evidence"][:1]}, {**self.NOTE, "next": ""},
                     {**self.NOTE, "evidence": [self.NOTE["evidence"][0]] * 2})
        self.assertEqual((r["added"], len(r["rejected"])), ([], 3))

    def test_two_a_day_and_no_repeat(self) -> None:
        r = self.add(self.NOTE, self.NOTE, {**self.NOTE, "title": "Sam waits for two answers", "subject": "sam"},
                     {**self.NOTE, "title": "Budget meeting clashes with leave", "subject": "budget"})
        self.assertEqual(len(r["added"]), 2, r)
        self.assertEqual([x["reason"] for x in r["rejected"]], ["already noted recently", "daily limit of notes (2) reached"])
        self.assertEqual(len(self.ok("proposals", action="insights", dismiss=r["added"][:1])["insights"]), 1)
        self.assertEqual(self.ok("proposals", action="pending")["counts"]["total"], 0)


class TypedGaps(Case):
    def setUp(self) -> None:
        super().setUp()
        settings.write(self.vault, "capture.start_date", "2020-01-01")
        self.now = datetime.now().astimezone().replace(hour=17, minute=0, second=0, microsecond=0)
        self.at(self.now)

    def gaps(self, **seen) -> list:
        return self.ok("context_gaps", seen=seen)["typed_gaps"]

    def meeting(self, **extra) -> dict:
        return {"id": "ev-1", "title": "Price review", "start": self.now.replace(hour=10).isoformat(),
                "end": self.now.replace(hour=11).isoformat(), "people": ["Robin Example"], **extra}

    def waiting_on_robin(self, **extra) -> dict:
        return {"kind": "task", "title": "Send the pricing summary", "person": "Robin Example", "source": "email",
                "source_link": "mail://fictional-1", "evidence": "I'll send it", "owed_by": "them", "involves": [], **extra}

    def test_existing_fields_stay_and_an_empty_workspace_has_no_gaps(self) -> None:
        r = self.ok("context_gaps")
        self.assertLessEqual({"generated_at", "last", "gaps", "overdue_tasks", "inbox", "capture_start"}, set(r))
        self.assertEqual((r["typed_gaps"], r["typed_total"]), ([], 0))

    def test_every_kind_is_found_with_evidence_and_can_be_staged_as_it_is(self) -> None:
        settings.write(self.vault, "people.one_on_one", ["Robin Example"])
        settings.write(self.vault, "questions.per_day", 9)
        settings.write(self.vault, "queue.caps.per_run", 20)
        self.stage([self.waiting_on_robin(due=_day(-3), person="Sam Example"),
                    self.waiting_on_robin(title="Share the launch plan", source_link="mail://fictional-2", person="Kim Example")])
        self.edit(lambda i: i.update(staged_at=(self.now - timedelta(days=16)).isoformat()) if "launch" in i["title"] else None)
        self.write("memory/focus-areas/checkout-redesign.md",
                   f"---\ntags:\n  - tars/focus-area\ntars-status: active\ntars-due: {_day(5)}\ntars-modified: {_day(-20)}\n---\n\nText.\n")
        found = self.gaps(meetings=[self.meeting()],
                          changes=[{"subject": "ev-2", "title": "Board review", "field": "date", "old": _day(3), "new": _day(4),
                                    "at": _day(), "source": "calendar"}],
                          conflicts=[{"subject": "launch-date", "title": "Launch date",
                                      "claims": [{"text": "March", "source": "email", "at": _day(-9)},
                                                 {"text": "April", "source": "project note", "at": _day(-1)}]}])
        self.assertEqual({g["gap"] for g in found}, set(KINDS), found)
        for g in found:
            with self.subTest(g["gap"]):
                self.assertTrue(g["may_ask"], g)
                self.assertTrue(all(e.get("text") for e in g["evidence"]) and g["evidence"])
                self.assertTrue(g["on_answer"] and g["assume"] and g["subject"])
        r = self.stage(found)
        self.assertEqual((len(r["staged"]), r["rejected"]), (6, []))
        self.assertFalse(any(g["may_ask"] for g in self.gaps(meetings=[self.meeting()])))

    def test_only_as_many_as_today_allows(self) -> None:
        settings.write(self.vault, "questions.per_day", 1)
        found = self.gaps(conflicts=[{"subject": s, "title": s, "claims": [{"text": "a", "source": "email"}, {"text": "b", "source": "note"}]}
                                     for s in ("one", "two")])
        self.assertEqual([g["may_ask"] for g in found], [True, False])
        self.assertIn("daily limit", found[1]["held"])

    def test_meetings_that_need_no_question(self) -> None:
        settings.write(self.vault, "people.one_on_one", ["Robin Example"])
        self.assertEqual(self.gaps(meetings=[self.meeting(end=self.now.replace(hour=18).isoformat())]), [])  # not over
        self.assertEqual(self.gaps(meetings=[self.meeting(people=[])]), [])
        stranger = self.gaps(meetings=[self.meeting(people=["Alex Example"])])
        self.assertFalse(stranger[0]["may_ask"])
        self.write(f"journal/{_day()[:7]}/{_day()}-price-review.md",
                   f"---\ntags:\n  - tars/journal\n  - tars/meeting\ntars-date: {_day()}\ntars-participants: [\"Robin Example\"]\n---\n\nNotes.\n")
        self.assertEqual(self.gaps(meetings=[self.meeting()]), [])

    def test_the_boards_own_calendar_is_enough(self) -> None:
        self.ok("board", action="prepare", day={"title": "One meeting", "events": [
            {"start": "10:00", "end": "11:00", "title": "Price review", "item": "m-1"},
            {"start": "17:30", "end": "18:00", "title": "Late call", "item": "m-2"}]},
            items=[{"key": "m-1", "kind": "meeting", "title": "Price review", "who": "Robin Example", "time": "10:00"}])
        found = self.gaps()
        self.assertEqual([(g["gap"], g["may_ask"], g.get("person")) for g in found], [("meeting_no_notes", True, "Robin Example")])
        self.assertEqual(len(self.gaps(meetings=[self.meeting()])), 1)  # the same meeting, listed twice

    def test_a_reason_or_a_finished_task_leaves_no_gap(self) -> None:
        self.stage([{**self.waiting_on_robin(due=_day(-3)), "external_id": "t-1"}])
        self.assertEqual(self.gaps(tasks=[{"id": "t-1", "title": "x", "done": True}]), [])
        self.assertEqual(self.gaps(tasks=[{"id": "t-1", "title": "x", "due": _day(2)}])[0]["gap"], "sources_disagree")
        change = {"subject": "ev-2", "title": "Board review", "field": "date", "old": "a", "new": "b", "reason": "Room was taken"}
        self.assertNotIn("unexplained_change", {g["gap"] for g in self.gaps(changes=[change])})

    def test_wording_never_claims_what_was_not_seen(self) -> None:
        self.stage([self.waiting_on_robin(due=_day(-2))])
        text = json.dumps(self.gaps()).lower()
        self.assertIn("i see nothing from robin example", text)
        self.assertNotIn("did not", text)


class Schedule(Case):
    OLD = {"sweep": "0 7 * * 1-5", "briefing-prepare": "15 8 * * 1-5", "weekly-prepare": "0 7 * * 1",
           "weekly-maintenance": "0 17 * * 5", "lint": "0 9 * * 6"}

    def plan(self) -> dict:
        return self.ok("scheduled_jobs", action="plan")

    def test_old_jobs_overlap_and_the_plan_is_only_a_suggestion(self) -> None:
        self.board_page()
        settings.write(self.vault, "schedule", self.OLD)
        before = (self.vault / settings.SETTINGS_REL).read_bytes()
        r = self.plan()
        self.assertEqual({o["job"]: o["covered_by"] for o in r["overlaps"]},
                         {"sweep": ["board-refresh"], "briefing-prepare": ["board-refresh"],
                          "weekly-prepare": ["board-refresh"], "lint": ["weekly-maintenance"]})
        self.assertEqual(r["suggested"]["schedule"], {"weekly-maintenance": "0 17 * * 5", "board-refresh": "15 8,12,15 * * 1-5"})
        self.assertIn("08:15, 12:15 and 15:15, Monday to Friday", r["suggested"]["summary"])
        self.assertEqual((self.vault / settings.SETTINGS_REL).read_bytes(), before)
        self.assertEqual({j["job"] for j in r["register"]}, set(self.OLD))  # until the owner says yes, nothing changes

    def test_the_offer_is_made_once(self) -> None:
        self.board_page()
        settings.write(self.vault, "schedule", self.OLD)
        offer = self.plan()["suggested"]["offer"]
        ids = self.stage([offer])["staged"]
        self.ok("proposals", action="resolve", decision="answer", ids=ids, answer="Keep my schedule")
        r = self.stage([offer])
        self.assertEqual(r["staged"], [])
        self.assertIn("Keep my schedule", r["rejected"][0]["reason"])

    def test_accepting_it_leaves_nothing_to_suggest(self) -> None:
        self.board_page()
        settings.write(self.vault, "schedule", self.OLD)
        settings.write(self.vault, "schedule", self.plan()["suggested"]["schedule"])
        r = self.plan()
        self.assertEqual((r["suggested"]["needed"], r["overlaps"], r["problems"]), (False, [], []))
        self.assertNotIn("offer", r["suggested"])

    def test_what_would_be_lost_is_said(self) -> None:
        self.board_page()
        settings.write(self.vault, "schedule", {"sweep": "0 8-18 * * *", "board-refresh": "45 7,12 * * 1-5"})
        r = self.plan()["suggested"]
        self.assertEqual(r["change"][0]["to"], "45 7,12,15 * * 1-5")
        self.assertIn("Saturday and Sunday", r["remove"][0]["lost"])
        self.assertIn("11 times a day", r["remove"][0]["lost"])

    def test_custom_jobs(self) -> None:
        self.board_page()
        settings.write(self.vault, "schedule", {
            "morning": {"cron": "15 7 * * 1-5", "run": "/tars:maintain sweep, then /tars:briefing prepare"},
            "mine": {"cron": "0 9 * * 1", "run": "/tars:maintain sweep and mail the summary to Robin"},
            "archive": {"cron": "0 9 1 * *", "run": "/tars:maintain archive"}})
        r = self.plan()
        self.assertEqual([o["job"] for o in r["overlaps"]], ["morning"])
        self.assertLessEqual({"mine", "archive"}, set(r["suggested"]["schedule"]))

    def test_without_a_board_the_briefing_jobs_stay(self) -> None:
        settings.write(self.vault, "schedule", self.OLD)
        r = self.plan()
        self.assertEqual([o["job"] for o in r["overlaps"]], ["lint"])
        settings.write(self.vault, "schedule", {})
        r = self.plan()["suggested"]
        self.assertEqual(set(r["schedule"]), {"briefing-prepare", "weekly-prepare", "weekly-maintenance"})
        self.assertNotIn("offer", r)

    def test_new_board_owner_gets_the_pair_on_their_work_days(self) -> None:
        self.board_page()
        settings.write(self.vault, "availability.work_days", ["sun", "mon", "tue", "wed", "thu"])
        r = self.plan()["suggested"]
        self.assertEqual(r["schedule"], {"board-refresh": "30 7,12,15 * * 0-4", "weekly-maintenance": "0 18 * * 0"})

    def test_a_changed_prompt_and_a_leftover_job_are_noticed(self) -> None:
        settings.write(self.vault, "schedule", {"weekly-maintenance": "0 18 * * 0"})
        self.ok("scheduled_jobs", action="record", job="weekly-maintenance", scheduler="x", id="1")
        self.assertEqual(jobs_mod.pending(self.vault), {"new": 0, "changed": 0, "removed": 0})
        path = self.vault / jobs_mod.STATE_REL
        data = json.loads(path.read_text())
        data["jobs"]["weekly-maintenance"]["prompt_hash"] = "old"
        data["jobs"]["lint"] = {"id": "2", "cron": "0 9 * * 6"}
        path.write_text(json.dumps(data))
        self.assertEqual(jobs_mod.pending(self.vault), {"new": 0, "changed": 1, "removed": 1})
        import importlib.util

        spec = importlib.util.spec_from_file_location("tars_session_start", REPO / "hooks" / "session-start.py")
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        said = hook._schedule_notice(self.vault)
        self.assertIn("1 changed since they were registered", said)
        self.assertIn("1 removed from your settings", said)


class LightSweep(Case):
    def spend(self, run_id: str, n: int) -> dict:
        return self.ok("sweep_state", action="spend", run_id=run_id, source="email", conversation_id=f"c-{n}", purpose="sweep")

    def test_a_light_run_stops_at_its_own_limit(self) -> None:
        settings.write(self.vault, "sweep.light_reads", 2)
        r = self.ok("sweep_state", action="start", light=True)
        self.assertEqual((r["light"], r["read_budget"]["per_run"]), (True, 2))
        self.assertEqual([self.spend(r["run_id"], n)["allowed"] for n in range(3)], [True, True, False])
        full = self.ok("sweep_state", action="start", acknowledge_active=True)
        self.assertEqual((full["light"], full["read_budget"]["per_run"]), (False, 15))
        self.assertTrue(self.spend(full["run_id"], 9)["allowed"])

    def test_a_light_limit_never_raises_the_sweep_budget(self) -> None:
        settings.write(self.vault, "sweep.light_reads", 50)
        self.assertEqual(self.ok("sweep_state", action="start", light=True)["read_budget"]["per_run"], 15)

    def test_the_sweep_inside_a_light_board_run_is_light(self) -> None:
        self.assertEqual(self.ok("board", action="begin", mode="light")["sweep"]["read_budget"]["per_run"], 5)

    def test_the_morning_run_is_not(self) -> None:
        self.assertEqual(self.ok("board", action="begin", mode="morning")["sweep"]["read_budget"]["per_run"], 15)

    def test_the_light_instructions_are_short_and_name_the_rules(self) -> None:
        folder = REPO / "skills" / "maintain" / "references"
        text = " ".join((folder / "sweep-light.md").read_text().split())
        for phrase in ("`sweep.light_reads`", "no session is read", "only for meetings that ended", "nothing_new", "carried"):
            self.assertIn(phrase, text)
        self.assertLess(len(text), len((folder / "sweep.md").read_text()) / 3)


class Briefing(Case):
    def prepare(self, **extra) -> None:
        self.stage([{"kind": "question", "title": "Who owns the price list?"}])
        self.ok("board", action="prepare", day={
            "title": "One clash, then a clear afternoon", "sub": "The price list is ready to send",
            "sources": [{"name": "Mail", "state": "partial", "note": "4 not read"}],
            "events": [{"start": "10:00", "end": "10:30", "title": "Robin 1:1", "item": "m-1"}],
            "moved": [{"title": "Board review", "line": "Moved to Friday"}],
            "ahead": [{"date": _day(5), "title": "Launch", "line": "Slides are due"}]},
            items=[{"key": "m-1", "kind": "meeting", "title": "Robin 1:1", "who": "Robin Example", "time": "10:00",
                    "body": ["Last time you agreed on [[memory/projects/pricing|the pricing plan]]."]},
                   {"key": "r-1", "kind": "reply", "title": "Ines needs the price list", "who": "Ines Example", "section": "first",
                    "sub": "She asked twice", "due": _day(-1)},
                   {"key": "l-1", "kind": "document", "title": "Outline the launch note", "section": "later"}],
            people=[{"name": "Robin Example", "line": "1:1 today", "raise": ["The hiring plan"]}], **extra)

    def render(self, day: str = "") -> str:
        return board_briefing.render(self.vault, board_mod._load(self.vault), day or _day())

    def test_the_note_is_built_from_the_prepared_day(self) -> None:
        self.prepare()
        text = self.render()
        order = [text.index(f"## {h}") for h in ("Schedule", "Priorities", "If there is time", "People", "Changed", "Ahead",
                                                 "Pending on you", "Sources")]
        self.assertEqual(order, sorted(order))
        for part in (f"# Daily briefing, {_day()}", "**One clash, then a clear afternoon.** The price list is ready to send.",
                     "- 10:00 to 10:30: Robin 1:1", "Last time you agreed on the pricing plan.",
                     f"1. **Ines needs the price list** (Ines Example), due {_day(-1)} (overdue): She asked twice.",
                     "Raise: The hiring plan", "1 question. Say \"what's pending\"", "- Mail: read in part. 4 not read."):
            self.assertIn(part, text)
        self.assertNotIn("[[", text)

    def test_rendering_changes_nothing_and_the_helper_can_save_it(self) -> None:
        self.prepare()
        files = {p: p.read_bytes() for p in self.vault.rglob("*") if p.is_file()}
        text = self.render()
        self.assertEqual({p: p.read_bytes() for p in self.vault.rglob("*") if p.is_file()}, files)
        r = server._call_handler_sync("create_note", {
            "name": f"{_day()} Daily Briefing", "path": f"journal/{_day()[:7]}/{_day()}-daily-briefing.md", "template": "briefing",
            "body": text, "frontmatter": {"tags": ["tars/journal", "tars/briefing"], "tars-date": _day(),
                                          "tars-briefing-type": "daily", "tars-briefing-status": "draft", "tars-created": _day()}}, self.v)
        self.assertEqual(r["status"], "ok", r)

    def test_what_the_owner_closed_is_left_out(self) -> None:
        self.prepare()
        self.ok("board", action="build")
        items = json.loads((self.vault / board_mod.OUT_REL / "items.json").read_text())["byId"]
        ident = next(i for i, x in items.items() if x["title"].startswith("Ines"))
        self.ok("board", action="apply", taps=[{"id": "tap-0001", "act": "handled", "item": ident, "at": state.now_iso()}])
        self.assertNotIn("Ines needs", self.render())

    def test_what_the_owner_put_off_is_left_out_and_not_asked_about(self) -> None:
        self.prepare()
        ids = self.stage([{"kind": "task", "title": "Send the agenda", "due": _day(-1), "source": "email", "yours": True,
                           "involves": [], "evidence": "I'll send it"}])["staged"]
        self.assertIn("Send the agenda", self.render())
        self.assertIn(ids[0], {g["subject"] for g in self.ok("context_gaps")["typed_gaps"]})
        data = board_mod._load(self.vault)
        data["until"][ids[0]] = _day(1)
        board_mod._save(self.vault, data)
        self.assertNotIn("Send the agenda", self.render())
        self.assertNotIn(ids[0], {g["subject"] for g in self.ok("context_gaps")["typed_gaps"]})
        rel = "tasks/2027-01-02-order-badges.md"
        self.write(rel, f"---\ntags:\n  - tars/task\ntars-status: open\ntars-due: {_day(-1)}\n---\n\nText.\n")
        self.assertIn(rel, {g["subject"] for g in self.ok("context_gaps")["typed_gaps"]})
        data["until"][board_mod._rel_key(rel)] = _day(1)
        board_mod._save(self.vault, data)
        self.assertNotIn(rel, {g["subject"] for g in self.ok("context_gaps")["typed_gaps"]})

    def test_a_day_nobody_prepared_gives_nothing(self) -> None:
        self.assertEqual(self.render(), "")
        self.prepare()
        self.assertEqual(self.render(_day(1)), "")

    def test_no_secret_reaches_the_note(self) -> None:
        self.prepare(log=[])
        self.ok("board", action="prepare", items=[{"key": "s-1", "title": "Check the card", "section": "first",
                                                   "sub": "Number 4111 1111 1111 1111"}])
        self.assertNotIn("4111 1111", self.render())


class RunCost(Case):
    def transcript(self, name: str = "s-1", usage: bool = True, tail: list | None = None, job: str = "board-refresh") -> Path:
        start = datetime.now().astimezone().replace(microsecond=0) - timedelta(minutes=30)

        def reply(ident: str, minute: int, out: int) -> dict:
            message = {"id": ident, "role": "assistant", "content": [{"type": "text", "text": "Working"}]}
            if usage:
                message["usage"] = {"input_tokens": 10, "output_tokens": out, "cache_read_input_tokens": 1000,
                                    "cache_creation_input_tokens": 100}
            return {"type": "assistant", "timestamp": (start + timedelta(minutes=minute)).isoformat(), "message": message}

        events = [{"type": "user", "timestamp": start.isoformat(),
                   "message": {"content": f"# Scheduled run: {job}\n\nThis is an unattended TARS run."}},
                  reply("m1", 1, 5), reply("m1", 1, 50), reply("m2", 4, 40), *(tail or [])]
        path = self.tmp / f"{name}.jsonl"
        path.write_text("\n".join(json.dumps(e) for e in events))
        state.save(self.vault / "inbox" / "sessions" / f"{name}.json",
                   {"session_id": name, "transcript_path": str(path), "started_at": start.isoformat(), "captured_live": True})
        return path

    def test_absent_without_transcripts(self) -> None:
        self.assertNotIn("scheduled_runs", self.ok("telemetry_rollup")["output"])
        self.assertNotIn("scheduled runs", self.ok("telemetry_rollup", format="text")["output"])
        self.transcript().unlink()
        self.assertNotIn("scheduled_runs", self.ok("telemetry_rollup")["output"])

    def test_tokens_and_minutes_per_job_each_reply_once(self) -> None:
        self.transcript()
        job = self.ok("telemetry_rollup")["output"]["scheduled_runs"]["jobs"][0]
        self.assertEqual((job["job"], job["runs"], job["average_minutes"]), ("board-refresh", 1, 4.0))
        self.assertEqual(job["tokens"], {"input": 20, "output": 90, "cache_read": 2000, "cache_write": 200, "total": 2310})
        self.assertIn("board-refresh: 1 run, 4.0 min on average, 2,310 tokens", self.ok("telemetry_rollup", format="text")["output"])

    def test_a_run_without_usage_is_not_estimated(self) -> None:
        self.transcript(usage=False)
        job = self.ok("telemetry_rollup")["output"]["scheduled_runs"]["jobs"][0]
        self.assertNotIn("tokens", job)
        self.assertEqual(job["runs_without_tokens"], 1)

    def test_later_chat_in_the_same_session_is_not_the_run(self) -> None:
        late = datetime.now().astimezone().isoformat()
        path = self.transcript(tail=[{"type": "user", "timestamp": late, "message": {"content": "Thanks, what did you find?"}},
                                     {"type": "assistant", "timestamp": late, "message": {"id": "m9", "content": [], "usage": {"output_tokens": 999}}}])
        run = read_run(path)
        self.assertEqual((run["seconds"], run["tokens"]["output"]), (240, 90))

    def test_helpers_count_and_ordinary_sessions_do_not(self) -> None:
        path = self.transcript()
        folder = path.with_suffix("") / "subagents"
        folder.mkdir(parents=True)
        (folder / "agent-1.jsonl").write_text(json.dumps({"type": "assistant", "message": {"id": "h1", "usage": {"output_tokens": 7}}}))
        self.assertEqual(read_run(path)["tokens"]["output"], 97)
        path.write_text(json.dumps({"type": "user", "timestamp": state.now_iso(), "message": {"content": "Hello"}}))
        self.assertIsNone(read_run(path))


if __name__ == "__main__":
    unittest.main()
