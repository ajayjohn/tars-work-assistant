#!/usr/bin/env python3
"""Knowledge-model tools: living notes vs records, write primitives, backups,
supersession, merge, overlap, migration planning and search filtering.

Stdlib only. Run: python3 mcp/tars-vault/tests/test_knowledge_model.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "mcp" / "tars-vault" / "src"))

from tars_vault import knowledge  # noqa: E402
from tars_vault import repair  # noqa: E402
from tars_vault import search_index as si  # noqa: E402
from tars_vault.tools.append_note import append_note  # noqa: E402
from tars_vault.tools.create_note import create_note  # noqa: E402
from tars_vault.tools.detect_overlap import detect_overlap  # noqa: E402
from tars_vault.tools.entity_timeline import entity_timeline  # noqa: E402
from tars_vault.tools.merge_notes import merge_notes  # noqa: E402
from tars_vault.tools.migrate_keys import migrate_keys  # noqa: E402
from tars_vault.tools.plan_note_migration import plan_note_migration  # noqa: E402
from tars_vault.tools.read_note import read_note  # noqa: E402
from tars_vault.tools.refresh_hub import refresh_hub  # noqa: E402
from tars_vault.tools.rename_note import rename_note  # noqa: E402
from tars_vault.tools.runtime_info import runtime_info  # noqa: E402
from tars_vault.tools.replace_text import replace_text  # noqa: E402
from tars_vault.tools.snapshot_notes import snapshot_notes  # noqa: E402
from tars_vault.tools.supersede_note import supersede_note  # noqa: E402
from tars_vault.tools.update_frontmatter import update_frontmatter  # noqa: E402
from tars_vault.tools.update_section import update_section  # noqa: E402

PRODUCT = """---
tags: [tars/product]
tars-summary: Analytics product
tars-staleness: seasonal
tars-created: 2026-01-01
tars-modified: 2026-01-01
tars-nature: living
tars-last-confirmed: 2026-01-01
---
# Orion

## Summary
Orion is an analytics product.

## Commercials
Price is 10 per seat.

## Related

## Sources
"""


def _write(vault: Path, rel: str, text: str) -> Path:
    p = vault / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


class KnowledgeModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="tars-km-")
        self.vault = Path(self.tmp)
        for d in ("memory/products", "memory/decisions", "memory/people", "journal/2026-11", "_system", "archive"):
            (self.vault / d).mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / "templates" / "system" / "schemas.yaml", self.vault / "_system" / "schemas.yaml")
        (self.vault / "_system" / "install.yaml").write_text(f'workspace_path: "{self.vault}"\n')
        _write(self.vault, "memory/products/orion.md", PRODUCT)
        self.v = str(self.vault)
        self._saved_pointer = os.environ.get("TARS_INSTALL_POINTER")
        os.environ["TARS_INSTALL_POINTER"] = str(self.vault.parent / (self.vault.name + "-pointer.json"))

    def tearDown(self) -> None:
        Path(os.environ["TARS_INSTALL_POINTER"]).unlink(missing_ok=True)
        if self._saved_pointer is None:
            os.environ.pop("TARS_INSTALL_POINTER", None)
        else:
            os.environ["TARS_INSTALL_POINTER"] = self._saved_pointer
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _text(self, rel: str) -> str:
        return (self.vault / rel).read_text(encoding="utf-8")

    # --- nature -----------------------------------------------------------

    def test_nature_defaults(self) -> None:
        self.assertEqual(knowledge.nature("memory/people/a.md", {}), "living")
        self.assertEqual(knowledge.nature("memory/decisions/d.md", {}), "record")
        self.assertEqual(knowledge.nature("memory/x.md", {"tags": ["tars/decision"]}), "record")
        self.assertEqual(knowledge.nature("journal/2026-11/x.md", {}), "record")
        self.assertEqual(knowledge.nature("contexts/ref.md", {"tars-nature": "living"}), "living")

    # --- update_section: acceptance "rewrites the section, no dated block" -

    def test_update_section_rewrites_without_dated_block(self) -> None:
        r = update_section(vault=self.v, file="memory/products/orion.md", heading="Commercials",
                           content="Price is 12 per seat.", source="[[2026-11-20 Pricing review]]", tier="confirm")
        self.assertEqual(r["status"], "ok", r)
        text = self._text("memory/products/orion.md")
        self.assertIn("Price is 12 per seat.", text)
        self.assertNotIn("10 per seat", text)
        self.assertEqual(knowledge.dated_headings(text), [])
        self.assertIn("[[2026-11-20 Pricing review]]", text.split("## Sources", 1)[1])
        self.assertIn(f"tars-last-confirmed: {knowledge.today()}", text)

    def test_update_section_refuses_dated_heading_content(self) -> None:
        r = update_section(vault=self.v, file="memory/products/orion.md", heading="Commercials",
                           content="### Update 2026-11-20\nPrice is 12.")
        self.assertEqual(r["status"], "error")
        r = update_section(vault=self.v, file="memory/products/orion.md", heading="Update 2026-11-20", content="x")
        self.assertEqual(r["status"], "error")

    def test_update_section_inserts_new_section_in_template_order(self) -> None:
        r = update_section(vault=self.v, file="memory/products/orion.md", heading="Current state", content="In beta.")
        self.assertEqual(r["status"], "ok", r)
        text = self._text("memory/products/orion.md")
        self.assertLess(text.index("## Summary"), text.index("## Current state"))
        self.assertLess(text.index("## Current state"), text.index("## Commercials"))

    def test_milestones_capped_at_seven(self) -> None:
        lines = "\n".join(f"- 2026-0{i}-01 milestone {i}" for i in range(1, 9))
        r = update_section(vault=self.v, file="memory/products/orion.md", heading="Milestones", content=lines)
        self.assertEqual(r["status"], "error")

    def test_append_refused_on_living_allowed_on_record(self) -> None:
        r = append_note(vault=self.v, file="memory/products/orion.md", content="## Update 2026-11-20\nmore")
        self.assertEqual(r["status"], "error")
        _write(self.vault, "journal/2026-11/2026-11-20.md", "---\ntags: [tars/journal]\n---\n# Day\n")
        r = append_note(vault=self.v, file="journal/2026-11/2026-11-20.md", content="- line")
        self.assertEqual(r["status"], "ok", r)

    # --- backups ---------------------------------------------------------

    def test_backups_go_to_system_and_keep_three(self) -> None:
        for i in range(5):
            r = update_section(vault=self.v, file="memory/products/orion.md", heading="Summary", content=f"Version {i}.")
            self.assertEqual(r["status"], "ok", r)
            time.sleep(0.01)
        backups = [b for b in (self.vault / "_system" / "backups").rglob("*.md") if b.is_file()]
        self.assertTrue(backups)
        self.assertLessEqual(len([b for b in backups if "snapshots" not in b.parts]), knowledge.BACKUP_KEEP)
        self.assertEqual(list(self.vault.rglob("*.bak")), [])

    def test_stray_bak_swept_on_write(self) -> None:
        stray = _write(self.vault, "memory/products/orion.md.bak", "old")
        update_section(vault=self.v, file="memory/products/orion.md", heading="Summary", content="Swept.")
        self.assertFalse(stray.exists())

    def test_old_legacy_backups_survive_sweep_and_prune(self) -> None:
        old = time.time() - 400 * 86400
        strays = []
        for name in ("orion", "nova"):
            _write(self.vault, f"memory/products/{name}.md", "---\ntars-summary: x\n---\n\nBody\n")
            stray = _write(self.vault, f"memory/products/{name}.md.bak", "old copy")
            os.utime(stray, (old, old))
            strays.append(stray)
        repair.sweep_backups(self.vault)
        legacy = list((self.vault / "_system" / "backups").rglob("*-legacy.md"))
        self.assertEqual(len(legacy), 2)
        self.assertFalse(any(s.exists() for s in strays))
        for _ in range(knowledge.BACKUP_KEEP + 2):
            update_section(vault=self.v, file="memory/products/orion.md", heading="Summary", content=f"v{time.time()}")
            time.sleep(0.01)
        self.assertEqual(len(list((self.vault / "_system" / "backups").rglob("*-legacy.md"))), 2)

    # --- replace_text / rename -------------------------------------------

    def test_replace_text_requires_unique_match(self) -> None:
        r = replace_text(vault=self.v, file="memory/products/orion.md", old="Orion", new="Nova")
        self.assertEqual(r["status"], "error")
        r = replace_text(vault=self.v, file="memory/products/orion.md", old="10 per seat", new="11 per seat")
        self.assertEqual(r["status"], "ok", r)
        self.assertIn("11 per seat", self._text("memory/products/orion.md"))

    def test_rename_keeps_alias_and_rewrites_links(self) -> None:
        _write(self.vault, "journal/2026-11/meet.md", "---\ntags: [tars/journal]\n---\nDiscussed [[orion]] pricing.\n")
        r = rename_note(vault=self.v, file="memory/products/orion.md", new_title="Orion Analytics")
        self.assertEqual(r["status"], "ok", r)
        new_rel = r["to"]
        self.assertIn("orion", self._text(new_rel))
        # The link points at the new title and keeps the wording it was written with.
        self.assertIn(f"[[{Path(new_rel).stem}|orion]]", self._text("journal/2026-11/meet.md"))
        from tars_vault.tools.resolve_alias import resolve_alias
        found = resolve_alias(vault=self.v, name="Orion")
        self.assertEqual(found["resolution_status"], "resolved", found)
        self.assertEqual(found["canonical"], Path(new_rel).stem)

    # --- supersession: acceptance "linked both ways, gone from search" ----

    def test_supersede_links_both_ways_and_repoints_living(self) -> None:
        dec = "---\ntags: [tars/decision]\ntars-summary: s\ntars-created: 2026-01-01\ntars-modified: 2026-01-01\n---\n# {t}\n"
        _write(self.vault, "memory/decisions/price-10.md", dec.format(t="Price 10"))
        _write(self.vault, "memory/decisions/price-12.md", dec.format(t="Price 12"))
        update_section(vault=self.v, file="memory/products/orion.md", heading="Decisions in force", content="- [[price-10]]")
        r = supersede_note(vault=self.v, old="memory/decisions/price-10.md", new="memory/decisions/price-12.md")
        self.assertEqual(r["status"], "error")  # needs approval
        r = supersede_note(vault=self.v, old="memory/decisions/price-10.md", new="memory/decisions/price-12.md", approved=True)
        self.assertEqual(r["status"], "ok", r)
        self.assertIn('tars-superseded-by: "[[price-12]]"', self._text("memory/decisions/price-10.md"))
        old = read_note(vault=self.v, file="memory/decisions/price-10.md")
        self.assertEqual(old["frontmatter"]["tars-superseded-by"], "[[price-12]]")
        self.assertIn("[[price-10]]", self._text("memory/decisions/price-12.md"))
        self.assertIn("[[price-12]]", self._text("memory/products/orion.md"))
        self.assertNotIn("[[price-10]]", self._text("memory/products/orion.md"))
        rows = si.annotate(self.vault, [{"path": "memory/decisions/price-10.md"}, {"path": "memory/decisions/price-12.md"}])
        self.assertEqual([r["path"] for r in rows], ["memory/decisions/price-12.md"])
        rows = si.annotate(self.vault, [{"path": "memory/decisions/price-10.md"}], include_superseded=True)
        self.assertTrue(rows and rows[0]["superseded"])

    def test_annotate_excludes_archive_but_keeps_transcripts(self) -> None:
        _write(self.vault, "archive/old.md", "x")
        _write(self.vault, "archive/transcripts/2026-11/t.md", "x")
        rows = si.annotate(self.vault, [{"path": "archive/old.md"}, {"path": "archive/transcripts/2026-11/t.md"}])
        self.assertEqual([r["path"] for r in rows], ["archive/transcripts/2026-11/t.md"])

    # --- overlap and merge: acceptance "merged with links intact" ---------

    def test_detect_overlap_and_merge_keep_links(self) -> None:
        _write(self.vault, "memory/products/orion-platform.md",
               PRODUCT.replace("# Orion", "# Orion Platform").replace("aliases", "x")
               .replace("tars-nature: living", "tars-nature: living\naliases: [Orion]")
               .replace("## Commercials\nPrice is 10 per seat.\n", "## Architecture\nRuns on a columnar store.\n"))
        _write(self.vault, "journal/2026-11/meet.md", "---\ntags: [tars/journal]\n---\nSee [[orion-platform]].\n")
        ov = detect_overlap(vault=self.v, folder="memory")
        self.assertEqual(ov["status"], "ok", ov)
        cluster_paths = [set(c["notes"]) if isinstance(c, dict) and "notes" in c else set(c.get("paths", [])) for c in ov["clusters"]]
        self.assertTrue(any({"memory/products/orion.md", "memory/products/orion-platform.md"} <= c for c in cluster_paths), ov)
        r = merge_notes(vault=self.v, target="memory/products/orion.md", sources=["memory/products/orion-platform.md"])
        self.assertEqual(r["status"], "error")
        r = merge_notes(vault=self.v, target="memory/products/orion.md", sources=["memory/products/orion-platform.md"], approved=True)
        self.assertEqual(r["status"], "ok", r)
        self.assertFalse((self.vault / "memory/products/orion-platform.md").exists())
        target = self._text("memory/products/orion.md")
        self.assertIn("columnar store", target)
        self.assertIn("orion-platform", target)  # alias kept
        self.assertIn("[[orion|orion-platform]]", self._text("journal/2026-11/meet.md"))
        archived = list((self.vault / "archive" / "merged").rglob("orion-platform.md"))
        self.assertEqual(len(archived), 1)
        self.assertIn("tars-superseded-by", archived[0].read_text())

    # --- migration plan: acceptance "20-heading log note" -----------------

    def test_plan_migration_on_twenty_heading_log(self) -> None:
        blocks = "\n".join(f"## Update 2026-{(i % 12) + 1:02d}-{(i % 27) + 1:02d}\nFact {i}.\n" for i in range(20))
        _write(self.vault, "memory/products/log.md",
               "---\ntags: [tars/product]\ntars-summary: s\ntars-staleness: seasonal\ntars-created: 2026-01-01\n"
               "tars-modified: 2026-01-01\ntars-adhoc: 1\n---\n# Log\n## Summary\nA log.\n## Pricing\nold\n" + blocks)
        r = plan_note_migration(vault=self.v, file="memory/products/log.md")
        self.assertEqual(r["status"], "ok", r)
        self.assertEqual(r["dated_block_count"], 20)
        dates = [b["date"] for b in r["dated_blocks"]]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertIn("Commercials", r["template_sections"])
        self.assertIn("tars-adhoc", r["keys_outside_schema"])

    # --- hub, snapshot, timeline, schema ---------------------------------

    def test_refresh_hub_writes_marked_block(self) -> None:
        _write(self.vault, "journal/2026-11/meet.md", "---\ntags: [tars/journal]\n---\nAbout [[orion]].\n")
        r = refresh_hub(vault=self.v, file="memory/products/orion.md")
        self.assertEqual(r["status"], "ok", r)
        text = self._text("memory/products/orion.md")
        self.assertIn(knowledge.HUB_START, text)
        self.assertIn("meet", text.split(knowledge.HUB_START, 1)[1].split(knowledge.HUB_END, 1)[0])

    def test_snapshot_copies_memory(self) -> None:
        r = snapshot_notes(vault=self.v, label="test")
        self.assertEqual(r["status"], "ok", r)
        self.assertTrue((self.vault / r["snapshot"] / "memory" / "products" / "orion.md").is_file())

    def test_entity_timeline_lists_records_only(self) -> None:
        _write(self.vault, "journal/2026-11/meet.md", "---\ntags: [tars/journal]\ntars-date: 2026-11-20\n---\nOrion pricing.\n")
        r = entity_timeline(vault=self.v, query="Orion")
        self.assertEqual(r["status"], "ok", r)
        paths = [e["path"] for e in r["entries"]]
        self.assertIn("journal/2026-11/meet.md", paths)
        self.assertNotIn("memory/products/orion.md", paths)
        self.assertTrue(all(e["nature"] == "record" for e in r["entries"]))

    def test_missing_schema_is_an_error(self) -> None:
        (self.vault / "_system" / "schemas.yaml").unlink()
        r = create_note(vault=self.v, path="memory/people/x.md", frontmatter={"tags": ["tars/person"]}, body="x")
        self.assertEqual(r["status"], "error")
        self.assertIn("schemas.yaml", r["reason"])

    def test_unknown_keys_rejected_and_synonyms_renamed(self) -> None:
        base = {"tags": ["tars/person"], "tars-summary": "s", "tars-staleness": "durable",
                "tars-created": "2026-01-01"}
        r = create_note(vault=self.v, path="memory/people/ann.md", template="person",
                        frontmatter={**base, "tars-modified": "2026-01-01", "tars-made-up": "1"})
        self.assertEqual(r["status"], "error")
        self.assertIn("tars-made-up", r["reason"])
        r = create_note(vault=self.v, path="memory/people/ann.md", template="person",
                        frontmatter={**base, "tars-updated": "2026-02-02"})
        self.assertEqual(r["status"], "ok", r)
        self.assertIn("tars-updated -> tars-modified", r["keys_renamed"])
        r = update_frontmatter(vault=self.v, file="memory/people/ann.md", property="tars-other-made-up", value="1")
        self.assertEqual(r["status"], "error")
        r = update_frontmatter(vault=self.v, file="memory/people/ann.md", property="tars-last-updated", value="2026-03-03")
        self.assertEqual(r["status"], "ok", r)
        fm = read_note(vault=self.v, file="memory/people/ann.md")["frontmatter"]
        self.assertEqual(fm["tars-modified"], "2026-03-03")
        self.assertNotIn("tars-last-updated", fm)

    def test_migrate_keys_plans_then_applies_in_bulk(self) -> None:
        person = ("---\ntags: [tars/person]\ntars-summary: s\ntars-staleness: durable\ntars-created: 2026-01-01\n"
                  "tars-modified: 2026-01-01\ntars-updated: {upd}\ntars-name: {name}\ntars-related: [\"[[orion]]\"]\n"
                  "tars-team: Platform\ntars-v31-note: old\n---\n# {name}\n\n## Summary\nx\n\n## Related\n")
        for i, name in enumerate(["Ann Lee", "Bo Chen", "Cy Diaz"]):
            _write(self.vault, f"memory/people/p{i}.md", person.format(upd=f"2026-0{i + 2}-01", name=name))
        plan = migrate_keys(vault=self.v)
        self.assertEqual(plan["status"], "ok", plan)
        self.assertEqual(plan["plan"]["notes_affected"], 3)
        self.assertEqual(plan["plan"]["renames"], {"tars-updated -> tars-modified": 3})
        rec = {r["key"]: r["recommended"] for r in plan["plan"]["unmapped"]}
        self.assertEqual(rec, {"tars-team": "keep", "tars-v31-note": "drop"})
        self.assertEqual(migrate_keys(vault=self.v, apply=True)["status"], "error")  # needs approval
        r = migrate_keys(vault=self.v, apply=True, approved=True, accept_recommended=True)
        self.assertEqual(r["status"], "ok", r)
        self.assertEqual(r["notes_still_outside_schema"], 0)
        self.assertIn("person.tars-team", r["schema_keys_added"])
        self.assertTrue((self.vault / r["snapshot"] / "memory/people/p0.md").is_file())
        fm = read_note(vault=self.v, file="memory/people/p1.md")["frontmatter"]
        body = read_note(vault=self.v, file="memory/people/p1.md")["body"]
        self.assertEqual(fm["tars-modified"], "2026-03-01")  # newer date wins
        self.assertIn("Bo Chen", fm["aliases"])
        self.assertEqual(fm["tars-team"], "Platform")
        for gone in ("tars-updated", "tars-name", "tars-related", "tars-v31-note"):
            self.assertNotIn(gone, fm)
        self.assertIn("[[orion]]", body.split("## Related", 1)[1])
        # the kept key is now part of the schema, so writes accept it
        r = update_frontmatter(vault=self.v, file="memory/people/p1.md", property="tars-team", value="Data")
        self.assertEqual(r["status"], "ok", r)

    def test_host_auto_memory_follows_setting(self) -> None:
        import json
        self.assertIn("off", repair.host_memory_setting(self.vault))
        cfg = self.vault / ".claude" / "settings.json"
        self.assertIs(json.loads(cfg.read_text())["autoMemoryEnabled"], False)
        self.assertIsNone(repair.host_memory_setting(self.vault))  # idempotent
        cfg.write_text(json.dumps({"autoMemoryEnabled": False, "other": 1}))
        (self.vault / "_system" / "settings.yaml").write_text("memory:\n  host_auto_memory: \"on\"\n")
        self.assertIn("on", repair.host_memory_setting(self.vault))
        self.assertEqual(json.loads(cfg.read_text()), {"autoMemoryEnabled": True, "other": 1})

    def test_doctor_repair_fixes_everything_safe(self) -> None:
        (self.vault / "_system" / "schemas.yaml").unlink()
        _write(self.vault, "memory/products/orion.md.bak", "old")
        _write(self.vault, "memory/people/ann.md",
               "---\ntags: [tars/person]\ntars-summary: s\ntars-staleness: durable\ntars-created: 2026-01-01\n"
               "tars-updated: 2026-05-01\n---\n# Ann\n")
        r = runtime_info(vault=self.v, repair=True)
        self.assertEqual(r["status"], "ok", r)
        joined = " ".join(r["repairs"])
        for expected in ("restored _system/schemas.yaml", "stray backup"):
            self.assertIn(expected, joined)
        self.assertTrue((self.vault / "_system" / "schemas.yaml").is_file())
        self.assertEqual(list(self.vault.rglob("*.bak")), [])
        # Repair never rewrites notes: the synonym is reported, not renamed.
        self.assertNotIn("renamed", joined)
        fm = read_note(vault=self.v, file="memory/people/ann.md")["frontmatter"]
        self.assertEqual(fm.get("tars-updated"), "2026-05-01")
        keys = [c for c in r["checks"] if c["check"] == "schema_keys"]
        self.assertEqual(keys[0]["status"], "warning", keys)
        self.assertIn("approved=true", keys[0]["message"])
        # The owner-approved migration renames it.
        from tars_vault.tools.migrate_keys import migrate_keys
        out = migrate_keys(vault=self.v, apply=True, approved=True)
        self.assertEqual(out["applied"]["renamed"], 1, out)
        fm = read_note(vault=self.v, file="memory/people/ann.md")["frontmatter"]
        self.assertEqual(fm.get("tars-modified"), "2026-05-01")

    def test_create_from_template_living_note(self) -> None:
        r = create_note(vault=self.v, path="memory/people/bo.md", template="person",
                        frontmatter={"tags": ["tars/person"], "tars-summary": "s", "tars-staleness": "durable",
                                     "tars-created": "2026-01-01", "tars-modified": "2026-01-01"})
        self.assertEqual(r["status"], "ok", r)
        note = read_note(vault=self.v, file="memory/people/bo.md")
        self.assertIn("## Role and responsibilities", note["body"])
        self.assertIn("tars-last-confirmed", note["frontmatter"])


if __name__ == "__main__":
    os.environ.pop("TARS_VAULT_PATH", None)
    unittest.main(verbosity=2)
