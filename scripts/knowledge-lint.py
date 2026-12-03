#!/usr/bin/env python3
"""Knowledge-model lint for a TARS workspace (read-only, stdlib only).

Checks (spec: living notes and records):
  dated_headings       living notes that contain dated headings or update logs
  duplicate_subjects   more than one living note answering to the same name
  unknown_keys         tars- keys outside the note's schema
  stale_index          indexed notes missing from, or newer than, the search index
  stray_backups        .bak files outside _system/backups/, and backups past retention
  unconfirmed          living notes not confirmed within their staleness tier
  missing_schema       _system/schemas.yaml is missing (error)

Usage: knowledge-lint.py --vault PATH [--json] [--check NAME[,NAME]]
Exit code 0 when nothing is an error, 1 otherwise.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKIP_PARTS = {".git", ".obsidian", ".claude", ".trash", "_system", "node_modules"}
INDEXED_PREFIXES = ("memory/", "journal/", "contexts/", "archive/transcripts/")
BACKUP_DIR = "_system/backups"
BACKUP_KEEP = 3
BACKUP_MAX_DAYS = 90
HUB_START = "<!-- tars:hub -->"
HUB_END = "<!-- tars:hub:end -->"
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_TEXT_RE = re.compile(
    r"(\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b" + _MONTH + r"\s+\d{1,2},?\s+\d{4}\b|\b\d{1,2}\s+" + _MONTH + r"\s+\d{4}\b)",
    re.IGNORECASE,
)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
UNIVERSAL_KEYS = {"tars-nature", "tars-last-confirmed", "tars-as-of", "tars-superseded-by", "tars-supersedes",
                  "tars-created", "tars-modified", "tars-archive-exempt", "tars-archived-at", "tars-archived-reason"}
CHECKS = ("missing_schema", "dated_headings", "duplicate_subjects", "unknown_keys", "stale_index",
          "stray_backups", "unconfirmed")


def _load_schema_module():
    spec = importlib.util.spec_from_file_location("tars_validate_schema", HERE / "validate-schema.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _settings_days(vault: Path) -> dict[str, int]:
    """staleness.fresh_days / stale_days from _system/settings.yaml, else defaults."""
    out = {"fresh": 30, "stale": 90}
    try:
        lines = (vault / "_system" / "settings.yaml").read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    in_block = False
    for line in lines:
        flat = re.match(r"^staleness\.(fresh|stale)_days\s*:\s*(\d+)", line)
        if flat:
            out[flat.group(1)] = int(flat.group(2))
            continue
        if re.match(r"^staleness\s*:\s*$", line):
            in_block = True
            continue
        if in_block:
            if line and not line[0].isspace():
                in_block = False
                continue
            hit = re.match(r"^\s+(fresh|stale)_days\s*:\s*(\d+)", line)
            if hit:
                out[hit.group(1)] = int(hit.group(2))
    return out


def nature(rel: str, fm: dict) -> str:
    explicit = str(fm.get("tars-nature") or "").strip().lower()
    if explicit in ("living", "record"):
        return explicit
    tags = fm.get("tags") or []
    tags = [tags] if isinstance(tags, str) else tags
    if "tars/decision" in tags or rel.startswith("memory/decisions/"):
        return "record"
    return "living" if rel.startswith("memory/") else "record"


def iter_notes(vault: Path):
    for md in sorted(vault.rglob("*.md")):
        rel = md.relative_to(vault).as_posix()
        if set(rel.split("/")[:-1]) & SKIP_PARTS:
            continue
        yield md, rel


def dated_headings(body: str) -> list[str]:
    out, in_hub = [], False
    for line in body.splitlines():
        s = line.strip()
        if s == HUB_START:
            in_hub = True
            continue
        if s == HUB_END:
            in_hub = False
            continue
        if in_hub:
            continue
        m = HEADING_RE.match(line)
        if m and DATE_TEXT_RE.search(m.group(2)) and m.group(2).strip().lower() != "milestones":
            out.append(s)
    return out


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(name).lower()).strip()


def _parse_day(value) -> date | None:
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def run(vault: Path, wanted: set[str]) -> dict:
    vs = _load_schema_module()
    findings: list[dict] = []

    def add(check, severity, path, message, **extra):
        findings.append({"check": check, "severity": severity, "path": path, "message": message, **extra})

    schemas, err = vs.load_schemas(str(vault))
    if schemas is None and "missing_schema" in wanted:
        add("missing_schema", "error", "_system/schemas.yaml", err or "schemas.yaml missing")
    schemas = schemas or {}

    notes = []
    for md, rel in iter_notes(vault):
        try:
            text = md.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        fm, _ = vs.parse_frontmatter(str(md))
        fm = fm or {}
        m = re.match(r"^---\s*\n.*?\n---\s*\n?", text, re.DOTALL)
        body = text[m.end():] if m else text
        notes.append((md, rel, fm, body, nature(rel, fm)))

    today = date.today()
    days = _settings_days(vault)
    names: dict[str, list[str]] = {}

    for md, rel, fm, body, nat in notes:
        if nat == "living" and "dated_headings" in wanted:
            hits = dated_headings(body)
            if hits:
                add("dated_headings", "warning", rel, f"{len(hits)} dated heading(s) in a living note; run maintain migrate-memory",
                    headings=hits[:5])
        if nat == "living":
            aliases = fm.get("aliases") or []
            aliases = [aliases] if isinstance(aliases, str) else aliases
            for name in {_norm(md.stem), _norm(fm.get("title") or ""), *(_norm(a) for a in aliases)}:
                if name:
                    names.setdefault(name, []).append(rel)
        if "unknown_keys" in wanted and schemas:
            stype = vs.detect_schema_type(fm, schemas) if fm.get("tags") else None
            schema = schemas.get(stype) or {} if stype else {}
            if schema:
                allowed = set(schema.get("required_properties") or []) | set(schema.get("optional_properties") or [])
                extra = sorted(k for k in fm if str(k).startswith("tars-") and k not in allowed and k not in UNIVERSAL_KEYS)
                if extra:
                    add("unknown_keys", "warning", rel, f"keys outside the {stype} schema: {', '.join(extra)}; resolve all at once with migrate_keys", keys=extra)
        if nat == "living" and "unconfirmed" in wanted:
            tier = str(fm.get("tars-staleness") or "seasonal").strip().lower()
            limit = {"transient": days["fresh"], "seasonal": days["stale"]}.get(tier)
            if limit is not None:
                seen = _parse_day(fm.get("tars-last-confirmed")) or _parse_day(fm.get("tars-modified"))
                if seen is None or (today - seen).days > limit:
                    age = "never confirmed" if seen is None else f"last confirmed {seen.isoformat()}"
                    add("unconfirmed", "info", rel, f"{tier} living note {age} (tier limit {limit} days)")

    if "duplicate_subjects" in wanted:
        reported = set()
        for name, rels in sorted(names.items()):
            uniq = sorted(set(rels))
            key = tuple(uniq)
            if len(uniq) > 1 and key not in reported:
                reported.add(key)
                add("duplicate_subjects", "warning", uniq[0], f"{len(uniq)} living notes answer to '{name}'; run maintain consolidate",
                    notes=uniq)

    if "stale_index" in wanted:
        db = vault / "_system" / "search.db"
        if db.is_file():
            indexed: set[str] = set()
            try:
                con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
                try:
                    for table in ("fts_notes", "chunks"):
                        try:
                            indexed |= {str(r[0]) for r in con.execute(f"SELECT DISTINCT path FROM {table}")}
                        except sqlite3.Error:
                            continue
                finally:
                    con.close()
            except sqlite3.Error:
                pass
            stamp = db.stat().st_mtime
            missing, newer = [], []
            for md, rel, _fm, _b, _n in notes:
                if not rel.startswith(INDEXED_PREFIXES):
                    continue
                if indexed and rel not in indexed:
                    missing.append(rel)
                elif md.stat().st_mtime > stamp + 1:
                    newer.append(rel)
            if missing or newer:
                add("stale_index", "warning", "_system/search.db",
                    f"search index behind: {len(missing)} note(s) missing, {len(newer)} edited since the last index write",
                    missing=missing[:20], newer=newer[:20])
        else:
            add("stale_index", "info", "_system/search.db", "no search index yet; maintain builds it")

    if "stray_backups" in wanted:
        for bak in sorted(vault.rglob("*.bak")):
            rel = bak.relative_to(vault).as_posix()
            if rel.startswith(BACKUP_DIR + "/") or ".git/" in rel:
                continue
            add("stray_backups", "warning", rel, "stray backup outside _system/backups/")
        root = vault / BACKUP_DIR
        if root.is_dir():
            cutoff = datetime.now() - timedelta(days=BACKUP_MAX_DAYS)
            groups: dict[Path, list[Path]] = {}
            for f in root.rglob("*.md"):
                if "snapshots" in f.relative_to(root).parts[:1]:
                    continue
                groups.setdefault(f.parent, []).append(f)
            for parent, files in sorted(groups.items()):
                files.sort()
                old = [f for f in files if datetime.fromtimestamp(f.stat().st_mtime) < cutoff]
                over = max(0, len(files) - BACKUP_KEEP)
                if old or over:
                    add("stray_backups", "info", parent.relative_to(vault).as_posix(),
                        f"{len(files)} backup(s), {len(old)} older than {BACKUP_MAX_DAYS} days; retention keeps {BACKUP_KEEP}")

    errors = sum(1 for f in findings if f["severity"] == "error")
    summary: dict[str, int] = {}
    for f in findings:
        summary[f["check"]] = summary.get(f["check"], 0) + 1
    return {"status": "ok" if not errors else "error", "vault": str(vault), "checks": sorted(wanted),
            "summary": summary, "errors": errors, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vault", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", default="all", help="comma list of: " + ", ".join(CHECKS))
    args = ap.parse_args(argv)
    vault = Path(args.vault).expanduser().resolve()
    if not vault.is_dir():
        print(json.dumps({"status": "error", "error": f"not a directory: {vault}"}))
        return 1
    wanted = set(CHECKS) if args.check == "all" else {c.strip() for c in args.check.split(",") if c.strip()}
    unknown = wanted - set(CHECKS)
    if unknown:
        print(json.dumps({"status": "error", "error": f"unknown checks: {sorted(unknown)}"}))
        return 1
    result = run(vault, wanted)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for f in result["findings"]:
            print(f"[{f['severity']}] {f['check']}: {f['path']} — {f['message']}")
        print(f"{len(result['findings'])} finding(s), {result['errors']} error(s)")
    return 0 if result["errors"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
