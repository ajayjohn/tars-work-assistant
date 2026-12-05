"""scan_secrets — Classify content against _system/guardrails.yaml patterns.

Every pattern belongs to one of two classes:

- ``credential``: secrets and identifiers that must never be stored (the
  guardrails ``block_patterns``, plus built-in checks for payment card numbers,
  card security codes and tax ids that apply even when the workspace's
  guardrails file predates them). This answers "is a real secret stored?".
- ``flagged_content``: sensitive topics (``warn_patterns`` and
  ``negative_sentiment_patterns``: health, pay, legal, people judgements). These
  are ordinary words; they go to the flagged-content review, not the secrets
  question.

Arguments:
  vault:   required.
  content: string to classify. Can be a note body, a task title, anything a
           write-path skill is about to persist.
  path:    instead of content: a workspace-relative file or folder to scan, or
           "." for the whole workspace (memory, journal, contexts, inbox,
           archive). Lint and the weekly review use this.
  class:   with path: ``credential``, ``flagged_content`` or ``all`` (default).

Returns:
  content: {status: ok, classification: "clean" | "warn" | "block",
            hits: [{severity, class, name, pattern, sample}], total: N}
  path:    {status: ok, classification, files_scanned, total, by_class,
            hits: [{file, line, severity, class, name}]}; never the matched text.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .. import _common

CREDENTIAL = "credential"
FLAGGED = "flagged_content"

# Built-in identifier checks: added when the workspace's guardrails file has no
# entry of the same name. ``card_number`` matches are confirmed with the Luhn
# checksum, so order numbers and phone numbers do not count.
BUILTIN = [
    ("card_number", r"(?<![\d-])(?:\d[ -]?){12,18}\d(?![\d-])"),
    ("card_security_code", r"(?i)\b(?:cvv2?|cvc2?|csc|card security code|security code)\s*[:=#]?\s*\d{3,4}\b"),
    ("tax_id", r"(?i)\b(?:ein|fein|tin|tax\s*id(?:entification)?(?:\s*(?:number|no\.?))?)\s*[:=#]?\s*\d{2}-?\d{7}\b"),
    ("ssn", r"\b\d{3}-\d{2}-\d{4}\b"),
]

SCAN_DIRS = ("memory", "journal", "contexts", "inbox", "archive")
SCAN_SUFFIXES = (".md", ".txt", ".yaml", ".yml", ".json", ".csv")


def _luhn(digits: str) -> bool:
    if not 13 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _rules(vault: Path) -> list[dict[str, Any]]:
    """[{name, class, severity, rx}] from guardrails.yaml plus the built-ins."""
    path = vault / "_system" / "guardrails.yaml"
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            data = _common.parse_simple_yaml(path.read_text(encoding="utf-8")) or {}
        except (OSError, UnicodeDecodeError):
            data = {}
    rules: list[dict[str, Any]] = []
    sections = (("block_patterns", "block", CREDENTIAL), ("warn_patterns", "warn", FLAGGED),
                ("negative_sentiment_patterns", "warn", FLAGGED))
    for key, severity, klass in sections:
        entries = data.get(key) if isinstance(data, dict) else None
        for n, entry in enumerate(entries if isinstance(entries, list) else []):
            if not isinstance(entry, dict) or not entry.get("pattern"):
                continue
            name = str(entry.get("name") or "").strip()
            if not name:
                name = f"negative_{entry.get('category')}" if entry.get("category") else f"{key[:-9]}_{n + 1}"
            try:
                rules.append({"name": name, "class": klass, "severity": severity, "rx": re.compile(str(entry["pattern"]))})
            except re.error:
                continue
    have = {r["name"] for r in rules}
    for name, pattern in BUILTIN:
        if name not in have:
            rules.append({"name": name, "class": CREDENTIAL, "severity": "block", "rx": re.compile(pattern)})
    return rules


def _matches(rule: dict[str, Any], text: str):
    for m in rule["rx"].finditer(text):
        if rule["name"] == "card_number" and not _luhn(re.sub(r"\D", "", m.group(0))):
            continue
        yield m


def scan_path(vault: Path, rel: str, klass: str = "all") -> dict[str, Any]:
    """Scan a workspace file or folder (or "." for the whole workspace) and
    return locations only, never the matched text."""
    root = (vault / rel).resolve() if rel not in ("", ".") else vault.resolve()
    try:
        root.relative_to(vault.resolve())
    except ValueError:
        return {"error": "path must be inside the workspace"}
    if klass not in ("all", CREDENTIAL, FLAGGED):
        return {"error": f"class must be all, {CREDENTIAL} or {FLAGGED}"}
    if rel in ("", "."):
        files = [p for d in SCAN_DIRS if (vault / d).is_dir() for p in (vault / d).rglob("*")]
    elif root.is_dir():
        files = list(root.rglob("*"))
    elif root.is_file():
        files = [root]
    else:
        return {"error": f"no such file or folder: {rel}"}
    rules = [r for r in _rules(vault) if klass == "all" or r["class"] == klass]
    hits: list[dict[str, Any]] = []
    by_class = {CREDENTIAL: 0, FLAGGED: 0}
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
        for rule in rules:
            for m in _matches(rule, text):
                hits.append({"file": rel_path, "line": text.count("\n", 0, m.start()) + 1,
                             "severity": rule["severity"], "class": rule["class"], "name": rule["name"]})
                by_class[rule["class"]] += 1
    worst = "block" if by_class[CREDENTIAL] else ("warn" if by_class[FLAGGED] else "clean")
    return {"classification": worst, "files_scanned": scanned, "hits": hits, "total": len(hits),
            "by_class": by_class, "class": klass}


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
        result = scan_path(vault_p, path, str(kwargs.get("class") or "all"))
        if "error" in result:
            return _common.error(result["error"])
        return _common.ok(**result)
    if not isinstance(content, str):
        return _common.error("pass 'content' (str) or 'path' (workspace-relative, \".\" for all)")

    hits: list[dict[str, Any]] = []
    worst = "clean"
    for rule in _rules(vault_p):
        for m in _matches(rule, content):
            sample = m.group(0)
            if len(sample) > 80:
                sample = sample[:77] + "..."
            hits.append({"severity": rule["severity"], "class": rule["class"], "name": rule["name"],
                         "pattern": rule["rx"].pattern, "sample": sample})
            if rule["severity"] == "block":
                worst = "block"
            elif worst != "block":
                worst = "warn"
    return _common.ok(classification=worst, hits=hits, total=len(hits))
