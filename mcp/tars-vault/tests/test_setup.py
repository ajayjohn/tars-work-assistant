#!/usr/bin/env python3
"""4.3.0 onboarding: setup progress from evidence, connections, chat scope.

Every tool, person, chat and company is fictional.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_owner_queue import REPO, Base  # noqa: E402

from tars_vault.tools.scaffold_extension import scaffold_extension  # noqa: E402
from tars_vault.tools.setup_status import STEPS, TOOLS, progress  # noqa: E402

MATURITY = "_system/maturity.yaml"
CAL = ["mcp__acme__list_calendar_events"]
MAIL = ["mcp__brightmail__search_email"]


class SetupCase(Base):
    def status(self, **args) -> dict:
        return self.ok("setup_status", **args)

    def step(self, name: str) -> dict:
        return next(s for s in self.status()["steps"] if s["step"] == name)

    def tool(self, cap: str) -> dict:
        return next(c for c in self.step("tools")["connections"] if c["capability"] == cap)

    def see(self, *tools: str) -> None:
        self.ok("refresh_integrations", session_tools=list(tools))

    def prove(self, cap: str, result: str = "passed") -> dict:
        return self.status(action="tested", capability=cap, result=result)

    def write(self, rel: str, text: str) -> None:
        path = self.vault / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def files(self) -> dict[str, bytes]:
        # The keyword index and the event log are derived, not the owner's.
        return {p.relative_to(self.vault).as_posix(): p.read_bytes() for p in sorted(self.vault.rglob("*"))
                if p.is_file() and not re.search(r"\.db|telemetry|search-index", p.as_posix())}

    def finish_setup(self) -> None:
        self.ok("write_setting", key="org.manager", value="Morgan Example")
        self.write("memory/focus-areas/renewals.md", "---\ntags: [tars/focus-area]\n---\n\nRenewals.\n")
        self.write("_system/board.json", json.dumps({"page": {"slug": "fictional-page"}}))
        self.write("_system/schedule-state.json", json.dumps({"jobs": {"board-refresh": {"id": "1"}}}))


class Tools(SetupCase):
    def test_all_tools_ready(self) -> None:
        self.see(*CAL, *MAIL)
        self.assertEqual(self.tool("calendar")["status"], "needs_you", "reachable is not proved")
        self.assertEqual(self.status()["next"]["say"], "connect my calendar to TARS")
        self.prove("calendar")
        self.prove("email")
        self.assertEqual((self.tool("calendar")["status"], self.tool("email")["status"]), ("working", "working"))
        self.assertEqual(self.step("tools")["status"], "done")
        self.assertEqual(self.status()["next"]["step"], "people")

    def test_one_missing(self) -> None:
        self.see(*CAL)
        self.prove("calendar")
        row = self.step("tools")
        self.assertEqual((row["status"], row["say"]), ("open", "connect my mail to TARS"))
        self.assertIn("mail", row["evidence"])
        self.status(action="skip", step="tools.email")
        self.assertEqual((self.step("tools")["status"], self.tool("email")["status"]), ("done", "not_used"))

    def test_invented_tool_needs_an_adapter(self) -> None:
        self.prove("calendar")
        self.ok("scaffold_extension", extension_id="tidepost", capability="email", tools=["*__tidepost_list"])
        self.assertEqual(self.tool("email")["status"], "needs_you")
        self.assertIn("not turned on", self.tool("email")["evidence"])
        self.assertEqual(self.call("validate_extension", extension_id="tidepost", test_result="failed",
                                   enable=True)["status"], "error")
        self.assertIn("test failed", self.tool("email")["evidence"])
        self.ok("validate_extension", extension_id="tidepost", test_result="passed", enable=True)
        row = self.tool("email")
        self.assertEqual((row["status"], row["extension"]), ("working", "tidepost"))
        self.assertEqual(self.step("tools")["status"], "done")
        refused = self.call("setup_status", action="tested", capability="email", result="passed")
        self.assertIn("validate_extension", refused["reason"])

    def test_no_tools_at_all(self) -> None:
        self.assertEqual({c["status"] for c in self.step("tools")["connections"]}, {"missing"})
        for cap in TOOLS:
            self.status(action="skip", step=f"tools.{cap}")
        self.assertEqual(self.step("tools")["status"], "skipped")
        self.finish_setup()
        r = self.status()
        self.assertEqual((r["next"], r["finished"]), (None, True))

    def test_a_connection_that_later_breaks(self) -> None:
        self.prove("calendar")
        self.prove("email")
        self.assertEqual(self.step("tools")["status"], "done")
        self.prove("email", "failed")
        row = self.tool("email")
        self.assertEqual((row["status"], row["say"]), ("broken", "TARS can't see my mail"))
        self.assertIn("worked until", row["evidence"])
        self.assertEqual(self.status()["next"]["say"], "TARS can't see my mail")
        self.prove("email")
        self.assertEqual(self.step("tools")["status"], "done")

    def test_an_adapter_that_breaks_stays_on_and_is_named(self) -> None:
        self.ok("scaffold_extension", extension_id="tidepost", capability="email", tools=["*__tidepost_list"])
        self.ok("validate_extension", extension_id="tidepost", test_result="passed", enable=True)
        self.ok("validate_extension", extension_id="tidepost", test_result="failed")
        self.assertEqual((self.tool("email")["status"], self.tool("email")["extension"]), ("broken", "tidepost"))
        (self.vault / "extensions" / "tidepost" / "instructions.md").unlink()
        self.assertIn("no longer passes its check", self.tool("email")["evidence"])

    def test_runs_count_as_reads_and_keep_the_last_good_one(self) -> None:
        def sweep(status: str) -> None:
            run = self.ok("sweep_state", action="start", sources=["email"])["run_id"]
            self.ok("sweep_state", action="finish", run_id=run, health={"email": status, "chat": "unresolved"})

        sweep("ok")
        good = self.tool("email")
        self.assertEqual((good["status"], self.tool("messages")["status"]), ("working", "missing"))
        sweep("failed")
        row = self.tool("email")
        self.assertEqual((row["status"], row["last_ok"]), ("broken", good["last_ok"]))

    def test_a_test_keeps_no_content_and_checks_its_input(self) -> None:
        self.prove("calendar")
        kept = json.loads((self.vault / "_system/connections.json").read_text())
        self.assertEqual({k: sorted(v) for k, v in kept.items()}, {"calendar": ["at", "last_ok", "result"]})
        self.assertEqual(self.call("setup_status", action="tested", capability="teapot", result="passed")["status"], "error")
        self.assertEqual(self.call("setup_status", action="tested", capability="calendar")["status"], "error")


class Progress(SetupCase):
    def test_stopped_halfway_and_resumed(self) -> None:
        r = self.status()
        self.assertEqual([s["status"] for s in r["steps"]], ["done"] + ["open"] * 6)
        self.prove("calendar")
        self.prove("email")
        self.status(action="skip", step="people")
        self.assertEqual(self.status()["next"]["step"], "areas")
        self.finish_setup()
        r = self.status()
        self.assertTrue(r["finished"], r["next"])
        self.assertEqual(self.step("people")["status"], "done", "evidence wins over the skip")
        self.assertEqual(self.step("unseen")["status"], "done", "a running workspace is not asked again")

    def test_skip_dismiss_reset_keep_the_rest_of_the_file(self) -> None:
        before = (self.vault / MATURITY).read_text()
        self.status(action="skip", step="board")
        self.status(action="dismiss", step="schedule")
        text = (self.vault / MATURITY).read_text()
        self.assertTrue(text.startswith(before.rstrip("\n")), "only the choice is added")
        self.assertTrue(self.step("schedule")["dismissed"])
        self.assertNotIn("dismissed", self.step("board"))
        self.status(action="reset", step="board")
        self.assertEqual((self.step("board")["status"], self.step("schedule")["status"]), ("open", "skipped"))
        self.status(action="reset")
        self.assertEqual(self.step("schedule")["status"], "open")
        for bad in ("basics", "teapot", ""):
            self.assertEqual(self.call("setup_status", action="skip", step=bad)["status"], "error")

    def test_old_ticks_are_ignored_and_an_old_dismissal_is_kept(self) -> None:
        path = self.vault / MATURITY
        path.write_text(path.read_text().replace("integrations: false", "integrations: true"))
        self.assertEqual(self.step("tools")["status"], "open")
        path.write_text(path.read_text().replace("  dismissed: false", "  dismissed: true"))
        self.assertIsNone(self.status()["next"])
        self.status(action="reset", step="board")
        self.assertEqual(self.status()["next"]["step"], "board")

    def test_existing_workspace_is_recognised_and_stays_byte_for_byte_the_same(self) -> None:
        for name, cap in (("acme-cal", "calendar"), ("tidepost", "email")):
            self.ok("scaffold_extension", extension_id=name, capability=cap, tools=[f"*__{name}_list"])
            self.ok("validate_extension", extension_id=name, test_result="passed", enable=True)
        registry = self.vault / "_system/extensions.yaml"  # as written before tests were kept
        registry.write_text("".join(line for line in registry.read_text().splitlines(True) if "last_test" not in line))
        self.finish_setup()
        before = self.files()
        r = self.status()
        self.assertTrue(r["finished"], r)
        self.assertEqual({s["status"] for s in r["steps"]}, {"done"})
        self.assertEqual(self.tool("calendar")["status"], "connected")
        self.assertEqual(progress(self.vault)["next"], None)
        self.assertEqual(self.files(), before)

    def test_a_folder_that_is_no_workspace(self) -> None:
        empty = self.tmp / "empty"
        empty.mkdir()
        r = progress(empty)
        self.assertEqual((r["next"]["step"], r["next"]["say"]), ("basics", "set up TARS"))
        self.assertEqual(list(empty.iterdir()), [])


class Scope(SetupCase):
    def triage(self, chat: str) -> str:
        return self.ok("sweep_state", action="triage", kind="chat", items=[
            {"id": "m1", "conversation": chat, "sender": "lee@example.com", "sender_name": "Lee Example"}])["results"][0]["decision"]

    def test_no_scope_means_no_chat_is_read(self) -> None:
        self.see("mcp__murmur__list_chat_messages")
        self.assertEqual(self.ok("resolve_capability", capability="messages")["scope"], [])
        self.assertEqual(self.triage("harbour-team"), "skip")
        self.prove("messages")
        self.assertIn("none are read", self.tool("messages")["evidence"])

    def test_setting_and_extension_scopes_are_merged(self) -> None:
        self.ok("scaffold_extension", extension_id="murmur", capability="messages", tools=["*__murmur_read"], scope=["harbour-team"])
        self.ok("validate_extension", extension_id="murmur", test_result="passed", enable=True)
        self.ok("write_setting", key="messages.scope", value=["launch-room", "harbour-team"])
        both = ["harbour-team", "launch-room"]
        self.assertEqual(self.ok("resolve_capability", capability="messages")["scope"], both)
        self.assertEqual(self.ok("sweep_state", action="start")["message_scopes"], both)
        self.assertNotEqual(self.triage("launch-room"), "skip")
        self.assertEqual(self.triage("somewhere-else"), "skip")

    def test_direct_reports_are_worth_reading(self) -> None:
        self.ok("write_setting", key="messages.scope", value=["launch-room"])
        self.assertEqual(self.triage("launch-room"), "metadata")
        self.ok("write_setting", key="people.direct_reports", value=["Lee Example"])
        self.assertEqual(self.triage("launch-room"), "read")


class Zone(unittest.TestCase):
    def test_the_zone_is_the_one_the_clock_uses(self) -> None:
        from unittest import mock

        from tars_vault import settings
        for given, zone in (("UTC", "UTC"), (":Pacific/Auckland", "Pacific/Auckland")):
            with mock.patch.dict("os.environ", {"TZ": given}):
                self.assertEqual(settings.system_timezone(), zone)
        with mock.patch.dict("os.environ", {"TZ": "Not/AZone"}):
            self.assertNotEqual(settings.system_timezone(), "Not/AZone")


class Words(unittest.TestCase):
    """The phrases TARS tells people to say have to lead somewhere."""

    def read(self, rel: str) -> str:
        return (REPO / rel).read_text(encoding="utf-8")

    def test_every_phrase_routes(self) -> None:
        routing = self.read("skills/core/references/routing.md") + self.read("skills/welcome/SKILL.md")
        for _label, phrase, _without in STEPS.values():
            self.assertIn(phrase, routing)
        for text in ("connect my <tool> to TARS", "TARS can't see my <tool>"):
            self.assertIn(text, routing)

    def test_the_worked_example_is_what_the_helper_writes(self) -> None:
        shown = re.search(r"```yaml\n(id: tidepost.*?)```", self.read("docs/CONNECT-YOUR-TOOLS.md"), re.S).group(1)
        with tempfile.TemporaryDirectory() as tmp:
            r = scaffold_extension(vault=tmp, extension_id="tidepost", name="Tidepost", capability="email",
                                   tools=["*__tidepost_list", "*__tidepost_open"])
            self.assertEqual(r["status"], "ok", r)
            self.assertEqual((Path(tmp) / "extensions/tidepost/extension.yaml").read_text(), shown)

    def test_the_board_uses_the_same_phrases(self) -> None:
        page = self.read("templates/board/index.html")
        for label in (TOOLS["calendar"], TOOLS["email"]):
            self.assertIn(f"connect my {label} to TARS", page)

    def test_post_tool_hook_counts_only_the_writes(self) -> None:
        out = subprocess.run([sys.executable, "-c", "import runpy,sys; sys.path.insert(0,'hooks');"
                              "m=runpy.run_path('hooks/post-tool-use.py',run_name='x');"
                              "print(sorted(m['WRITE_ACTIONS_OF']['setup_status']))"], cwd=REPO, capture_output=True, text=True)
        self.assertIn("'dismiss', 'reset', 'skip', 'tested'", out.stdout, out.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)
