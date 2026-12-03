#!/usr/bin/env python3
"""Schema upgrade repair: an existing workspace gets the installed seed's types
and rules, keeps its own additions, and drops what older seeds shipped."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "mcp" / "tars-vault" / "src"))

from tars_vault import repair  # noqa: E402
from tars_vault.validators import _parse_schemas_yaml  # noqa: E402

SEED = """# seed header
person:
  required_tags: [tars/person]
  required_properties:
    - tars-summary
  optional_properties:
    - aliases
  property_rules:
    tars-staleness:
      enum: [fresh, aging]

focus-area:
  required_tags: [tars/focus-area]
  required_properties:
    - tars-summary
  property_rules: {}
"""

OLD = """person:
  required_tags: [tars/person]
  required_properties:
    - tars-summary
    - tars-health
  optional_properties:
    - aliases
    - tars-pronouns
  property_rules:
    tars-staleness:
      enum: [fresh, aging, archived, legacy-value]

custom-thing:
  required_tags: [tars/custom-thing]
  required_properties:
    - tars-summary
"""

SHIPPED = {"person.tars-summary", "person.aliases", "person.tars-health",
           "person.tars-staleness=fresh", "person.tars-staleness=aging", "person.tars-staleness=legacy-value"}


class SchemaUpgradeTests(unittest.TestCase):
    def test_merge_keeps_user_additions_and_drops_retired_entries(self) -> None:
        text, kept = repair.merge_schema_text(SEED, OLD, SHIPPED)
        merged = _parse_schemas_yaml(text)
        self.assertIn("focus-area", merged)
        self.assertIn("custom-thing", merged)
        person = merged["person"]
        self.assertIn("tars-pronouns", person["optional_properties"])
        self.assertNotIn("tars-health", person.get("required_properties", []) + person.get("optional_properties", []))
        self.assertEqual(person["property_rules"]["tars-staleness"]["enum"], ["fresh", "aging", "archived"])
        self.assertTrue(text.startswith("# seed header"))
        self.assertEqual(sorted(kept), sorted(["person.tars-pronouns", "person.tars-staleness=archived", "custom-thing"]))

    def test_upgrade_writes_once_with_backup_and_log(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="tars-schema-"))
        try:
            (tmp / "_system").mkdir()
            (tmp / "_system" / "schemas.yaml").write_text(OLD, encoding="utf-8")
            first = repair.upgrade_schema(tmp)
            self.assertIn("new types", first or "")
            self.assertIsNone(repair.upgrade_schema(tmp))
            self.assertTrue(list((tmp / "_system" / "backups").rglob("schemas*")))
            log = "".join(p.read_text() for p in (tmp / "_system" / "changelog").glob("*.md"))
            self.assertIn("schemas.yaml", log)
            seed = _parse_schemas_yaml(repair.SCHEMA_SEED.read_text(encoding="utf-8"))
            self.assertTrue(set(seed) <= set(_parse_schemas_yaml((tmp / "_system" / "schemas.yaml").read_text())))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_current_seed_is_a_no_op(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="tars-schema-"))
        try:
            (tmp / "_system").mkdir()
            shutil.copy2(repair.SCHEMA_SEED, tmp / "_system" / "schemas.yaml")
            self.assertIsNone(repair.upgrade_schema(tmp))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
