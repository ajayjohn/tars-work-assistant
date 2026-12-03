#!/usr/bin/env python3
"""Thinking tools (spec 9.1 and 9.11): the method catalogs and the session log."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "mcp" / "tars-vault" / "src"))

from tars_vault import knowledge  # noqa: E402
from tars_vault.tools.methods import methods  # noqa: E402
from tars_vault.tools.scaffold_workspace import scaffold_workspace  # noqa: E402
from tars_vault.tools.session_log import session_log  # noqa: E402

CRITIQUE_CATEGORIES = {"core reasoning", "risk", "adversarial", "multi-perspective", "framing",
                       "research", "creative", "retrospective"}
IDEATION_CATEGORIES = {"structured", "deep", "constraint", "perspective-shifting", "speculative",
                       "playful", "collision"}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="tars-thinking-"))
        self.vault = self.tmp / "ws"
        os.environ["TARS_INSTALL_POINTER"] = str(self.tmp / "install.json")
        self.assertEqual(scaffold_workspace(vault=str(self.vault), user_name="Alex Example")["status"], "ok")
        self.v = str(self.vault)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def settings(self, text: str) -> None:
        path = self.vault / "_system" / "settings.yaml"
        path.write_text(path.read_text(encoding="utf-8") + "\n" + text, encoding="utf-8")


class MethodCatalogTests(Base):
    def test_shipped_categories_are_the_specified_ones(self) -> None:
        for catalog, expected in (("critique", CRITIQUE_CATEGORIES), ("ideation", IDEATION_CATEGORIES)):
            r = methods(vault=self.v, action="categories", catalog=catalog)
            self.assertEqual({c["category"] for c in r["categories"]}, expected, catalog)

    def test_full_dump_is_refused(self) -> None:
        r = methods(vault=self.v, action="list", catalog="critique")
        self.assertEqual(r["status"], "error")
        self.assertIn("not listed", r["reason"])

    def test_list_is_filtered_and_capped(self) -> None:
        r = methods(vault=self.v, action="list", catalog="critique", category="risk")
        self.assertEqual(r["status"], "ok")
        self.assertTrue(0 < len(r["methods"]) <= 15)
        self.assertTrue(all(m["category"] == "risk" for m in r["methods"]))

    def test_draw_is_category_diverse(self) -> None:
        for seed in range(5):
            r = methods(vault=self.v, action="draw", catalog="critique", n=5, seed=seed)
            self.assertEqual(len(r["methods"]), 5)
            self.assertGreaterEqual(len(r["categories"]), 2)
            self.assertLessEqual(len(r["categories"]), 4)

    def test_draw_respects_categories_and_exclude(self) -> None:
        first = methods(vault=self.v, action="draw", catalog="critique", n=3, categories=["risk", "framing"], seed=1)
        self.assertTrue({m["category"] for m in first["methods"]} <= {"risk", "framing"})
        again = methods(vault=self.v, action="draw", catalog="critique", n=3, categories=["risk", "framing"],
                        exclude=[m["name"] for m in first["methods"]], seed=1)
        self.assertFalse({m["name"] for m in first["methods"]} & {m["name"] for m in again["methods"]})

    def test_get_one_method(self) -> None:
        name = methods(vault=self.v, action="list", catalog="ideation", category="collision")["methods"][0]["name"]
        r = methods(vault=self.v, action="get", name=name.upper())
        self.assertEqual(r["method"]["name"], name)

    def test_owner_methods_and_favourites_come_from_settings(self) -> None:
        fav = methods(vault=self.v, action="list", catalog="critique", category="risk")["methods"][-1]["name"]
        self.settings(
            "thinking:\n"
            f"  favorite_methods: [\"{fav}\"]\n"
            "  additional_methods:\n"
            "    - \"Budget committee read | board | Read the plan as the budget committee would\"\n"
        )
        r = methods(vault=self.v, action="categories", catalog="critique")
        self.assertIn("board", {c["category"] for c in r["categories"]})
        mine = methods(vault=self.v, action="get", name="Budget committee read")["method"]
        self.assertEqual(mine["source"], "settings")
        listed = methods(vault=self.v, action="list", catalog="critique", category="risk")["methods"]
        self.assertEqual(listed[0]["name"], fav)
        self.assertTrue(listed[0]["favorite"])
        drawn = methods(vault=self.v, action="draw", catalog="critique", categories=["risk", "framing"], n=4, seed=3)
        self.assertIn(fav, [m["name"] for m in drawn["methods"]])

    def test_shipped_files_are_never_written(self) -> None:
        data = REPO / "mcp" / "tars-vault" / "src" / "tars_vault" / "data"
        before = {p.name: p.read_bytes() for p in data.glob("*.tsv")}
        self.settings("thinking:\n  additional_methods:\n    - \"X | y | z\"\n")
        methods(vault=self.v, action="draw", catalog="critique")
        self.assertEqual(before, {p.name: p.read_bytes() for p in data.glob("*.tsv")})


class SessionLogTests(Base):
    def test_start_append_read_close(self) -> None:
        log = session_log(vault=self.v, action="start", topic="Should we enter the EU market?", skill="think", kind="forge")["log"]
        self.assertRegex(log, r"^journal/\d{4}-\d{2}/\d{4}-\d{2}-\d{2}-should-we-enter-the-eu-market-log\.md$")
        r = session_log(vault=self.v, action="append", log=log, entries=[
            {"type": "assumption", "text": "EU buyers need local hosting"},
            {"type": "crack", "text": "No evidence the payer is the user\nsecond line"}])
        self.assertEqual((r["appended"], r["total"]), (2, 2))
        entries = session_log(vault=self.v, action="read", log=log)["entries"]
        self.assertEqual([e["type"] for e in entries], ["assumption", "crack"])
        self.assertEqual(entries[1]["text"], "No evidence the payer is the user second line")
        self.assertEqual(session_log(vault=self.v, action="close", log=log, outcome="killed")["outcome"], "killed")
        fm, _ = knowledge.read_fm(self.vault / log)
        self.assertEqual((fm["tars-status"], fm["tars-outcome"]), ("closed", "killed"))
        self.assertEqual(session_log(vault=self.v, action="append", log=log, type="idea", text="late")["status"], "error")

    def test_interrupted_session_is_listed_for_resume(self) -> None:
        a = session_log(vault=self.v, action="start", topic="Pricing room", skill="think", kind="room")["log"]
        b = session_log(vault=self.v, action="start", topic="Old retro", skill="initiative", kind="retrospective")["log"]
        session_log(vault=self.v, action="append", log=a, type="direction", text="Focus on renewals")
        session_log(vault=self.v, action="close", log=b, outcome="complete")
        logs = session_log(vault=self.v, action="list")["logs"]
        self.assertEqual([x["log"] for x in logs], [a])
        self.assertEqual(logs[0]["entries"], 1)
        self.assertEqual(session_log(vault=self.v, action="list", query="pricing")["logs"][0]["log"], a)
        self.assertEqual(session_log(vault=self.v, action="list", query="hiring")["logs"], [])
        self.assertEqual(session_log(vault=self.v, action="list", status="all", skill="initiative")["logs"][0]["log"], b)
        # A fresh call (new process, new context) rebuilds the session from the log alone.
        self.assertEqual(session_log(vault=self.v, action="read", log=a)["entries"][0]["text"], "Focus on renewals")

    def test_rejects_bad_types_outcomes_and_other_notes(self) -> None:
        log = session_log(vault=self.v, action="start", topic="T", skill="ideate")["log"]
        self.assertEqual(session_log(vault=self.v, action="append", log=log, type="vibe", text="x")["status"], "error")
        self.assertEqual(session_log(vault=self.v, action="close", log=log, outcome="done")["status"], "error")
        (self.vault / "memory" / "people").mkdir(parents=True, exist_ok=True)
        (self.vault / "memory" / "people" / "Lee.md").write_text("---\ntags: [tars/person]\n---\n# Lee\n")
        r = session_log(vault=self.v, action="append", log="memory/people/Lee.md", type="idea", text="x")
        self.assertEqual(r["status"], "error")

    def test_frontmatter_matches_schema(self) -> None:
        from tars_vault.validators import load_schemas, unknown_schema_keys, validate_against_schema
        log = session_log(vault=self.v, action="start", topic="Schema", skill="think")["log"]
        session_log(vault=self.v, action="close", log=log, outcome="clearer", summary="ok")
        fm, _ = knowledge.read_fm(self.vault / log)
        schemas = load_schemas(self.vault)
        self.assertEqual(validate_against_schema(fm, schemas), [])
        self.assertEqual(unknown_schema_keys(fm, schemas), [])

    def test_two_starts_same_day_do_not_collide(self) -> None:
        a = session_log(vault=self.v, action="start", topic="Same", skill="think")["log"]
        b = session_log(vault=self.v, action="start", topic="Same", skill="think")["log"]
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main(verbosity=1)
