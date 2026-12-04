#!/usr/bin/env python3
"""Extension contract tests (spec 2.7): matching, capability resolution,
enforcement, paging, the install pointer, and the session digest.

All provider names are fictional. Hooks run as subprocesses exactly as the host
runs them; helper tools are called in-process.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp" / "tars-vault" / "src"))

from tars_vault.tools.read_extension import read_extension  # noqa: E402
from tars_vault.tools.refresh_integrations import refresh_integrations  # noqa: E402
from tars_vault.tools.resolve_capability import resolve_capability  # noqa: E402
from tars_vault.tools.resolve_extension import resolve_extension  # noqa: E402
from tars_vault.tools.scaffold_workspace import scaffold_workspace  # noqa: E402
from tars_vault.tools.read_setting import read_setting  # noqa: E402
from tars_vault.tools.runtime_info import runtime_info  # noqa: E402

OPAQUE = "mcp__00000000-0b2d-4c5e-8f60-000000000001"


def manifest(ext_id: str, *, applies_to: str, enforcement: str = "required", extra: str = "",
             owns_extra: str = "", provider_tools: str = "    - \"*__acme_list_tasks\"\n") -> str:
    return (
        f"id: {ext_id}\n"
        f"name: {ext_id} adapter\n"
        "version: \"0.1.0\"\n"
        "tars_extension_version: \"1\"\n"
        "type: provider-adapter\n"
        "capabilities:\n  - tasks\n"
        f"applies_to:\n{applies_to}"
        "entrypoints:\n  instructions: instructions.md\n  tool_contract: tool-contract.yaml\n"
        "safety:\n  requires_review: true\n  may_write_workspace: false\n  may_mutate_external_provider: false\n"
        "provider:\n  name: acme-tasks\n  detection:\n    tool_name_patterns:\n      - \"create_document\"\n"
        f"owns:\n  provider_tools:\n{provider_tools}{owns_extra}  enforcement: {enforcement}\n"
        f"{extra}"
    )


class ContractBase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="tars-ext-contract-"))
        self.vault = self.tmp / "workspace"
        self.outside = self.tmp / "elsewhere"
        self.outside.mkdir()
        self.pointer = self.tmp / "home" / ".tars" / "install.json"
        os.environ["TARS_INSTALL_POINTER"] = str(self.pointer)
        r = scaffold_workspace(vault=str(self.vault), user_name="Alex Example", register_install=True)
        self.assertEqual(r["status"], "ok", r)
        self.registry_entries: dict[str, str] = {}

    def tearDown(self) -> None:
        os.environ.pop("TARS_INSTALL_POINTER", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install(self, ext_id: str, text: str, instructions: str = "# Acme tasks\nUse the contract.\n") -> None:
        ext_dir = self.vault / "extensions" / ext_id
        ext_dir.mkdir(parents=True, exist_ok=True)
        (ext_dir / "extension.yaml").write_text(text)
        (ext_dir / "instructions.md").write_text(instructions)
        (ext_dir / "tool-contract.yaml").write_text("operations: []\n")
        self.registry_entries[ext_id] = f"extensions/{ext_id}"
        body = "version: \"1\"\nextensions:\n"
        for eid, path in self.registry_entries.items():
            body += f"  {eid}:\n    enabled: true\n    source: local\n    root: workspace\n    path: {path}\n    installed_version: \"0.1.0\"\n"
        (self.vault / "_system" / "extensions.yaml").write_text(body)

    def hook(self, script: str, event: dict, *, cwd: Path | None = None, env_vault: bool = True) -> dict:
        env = dict(os.environ)
        env.pop("TARS_VAULT_PATH", None)
        if env_vault:
            env["TARS_VAULT_PATH"] = str(self.vault)
        env["TARS_INSTALL_POINTER"] = str(self.pointer)
        proc = subprocess.run(
            [sys.executable, str(ROOT / "hooks" / script)],
            input=json.dumps(event), text=True, capture_output=True, env=env,
            cwd=str(cwd or self.vault), check=True,
        )
        return json.loads(proc.stdout or "{}")

    def decision(self, out: dict) -> str:
        return (out.get("hookSpecificOutput") or {}).get("permissionDecision", "allow")

    def read_and_ack(self, session: str, ext_id: str, **kw) -> dict:
        page = read_extension(vault=str(self.vault), extension_id=ext_id, **kw)
        self.hook("post-tool-use.py", {
            "session_id": session,
            "tool_name": "mcp__plugin_tars_tars-vault__read_extension",
            "tool_input": {"extension_id": ext_id, **kw},
            "tool_response": [{"type": "text", "text": json.dumps(page)}],
        })
        return page


class MatchingTests(ContractBase):
    def test_mode_mismatch_falls_back_to_skill(self) -> None:
        self.install("tasks.acme", manifest("tasks.acme", applies_to="  tasks: [extract]\n  briefing:\n"))
        r = resolve_extension(vault=str(self.vault), skill="tasks", mode="manage")
        self.assertEqual(r["load"], ["tasks.acme"])
        self.assertIn("mode:fallback-to-skill", r["matches"][0]["reasons"])
        r = resolve_extension(vault=str(self.vault), skill="briefing", mode="no-such-mode")
        self.assertEqual(r["load"], ["tasks.acme"])

    def test_legacy_modes_list_never_excludes(self) -> None:
        legacy = "  skills:\n    - meeting\n  modes:\n    - inbox\n"
        self.install("tasks.acme", manifest("tasks.acme", applies_to=legacy))
        r = resolve_extension(vault=str(self.vault), skill="meeting", mode="transcript")
        self.assertEqual(r["load"], ["tasks.acme"])
        self.assertTrue(any("legacy" in w for w in r["matches"][0]["warnings"]))

    def test_namespaced_and_case_insensitive_skill(self) -> None:
        self.install("tasks.acme", manifest("tasks.acme", applies_to="  - Tasks\n"))
        for name in ("tars:tasks", "/TASKS", "plugin:tars:Tasks"):
            self.assertEqual(resolve_extension(vault=str(self.vault), skill=name)["load"], ["tasks.acme"], name)
        self.assertEqual(resolve_extension(vault=str(self.vault), skill="briefing")["load"], [])

    def test_multiple_matches_return_all_ordered(self) -> None:
        self.install("tasks.acme", manifest("tasks.acme", applies_to="  tasks: [extract]\n"))
        self.install("tasks.zeta", manifest("tasks.zeta", applies_to="  - tasks\n"))
        r = resolve_extension(vault=str(self.vault), skill="tasks", mode="extract")
        self.assertEqual(r["load"], ["tasks.acme", "tasks.zeta"])
        self.assertIsNotNone(r["selected"])

    def test_always_activation_matches_every_skill(self) -> None:
        self.install("tasks.acme", manifest(
            "tasks.acme", applies_to="  - tasks\n",
            extra="activation: always\nsummary: \"Task writes go to Acme; stage proposals only.\"\n"))
        self.assertEqual(resolve_extension(vault=str(self.vault), skill="communicate")["load"], ["tasks.acme"])

    def test_invalid_manifest_is_reported(self) -> None:
        self.install("tasks.broken", manifest("tasks.broken", applies_to="  - tasks\n", extra="activation: sometimes\n"))
        r = resolve_extension(vault=str(self.vault), skill="tasks")
        self.assertEqual(r["load"], [])
        self.assertEqual(r["invalid"][0]["id"], "tasks.broken")
        self.assertTrue(any("activation" in e for e in r["invalid"][0]["errors"]))

    def test_owns_tags_string_and_unknown_key_warning(self) -> None:
        self.install("tasks.acme", manifest(
            "tasks.acme", applies_to="  - tasks\n", owns_extra="  tags: tars/task\n  tag: tars/other\n"))
        r = resolve_extension(vault=str(self.vault), skill="tasks")
        self.assertEqual(r["load"], ["tasks.acme"])
        self.assertTrue(any("owns.tag" in w and "tags" in w for w in r["matches"][0]["warnings"]))


class CapabilityTests(ContractBase):
    def test_empty_registry_is_unresolved_with_hint(self) -> None:
        r = resolve_capability(vault=str(self.vault), capability="calendar")
        self.assertEqual((r["status"], r["resolution"]), ("ok", "unresolved"))
        self.assertIn("refresh_integrations", r["reason"])

    def test_refresh_parses_session_tools_with_opaque_and_digit_prefixes(self) -> None:
        tools = [f"{OPAQUE}__list_events", f"{OPAQUE}__find_availability", "mcp__9chat__chat_message_search"]
        r = refresh_integrations(vault=str(self.vault), session_tools=tools)
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["server_count"], 2)
        cal = resolve_capability(vault=str(self.vault), capability="calendar")
        self.assertEqual(cal["resolution"], "resolved")
        self.assertEqual(cal["server"], OPAQUE.split("__")[1])
        msg = resolve_capability(vault=str(self.vault), capability="communication")  # legacy alias
        self.assertEqual((msg["capability"], msg["server"]), ("messages", "9chat"))

    def test_extension_provides_resolves_opaque_tools_first(self) -> None:
        self.install("tasks.acme", manifest(
            "tasks.acme", applies_to="  - tasks\n",
            extra="provides:\n  tasks:\n    tools:\n      - acme_list_tasks\n      - acme_create_task\n"))
        tools = [f"{OPAQUE}__acme_list_tasks", f"{OPAQUE}__acme_create_task", "mcp__other__list_tasks"]
        r = resolve_capability(vault=str(self.vault), capability="tasks", session_tools=tools)
        self.assertEqual(r["resolution"], "resolved")
        self.assertEqual(r["source"], "extension:tasks.acme")
        self.assertEqual(sorted(r["tools"]), sorted(tools[:2]))

    def test_two_connectors_are_ambiguous(self) -> None:
        refresh_integrations(vault=str(self.vault), session_tools=["mcp__a__list_events", "mcp__b__list_events"])
        self.assertEqual(resolve_capability(vault=str(self.vault), capability="calendar")["resolution"], "ambiguous")

    def test_required_flag_is_parsed(self) -> None:
        (self.vault / "_system" / "integrations.md").write_text(
            "```yaml\ncapabilities:\n  calendar: { preferred: [acme-cal], required: true }\n```\n")
        r = resolve_capability(vault=str(self.vault), capability="calendar")
        self.assertTrue(r["required"])
        self.assertEqual(r["preferred"], ["acme-cal"])


class EnforcementTests(ContractBase):
    def setUp(self) -> None:
        super().setUp()
        long_text = "# Acme tasks\n" + ("Follow the staging contract. " * 40) + "\nEND\n"
        self.install("tasks.acme", manifest("tasks.acme", applies_to="  - tasks\n"), instructions=long_text)
        self.tool = f"{OPAQUE}__acme_list_tasks"

    def test_provider_call_denied_until_instructions_read_to_end(self) -> None:
        s = "sess-1"
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", {"session_id": s, "tool_name": self.tool})), "deny")
        page = self.read_and_ack(s, "tasks.acme", max_chars=200)  # truncated read
        self.assertFalse(page["complete"])
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", {"session_id": s, "tool_name": self.tool})), "deny")
        self.read_and_ack(s, "tasks.acme", file="tool-contract.yaml")  # other file does not count
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", {"session_id": s, "tool_name": self.tool})), "deny")
        page = self.read_and_ack(s, "tasks.acme", offset=page["next_offset"], max_chars=100000)
        self.assertTrue(page["complete"])
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", {"session_id": s, "tool_name": self.tool})), "allow")
        # A different session (e.g. a scheduled run) must load it again.
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", {"session_id": "sess-2", "tool_name": self.tool})), "deny")

    def test_natural_language_route_is_enforced_without_skill_event(self) -> None:
        # A natural-language request reaches the skill with no slash command and
        # no mode; the extension still resolves and the provider stays gated.
        self.assertEqual(resolve_extension(vault=str(self.vault), skill="tasks")["load"], ["tasks.acme"])
        out = self.hook("pre-tool-use.py", {"session_id": "nl", "tool_name": self.tool})
        self.assertEqual(self.decision(out), "deny")
        self.read_and_ack("nl", "tasks.acme", max_chars=100000)
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", {"session_id": "nl", "tool_name": self.tool})), "allow")

    def test_subagent_call_is_enforced(self) -> None:
        # Subagent tool calls arrive with the parent session id plus an agent id.
        event = {"session_id": "sub", "agent_id": "agent-1", "tool_name": self.tool}
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", event)), "deny")
        self.read_and_ack("sub", "tasks.acme", max_chars=100000)
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", event)), "allow")

    def test_enforced_regardless_of_active_skill(self) -> None:
        self.hook("instructions-loaded.py", {"session_id": "s", "skill": "communicate"})
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", {"session_id": "s", "tool_name": self.tool})), "deny")

    def test_detection_patterns_never_gate(self) -> None:
        out = self.hook("pre-tool-use.py", {"session_id": "s", "tool_name": "mcp__docs__create_document"})
        self.assertEqual(self.decision(out), "allow")

    def test_ambiguous_suffix_is_not_enforced(self) -> None:
        refresh_integrations(vault=str(self.vault), session_tools=[self.tool, "mcp__unrelated__acme_list_tasks"])
        out = self.hook("pre-tool-use.py", {"session_id": "s", "tool_name": "mcp__unrelated__acme_list_tasks"})
        self.assertEqual(self.decision(out), "allow")

    def test_working_directory_outside_workspace_uses_pointer(self) -> None:
        out = self.hook("pre-tool-use.py", {"session_id": "s", "tool_name": self.tool}, cwd=self.outside, env_vault=False)
        self.assertEqual(self.decision(out), "deny")
        ctx = self.hook("session-start.py", {"session_id": "s"}, cwd=self.outside, env_vault=False)
        text = ctx["hookSpecificOutput"]["additionalContext"]
        self.assertIn("via install-pointer", text)
        self.assertIn("tasks.acme", text)

    def test_fail_closed_denies_when_workspace_unresolved(self) -> None:
        self.install("tasks.acme", manifest("tasks.acme", applies_to="  - tasks\n", enforcement="fail_closed"))
        self.hook("session-start.py", {"session_id": "s"})  # records guards in the pointer
        shutil.move(str(self.vault), str(self.tmp / "moved"))
        out = self.hook("pre-tool-use.py", {"session_id": "s", "tool_name": self.tool}, cwd=self.outside, env_vault=False)
        self.assertEqual(self.decision(out), "deny")
        self.assertIn("could not be found", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_native_write_to_owned_path_is_denied(self) -> None:
        self.install("tasks.acme", manifest(
            "tasks.acme", applies_to="  - tasks\n", enforcement="fail_closed",
            owns_extra="  workspace_paths:\n    - \"tasks/**\"\n  tags: tars/task\n"))
        target = self.vault / "tasks" / "x.md"
        out = self.hook("pre-tool-use.py", {"session_id": "s", "tool_name": "Write",
                                            "tool_input": {"file_path": str(target), "content": "x"}})
        self.assertEqual(self.decision(out), "deny")
        tagged = "---\ntags: [tars/task]\n---\nBody\n"
        out = self.hook("pre-tool-use.py", {"session_id": "s", "tool_name": "Write",
                                            "tool_input": {"file_path": str(self.vault / "journal" / "y.md"), "content": tagged}})
        self.assertEqual(self.decision(out), "deny")
        out = self.hook("pre-tool-use.py", {"session_id": "s", "tool_name": "Write",
                                            "tool_input": {"file_path": str(self.vault / "journal" / "z.md"), "content": "plain"}})
        self.assertEqual(self.decision(out), "allow")


class DigestTests(ContractBase):
    def test_digest_lists_extensions_invalid_and_preflight_within_budget(self) -> None:
        self.install("tasks.acme", manifest(
            "tasks.acme", applies_to="  tasks: [extract]\n  briefing:\n",
            extra="activation: always\nsummary: \"Stage task proposals in Acme.\"\n"))
        self.install("tasks.broken", manifest("tasks.broken", applies_to="  - tasks\n"), instructions="")
        (self.vault / "extensions" / "tasks.broken" / "instructions.md").unlink()
        text = self.hook("session-start.py", {"session_id": "s"})["hookSpecificOutput"]["additionalContext"]
        digest = text.split("\n\n")[0]
        self.assertIn("Pre-flight", digest)
        self.assertIn("tasks.acme [tasks] always: Stage task proposals", digest)
        self.assertIn("INVALID tasks.broken", digest)
        self.assertIn("refresh_integrations(session_tools=", digest)
        self.assertIn("never to the host's own memory files", digest)
        self.assertLessEqual(len(digest), 1200)

    def test_digest_truncates_with_count(self) -> None:
        for i in range(40):
            self.install(f"tasks.acme{i:02d}", manifest(f"tasks.acme{i:02d}", applies_to="  - tasks\n  - briefing\n  - meeting\n"))
        digest = self.hook("session-start.py", {"session_id": "s"})["hookSpecificOutput"]["additionalContext"].split("\n\n")[0]
        self.assertLessEqual(len(digest), 1200)
        self.assertIn("more line(s) truncated", digest)

    def test_digest_names_governed_tools_for_required(self) -> None:
        self.install("tasks.acme", manifest("tasks.acme", applies_to="  - tasks\n"))
        digest = self.hook("session-start.py", {"session_id": "s"})["hookSpecificOutput"]["additionalContext"]
        self.assertIn("load before calling *__acme_list_tasks", digest)

    def test_digest_registers_missing_pointer_automatically(self) -> None:
        self.pointer.unlink()
        digest = self.hook("session-start.py", {"session_id": "s"})["hookSpecificOutput"]["additionalContext"]
        self.assertIn("registered the install pointer", digest)
        self.assertTrue(self.pointer.is_file())
        self.assertNotIn("run /doctor to register", digest)

    def test_digest_prompts_doctor_when_pointer_names_another_workspace(self) -> None:
        install = self.vault / "_system" / "install.yaml"
        install.write_text(install.read_text().replace(str(self.vault), str(self.outside)))
        self.pointer.unlink()
        digest = self.hook("session-start.py", {"session_id": "s"})["hookSpecificOutput"]["additionalContext"]
        self.assertIn("run /doctor to register", digest)

    def test_digest_refreshes_index_drift(self) -> None:
        sys.path.insert(0, str(ROOT / "mcp" / "tars-vault" / "src"))
        from tars_vault import search_index as si
        conn, _ = si.open_index(si.index_path(self.vault), load_vec=False)
        si.init_schema(conn, vec_enabled=False)
        conn.commit()
        conn.close()
        db = si.index_path(self.vault)
        old = time.time() - 3600
        os.utime(db, (old, old))
        note = self.vault / "memory" / "people" / "ann.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("---\ntags: [tars/person]\n---\n# Ann\nplatform lead\n")
        digest = self.hook("session-start.py", {"session_id": "s"})["hookSpecificOutput"]["additionalContext"]
        self.assertIn("search index: refreshed 1 note(s)", digest)
        self.assertNotIn("still behind", digest)
        conn, _ = si.open_index(db, load_vec=False)
        rows = [r[0] for r in conn.execute("SELECT path FROM fts_notes")]
        conn.close()
        self.assertIn("memory/people/ann.md", rows)

    def test_digest_counts_keys_outside_schema(self) -> None:
        note = self.vault / "memory" / "people" / "bo.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("---\ntags: [tars/person]\ntars-updated: 2026-01-01\ntars-team: x\n---\n# Bo\n")
        digest = self.hook("session-start.py", {"session_id": "s"})["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Schema keys: 1 note(s)", digest)
        self.assertIn("1 automatic mapping(s)", digest)
        self.assertIn("only after the owner agrees", digest)

    def test_hook_errors_surface_in_next_digest(self) -> None:
        bad = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, %r); import _common; _common.record_hook_error('pre-tool-use', RuntimeError('boom'), __import__('pathlib').Path(%r))"
             % (str(ROOT / "hooks"), str(self.vault))],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 0, bad.stderr)
        digest = self.hook("session-start.py", {"session_id": "s"})["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Hook errors since last session: 1", digest)
        again = self.hook("session-start.py", {"session_id": "s2"})["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("Hook errors", again)


class AdvisoryTests(ContractBase):
    def setUp(self) -> None:
        super().setUp()
        self.install("messages.acme", manifest(
            "messages.acme", applies_to="  - answer\n", enforcement="advisory",
            provider_tools="    - \"mcp__acme_chat__*\"\n"))
        self.tool = "mcp__acme_chat__list_messages"

    def test_advisory_never_blocks_but_reminds_and_counts(self) -> None:
        s = "sess-adv"
        self.assertEqual(self.decision(self.hook("pre-tool-use.py", {"session_id": s, "tool_name": self.tool})), "allow")
        out = self.hook("post-tool-use.py", {"session_id": s, "tool_name": self.tool, "tool_response": "[]"})
        context = (out.get("hookSpecificOutput") or {}).get("additionalContext", "")
        self.assertIn("advisory extension messages.acme", context)
        digest = self.hook("session-start.py", {"session_id": "next"})["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Advisory extensions skipped since last session: messages.acme (1)", digest)
        again = self.hook("session-start.py", {"session_id": "next2"})["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("Advisory extensions skipped", again)

    def test_no_reminder_once_loaded(self) -> None:
        s = "sess-adv2"
        self.read_and_ack(s, "messages.acme")
        out = self.hook("post-tool-use.py", {"session_id": s, "tool_name": self.tool, "tool_response": "[]"})
        self.assertFalse((out.get("hookSpecificOutput") or {}).get("additionalContext"))


class SettingsTests(ContractBase):
    def test_settings_defaults_and_precedence(self) -> None:
        r = read_setting(vault=str(self.vault), key="timezone")
        self.assertTrue(r["value"])
        self.assertEqual(r["source"], "workspace")
        self.assertEqual(read_setting(vault=str(self.vault), key="org.internal_domains")["value"], [])
        self.install("tasks.acme", manifest("tasks.acme", applies_to="  - tasks\n"))
        (self.vault / "extensions" / "tasks.acme" / "settings.defaults.yaml").write_text("sweep:\n  caps:\n    per_run: 4\n")
        r = read_setting(vault=str(self.vault), key="sweep.caps.per_run")
        self.assertEqual((r["value"], r["source"]), (4, "extension:tasks.acme"))
        with (self.vault / "_system" / "settings.yaml").open("a") as fh:
            fh.write("sweep:\n  caps:\n    per_run: 7\nbogus: 1\n")
        r = read_setting(vault=str(self.vault), key="sweep.caps.per_run")
        self.assertEqual((r["value"], r["source"]), (7, "workspace"))
        self.assertTrue(any("bogus" in w for w in r["warnings"]))

    def test_pointer_written_only_on_request(self) -> None:
        data = json.loads(self.pointer.read_text())
        self.assertEqual(Path(data["workspace_path"]), self.vault.resolve())
        other = self.tmp / "sandbox"
        scaffold_workspace(vault=str(other))
        self.assertEqual(Path(json.loads(self.pointer.read_text())["workspace_path"]), self.vault.resolve())

    def test_doctor_registers_pointer_for_existing_install(self) -> None:
        self.pointer.unlink()
        r = runtime_info(vault=str(self.vault))
        self.assertEqual(next(c for c in r["checks"] if c["check"] == "install_pointer")["status"], "warning")
        self.assertFalse(self.pointer.exists())
        r = runtime_info(vault=str(self.vault), register_install=True)
        self.assertEqual(next(c for c in r["checks"] if c["check"] == "install_pointer")["status"], "ok")
        self.assertEqual(Path(json.loads(self.pointer.read_text())["workspace_path"]), self.vault.resolve())


if __name__ == "__main__":
    unittest.main(verbosity=2)
