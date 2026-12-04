"""scan_secrets — Classify content against _system/guardrails.yaml patterns.

Wraps scripts/scan-secrets.py when available; falls back to an in-process
scan using the same guardrails.yaml patterns.

Arguments:
  vault:   required.
  content: string to classify. Can be a note body, a task title, anything a
           write-path skill is about to persist.
  path:    instead of content: a workspace-relative file or folder to scan, or
           "." for the whole workspace (memory, journal, contexts, inbox,
           archive). Lint uses this.

Returns:
  content: {status: ok, classification: "clean" | "warn" | "block",
            hits: [{severity, name, pattern, sample}], total: N}
  path:    {status: ok, classification, files_scanned, total,
            hits: [{file, line, severity, name}]}; never the matched text.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .. import _common


def _load_patterns(vault: Path) -> dict[str, list[dict]]:
    path = vault / "_system" / "guardrails.yaml"
    if not path.is_file():
        return {"block": [], "warn": []}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {"block": [], "warn": []}
    buckets: dict[str, list[dict]] = {"block": [], "warn": []}
    current: str | None = None
    for raw in text.split("\n"):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped in ("block_patterns:", "warn_patterns:"):
            current = "block" if "block" in stripped else "warn"
            continue
        # New list item — may carry name (and optionally pattern) on same line.
        list_item = re.match(r"^\s+-\s*(.*)$", raw)
        if list_item and current:
            rest = list_item.group(1)
            name_match = re.search(r"name:\s*([^,\n]+?)\s*(?:,|$)", rest)
            pat_match = re.search(r"pattern:\s*(.+?)\s*$", rest)
            name = (
                name_match.group(1).strip().strip('"').strip("'")
                if name_match
                else ""
            )
            pattern = None
            if pat_match:
                pattern = pat_match.group(1).strip().strip('"').strip("'")
            buckets[current].append({"name": name, "pattern": pattern})
            continue
        # Indented continuation line (pattern: on its own)
        cont = re.match(r"^\s+(name|pattern):\s*(.+?)\s*$", raw)
        if cont and current and buckets[current]:
            key = cont.group(1)
            val = cont.group(2).strip().strip('"').strip("'")
            buckets[current][-1][key] = val
    # Drop entries missing a pattern
    for k in buckets:
        buckets[k] = [e for e in buckets[k] if e.get("pattern")]
    return buckets


SCAN_DIRS = ("memory", "journal", "contexts", "inbox", "archive")
SCAN_SUFFIXES = (".md", ".txt", ".yaml", ".yml", ".json", ".csv")


def _compiled(vault: Path) -> list[tuple[str, str, re.Pattern]]:
    out = []
    patterns = _load_patterns(vault)
    for sev in ("block", "warn"):
        for entry in patterns.get(sev, []):
            try:
                out.append((sev, entry.get("name", ""), re.compile(entry["pattern"])))
            except re.error:
                continue
    return out


def scan_path(vault: Path, rel: str) -> dict[str, Any]:
    """Scan a workspace file or folder (or "." for the whole workspace) and
    return locations only, never the matched text."""
    root = (vault / rel).resolve() if rel not in ("", ".") else vault.resolve()
    try:
        root.relative_to(vault.resolve())
    except ValueError:
        return {"error": "path must be inside the workspace"}
    if rel in ("", "."):
        files = [p for d in SCAN_DIRS if (vault / d).is_dir() for p in (vault / d).rglob("*")]
    elif root.is_dir():
        files = list(root.rglob("*"))
    elif root.is_file():
        files = [root]
    else:
        return {"error": f"no such file or folder: {rel}"}
    rules = _compiled(vault)
    hits: list[dict[str, Any]] = []
    worst = "clean"
    scanned = 0
    for path in sorted(files):
        if not path.is_file() or path.name.startswith(".") or path.suffix.lower() not in SCAN_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        rel_path = str(path.resolve().relative_to(vault.resolve())).replace("\\", "/")
        for sev, name, rx in rules:
            for m in rx.finditer(text):
                hits.append({"file": rel_path, "line": text.count("\n", 0, m.start()) + 1,
                             "severity": sev, "name": name})
                worst = "block" if sev == "block" else (worst if worst == "block" else "warn")
    return {"classification": worst, "files_scanned": scanned, "hits": hits, "total": len(hits)}


def scan_secrets(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    content = kwargs.get("content")
    path = kwargs.get("path")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    if isinstance(path, str) and content is None:
        result = scan_path(vault_p, path)
        if "error" in result:
            return _common.error(result["error"])
        return _common.ok(**result)
    if not isinstance(content, str):
        return _common.error("pass 'content' (str) or 'path' (workspace-relative, \".\" for all)")

    patterns = _load_patterns(vault_p)
    hits: list[dict[str, Any]] = []
    worst = "clean"
    for sev in ("block", "warn"):
        for entry in patterns.get(sev, []):
            pat = entry.get("pattern")
            if not pat:
                continue
            try:
                rx = re.compile(pat)
            except re.error:
                continue
            for m in rx.finditer(content):
                sample = m.group(0)
                if len(sample) > 80:
                    sample = sample[:77] + "..."
                hits.append({
                    "severity": sev,
                    "name": entry.get("name", ""),
                    "pattern": pat,
                    "sample": sample,
                })
                if sev == "block":
                    worst = "block"
                elif worst != "block":
                    worst = "warn"

    return _common.ok(classification=worst, hits=hits, total=len(hits))
