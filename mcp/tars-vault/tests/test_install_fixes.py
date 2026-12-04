#!/usr/bin/env python3
"""4.0.2 fixes found while upgrading a real 3.7.3 workspace (generic cases only).

Covers: unexpanded TARS_VAULT_PATH, the shared YAML reader on the documented
extension manifest, the registry and a wrapped state file, schedule time-zone
conversion (day boundary and daylight saving), recorded plugin version after
repair, migrate_keys planning against the upgraded schema, write_setting,
uninstall_extension, protected-path consistency, ambiguous extension matches,
the always-on digest from the helper, em dashes in wikilinks, link display
text on rename, and initiative retirement.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "mcp" / "tars-vault" / "src"))

from tars_vault import _common, repair, server, settings  # noqa: E402
from tars_vault.tools import extension_common as ext  # noqa: E402
from tars_vault.tools.scaffold_workspace import _plugin_version, scaffold_workspace  # noqa: E402
from tars_vault.tools.scheduled_jobs import convert_cron, scheduled_jobs  # noqa: E402
from tars_vault.yaml_lite import parse  # noqa: E402

DOC_MANIFEST = re.search(r"```yaml\n(id: meeting-recording\.demo.*?)```",
                         (REPO / "docs" / "EXTENSIONS.md").read_text(encoding="utf-8"), re.S).group(1)


def _write(vault: Path, rel: str, text: str) -> Path:
    path = vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.pointer = self.tmp / "pointer.json"
        os.environ["TARS_INSTALL_POINTER"] = str(self.pointer)
        self.vault = self.tmp / "ws"
        r = scaffold_workspace(vault=str(self.vault), user_name="Test", obsidian=False)
        self.assertEqual(r["status"], "ok", r)
        self.pointer.unlink(missing_ok=True)
        self.v = str(self.vault)
        server._DIGEST_SENT.clear()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, name: str, default_vault: str = "", **args) -> dict:
        return server._call_handler_sync(name, args, default_vault)

    def install_ext(self, ext_id: str, manifest: str) -> None:
        src = self.tmp / "src" / ext_id
        _write(src, "extension.yaml", manifest)
        _write(src, "instructions.md", "# Instructions\n")
        r = self.call("install_extension", vault=self.v, source_path=str(src), enable=True)
        self.assertEqual(r["status"], "ok", r)


class VaultResolution(Base):
    def test_unexpanded_env_falls_back_to_pointer_recorded_by_first_named_call(self) -> None:
        literal = "${TARS_VAULT_PATH}"
        cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            r = self.call("read_setting", default_vault=literal, key="timezone")
            self.assertEqual(r["status"], "error")
            self.assertIn("vault=", r["reason"])
            # A call that names the workspace records the pointer...
            r = self.call("read_setting", default_vault=literal, vault=self.v, key="timezone")
            self.assertEqual(r["status"], "ok", r)
            self.assertTrue(self.pointer.is_file())
            # ...so later calls work with the unexpanded value alone.
            r = self.call("read_setting", default_vault=literal, key="timezone")
            self.assertEqual(r["status"], "ok", r)
        finally:
            os.chdir(cwd)


class YamlReader(Base):
    def test_documented_manifest_round_trips_through_every_reader(self) -> None:
        for data in (parse(DOC_MANIFEST), ext.parse_yaml_subset(DOC_MANIFEST), _common.parse_simple_yaml(DOC_MANIFEST)):
            self.assertEqual(data["activation"], "matched")
            self.assertTrue(data["summary"].startswith("Fetch recordings and transcripts"))
            self.assertNotIn(">", data["summary"])
            self.assertEqual(data["provides"]["meeting-recording"]["tools"], ["mcp__demo_recording__*"])
            self.assertEqual(data["owns"]["enforcement"], "required")
        manifest = DOC_MANIFEST.replace("activation: matched", "activation: always")
        self.install_ext("meeting-recording.demo", manifest)
        r = self.call("validate_extension", vault=self.v, id="meeting-recording.demo")
        self.assertEqual(r["status"], "ok", r)
        digest = ext.always_on_digest(self.vault)
        self.assertEqual(digest[0]["summary"], "Fetch recordings and transcripts from the demo recorder; review-only.")

    def test_registry_nested_three_levels_reads_the_same_everywhere(self) -> None:
        text = ('version: "1"\nextensions:\n  a.one:\n    enabled: true\n    path: extensions/a.one\n'
                '    meta:\n      owner:\n        name: x\n  b.two:\n    enabled: false\n    path: extensions/b.two\n')
        _write(self.vault, "_system/extensions.yaml", text)
        via_system = self.call("read_system_file", vault=self.v, file="extensions.yaml")["data"]
        via_ext = ext.load_registry(self.vault)
        self.assertEqual(via_system["extensions"], via_ext["extensions"])
        self.assertEqual(sorted(via_ext["extensions"]), ["a.one", "b.two"])
        self.assertEqual(via_ext["extensions"]["a.one"]["meta"]["owner"]["name"], "x")
        self.assertIs(via_ext["extensions"]["b.two"]["enabled"], False)

    def test_wrapped_note_in_state_file_does_not_make_junk_keys(self) -> None:
        text = ("last_run: 2026-12-01\nnote: First line of a note that\n  wraps 1. onto a second line: with a colon\n"
                "  and A third.\nquoted: \"a quoted note\n  that wraps\"\ncount: 3\n")
        data = _common.parse_simple_yaml(text)
        self.assertEqual(set(data), {"last_run", "note", "quoted", "count"})
        self.assertEqual(data["note"], "First line of a note that wraps 1. onto a second line: with a colon and A third.")
        self.assertEqual(data["quoted"], "a quoted note that wraps")

    def test_block_scalar_chomping(self) -> None:
        data = parse("a: |\n  x\n  y\n\nb: |-\n  x\nc: >+\n  x\n  y\n\nd: 1\n")
        self.assertEqual(data["a"], "x\ny\n")
        self.assertEqual(data["b"], "x")
        self.assertEqual(data["c"], "x y\n\n")
        self.assertEqual(data["d"], 1)


class Schedules(unittest.TestCase):
    def test_conversion_across_a_day_boundary_shifts_weekdays(self) -> None:
        out = convert_cron("0 23 * * 0", "Europe/London", "Asia/Tokyo", date(2026, 12, 3))
        self.assertEqual(out["cron"], "0 8 * * 1")
        out = convert_cron("30 6 * * 1-5", "Asia/Tokyo", "America/Los_Angeles", date(2026, 12, 3))
        self.assertEqual(out["cron"], "30 13 * * 0-4")

    def test_daylight_saving_change_is_reported(self) -> None:
        out = convert_cron("0 8 * * 1-5", "America/Denver", "Europe/London", date(2027, 3, 1))
        self.assertEqual(out["cron"], "0 15 * * 1-5")
        self.assertEqual(out["valid_until"], "2027-03-14")
        after = convert_cron("0 8 * * 1-5", "America/Denver", "Europe/London", date(2027, 3, 20))
        self.assertEqual(after["cron"], "0 14 * * 1-5")

    def test_day_of_month_crossing_midnight_is_a_problem(self) -> None:
        self.assertIn("problem", convert_cron("0 1 1 * *", "Asia/Tokyo", "Europe/London", date(2026, 12, 3)))


class SchedulePlan(Base):
    def test_plan_returns_converted_cron_and_title_note(self) -> None:
        settings.write(self.vault, "timezone", "America/Denver")
        settings.write(self.vault, "schedule", {"briefing-prepare": "0 8 * * 1-5"})
        r = scheduled_jobs(vault=self.v, action="plan", scheduler_timezone="Europe/London")
        job = r["register"][0]
        self.assertEqual(job["cron"], "0 8 * * 1-5")
        self.assertRegex(job["scheduler_cron"], r"^0 1[45] \* \* 1-5$")
        self.assertIn("America/Denver", job["title_note"])
        self.assertIn("Europe/London", job["title_note"])
        rec = scheduled_jobs(vault=self.v, action="record", job="briefing-prepare", scheduler="x", id="1",
                             scheduler_timezone="Europe/London")
        self.assertEqual(rec["status"], "ok", rec)
        again = scheduled_jobs(vault=self.v, action="plan", scheduler_timezone="Europe/London")
        self.assertEqual(again["register"] + again["update"], [])


class RepairAndVersion(Base):
    def test_repair_records_installed_version_everywhere(self) -> None:
        for rel in ("_system/install.yaml", "_system/housekeeping-state.yaml"):
            path = self.vault / rel
            path.write_text(re.sub(r'^plugin_version:.*$', 'plugin_version: "3.7.3"', path.read_text(), flags=re.M))
        reg = self.vault / "_system/extensions.yaml"
        reg.write_text(reg.read_text() + 'plugin_version: "3.7.3"\n')
        out = repair.run(self.vault)
        self.assertTrue(any("recorded plugin version" in a for a in out["actions"]), out)
        installed = _plugin_version()
        for rel in repair.VERSION_FILES:
            text = (self.vault / rel).read_text()
            self.assertIn(f'plugin_version: "{installed}"', text, rel)
            self.assertIn(f'plugin_version_updated: "{date.today().isoformat()}"', text, rel)
        self.assertEqual(json.loads(self.pointer.read_text())["plugin_version"], installed)

    def test_migrate_keys_plan_is_the_same_before_and_after_upgrade(self) -> None:
        schema = self.vault / "_system/schemas.yaml"
        old = (schema.read_text()
               .replace("    - tars-target-date\n", "    - tars-target-date\n    - tars-status\n", 1))
        schema.write_text(old)
        _write(self.vault, "memory/initiatives/apollo.md",
               "---\ntags: [tars/initiative]\ntars-summary: s\ntars-created: 2026-01-01\ntars-modified: 2026-01-01\n"
               "tars-status: active\n---\n# Apollo\n")
        before = self.call("migrate_keys", vault=self.v)
        self.assertTrue(before["schema_upgrade"])
        repair.upgrade_schema(self.vault)
        after = self.call("migrate_keys", vault=self.v)
        self.assertEqual(before["plan"], after["plan"])

    def test_repair_never_rewrites_notes(self) -> None:
        note = _write(self.vault, "memory/people/ann.md",
                      "---\ntags: [tars/person]\ntars-summary: s\ntars-staleness: durable\ntars-created: 2026-01-01\n"
                      "tars-updated: 2026-05-01\n---\n# Ann\n")
        before = note.read_text()
        r = self.call("runtime_info", vault=self.v, repair=True)
        self.assertEqual(r["status"], "ok", r)
        self.assertEqual(note.read_text(), before)


class SettingsAndExtensions(Base):
    def test_write_setting_keeps_comments_and_validates(self) -> None:
        path = self.vault / "_system/settings.yaml"
        path.write_text("# my settings\ntimezone: \"UTC\"  # home zone\nmail:\n  # budgets\n  read_budget:\n    per_run: 5\n")
        r = self.call("write_setting", vault=self.v, key="mail.read_budget.per_day", value=20)
        self.assertEqual(r["status"], "ok", r)
        r = self.call("write_setting", vault=self.v, key="timezone", value="Europe/Paris")
        self.assertEqual(r["status"], "ok", r)
        text = path.read_text()
        for kept in ("# my settings", "# budgets", "# home zone", "per_run: 5"):
            self.assertIn(kept, text)
        self.assertEqual(settings.get(self.vault, "mail.read_budget.per_day")["value"], 20)
        self.assertEqual(settings.get(self.vault, "timezone")["value"], "Europe/Paris")
        bad = self.call("write_setting", vault=self.v, key="mail.read_budget.per_day", value="lots")
        self.assertEqual(bad["status"], "error")
        unknown = self.call("write_setting", vault=self.v, key="no.such", value=1)
        self.assertEqual(unknown["status"], "error")

    def test_uninstall_extension_archives_and_unregisters(self) -> None:
        manifest = DOC_MANIFEST.replace("meeting-recording.demo", "tasks.demo")
        self.install_ext("tasks.demo", manifest)
        self.pointer.write_text(json.dumps({"workspace_path": self.v, "plugin_version": "x",
                                            "fail_closed_tools": ["mcp__demo_recording__.*", "other"]}))
        refused = self.call("uninstall_extension", vault=self.v, id="tasks.demo", approved=False)
        self.assertEqual(refused["status"], "error")
        r = self.call("uninstall_extension", vault=self.v, id="tasks.demo", approved=True)
        self.assertEqual(r["status"], "ok", r)
        self.assertNotIn("tasks.demo", ext.load_registry(self.vault)["extensions"])
        self.assertTrue((self.vault / r["archived_to"] / "extension.yaml").is_file())
        self.assertEqual(json.loads(self.pointer.read_text())["fail_closed_tools"], ["other"])

    def test_protected_paths_flag_is_honoured_by_every_write_tool(self) -> None:
        _write(self.vault, "_system/backlog/item.md", "---\ntags: [tars/note]\n---\nold text\n")
        refused = self.call("replace_text", vault=self.v, file="_system/backlog/item.md", old="old", new="new")
        self.assertEqual(refused["status"], "error")
        self.assertIn("allow_protected_paths", refused["reason"])
        ok = self.call("replace_text", vault=self.v, file="_system/backlog/item.md", old="old", new="new",
                       allow_protected_paths=True)
        self.assertEqual(ok["status"], "ok", ok)
        arch = self.call("archive_note", vault=self.v, file="_system/backlog/item.md", allow_protected_paths=True,
                         dry_run=True)
        self.assertNotIn("managed by TARS", arch.get("reason", ""), arch)

    def test_skill_lookup_with_several_matches_is_not_ambiguous(self) -> None:
        for ext_id in ("meeting-recording.demo", "meeting-recording.other"):
            self.install_ext(ext_id, DOC_MANIFEST.replace("meeting-recording.demo", ext_id))
        r = self.call("resolve_extension", vault=self.v, skill="meeting")
        self.assertEqual(len(r["load"]), 2)
        self.assertFalse(r["ambiguous"])
        r = self.call("resolve_extension", vault=self.v, capability="meeting-recording")
        self.assertTrue(r["ambiguous"])

    def test_first_call_carries_the_always_on_digest(self) -> None:
        self.install_ext("meeting-recording.demo", DOC_MANIFEST.replace("activation: matched", "activation: always"))
        server._DIGEST_SENT.clear()
        first = self.call("read_setting", vault=self.v, key="timezone")
        self.assertEqual(first["session_digest"]["always_on"][0]["id"], "meeting-recording.demo")
        second = self.call("read_setting", vault=self.v, key="timezone")
        self.assertNotIn("session_digest", second)


class Away(Base):
    def test_away_period_over_a_weekend_with_a_zone_change(self) -> None:
        settings.write(self.vault, "timezone", "America/Denver")
        # Thursday 2026-12-10 to Monday 2026-12-14, in Tokyo.
        periods = [{"kind": "travel", "start": "2026-12-10", "end": "2026-12-14", "zone": "Asia/Tokyo",
                    "destination": "Tokyo", "confidence": "confirmed"}]
        items = [{"id": "t1", "title": "Budget draft", "due": "2026-12-11"},
                 {"id": "t2", "title": "Review", "due": "2026-12-16"}]
        r = self.call("away_plan", vault=self.v, periods=periods, start="2026-12-09", end="2026-12-16", items=items)
        self.assertEqual(r["status"], "ok", r)
        days = {d["date"]: d for d in r["days"]}
        self.assertEqual(days["2026-12-09"]["capacity"], "full")
        self.assertEqual((days["2026-12-10"]["role"], days["2026-12-10"]["capacity"]), ("depart", "half"))
        self.assertTrue(days["2026-12-10"]["zone_change"])
        self.assertEqual(days["2026-12-10"]["zone"], "Asia/Tokyo")
        self.assertEqual(days["2026-12-11"]["capacity"], "none")
        self.assertFalse(days["2026-12-12"]["work_day"])
        self.assertEqual((days["2026-12-14"]["role"], days["2026-12-14"]["capacity"]), ("return", "half"))
        self.assertTrue(days["2026-12-15"]["zone_change"])
        self.assertEqual(days["2026-12-15"]["zone"], "America/Denver")
        self.assertEqual([i["id"] for i in r["due_while_away"]], ["t1"])
        self.assertEqual(r["prepare_by"][0]["last_work_day_before"], "2026-12-09")
        self.assertEqual(r["catch_up_on"][0]["first_work_day_after"], "2026-12-15")
        self.assertIn("2026-12-10", r["header"])
        manifest = (DOC_MANIFEST.replace("meeting-recording.demo", "availability.demo")
                    .replace("meeting-recording", "availability"))
        self.install_ext("availability.demo", manifest)
        resolved = self.call("resolve_capability", vault=self.v, capability="availability")
        self.assertEqual(resolved["resolution"], "resolved", resolved)
        during = self.call("away_plan", vault=self.v, periods=periods, start="2026-12-12", end="2026-12-13")
        self.assertIn("Asia/Tokyo", during["header"])
        self.assertIn("Tokyo", during["header"])


class Links(Base):
    def test_em_dash_title_link_is_accepted(self) -> None:
        _write(self.vault, "memory/decisions/Pricing — Tier change.md", "---\ntags: [tars/decision]\n---\nbody\n")
        r = self.call("write_note_from_content", vault=self.v, path="journal/2026-12/note.md",
                      content="---\ntags: [tars/journal]\n---\nSee [[Pricing — Tier change]].\n")
        self.assertEqual(r["status"], "ok", r)
        r = self.call("format_wikilink", vault=self.v, text="Pricing — Tier change")
        self.assertEqual(r["link"], "[[Pricing — Tier change]]")
        bad = self.call("write_note_from_content", vault=self.v, path="journal/2026-12/note2.md",
                        content="---\ntags: [tars/journal]\n---\nSee [[Bob’s plan]].\n")
        self.assertEqual(bad["status"], "error")

    def test_initiative_can_be_retired_into_its_successor(self) -> None:
        for name in ("old-program", "new-program"):
            _write(self.vault, f"memory/initiatives/{name}.md",
                   f"---\ntags: [tars/initiative]\ntars-summary: s\ntars-created: 2026-01-01\n"
                   f"tars-modified: 2026-01-01\n---\n# {name}\n")
        repair.upgrade_schema(self.vault)
        r = self.call("supersede_note", vault=self.v, old="memory/initiatives/old-program.md",
                      new="memory/initiatives/new-program.md", approved=True)
        self.assertEqual(r["status"], "ok", r)
        fm = _common.split_frontmatter((self.vault / "memory/initiatives/old-program.md").read_text())[0]
        self.assertEqual(fm["tars-superseded-by"], "[[new-program]]")
        self.assertNotIn("tars-status", fm)


if __name__ == "__main__":
    os.environ.pop("TARS_VAULT_PATH", None)
    unittest.main(verbosity=2)
