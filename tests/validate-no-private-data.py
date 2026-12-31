#!/usr/bin/env python3
"""validate-no-private-data — keep personal and organisation data out of the repo.

Fails on:
  * email addresses outside reserved example domains (RFC 2606 / 6761),
  * absolute user paths (/Users/<name>/, /home/<name>/, C:\\Users\\<name>\\),
  * opaque connector-style identifiers (UUIDs, record/base ids),
  * provider names in skills, commands, hooks, templates and helper code
    outside the provider catalog,
  * any term in an optional, untracked local denylist, in files, and in the
    messages and author or committer addresses of commits not yet on origin/main.

A term in the current branch name is a warning, because GitHub keeps the name of
a pull request's branch for good. With `--branch` it is a failure: check the name
you are about to publish.

The denylist is one term per line (case-insensitive, `#` comments allowed) in
`.tars-private-denylist` at the repository root (gitignored) or at the path in
`TARS_PRIVATE_DENYLIST`. Each contributor keeps their own; never commit it.

Usage:
  python3 tests/validate-no-private-data.py              # scan tracked + new files
  python3 tests/validate-no-private-data.py --root DIR   # scan every file under DIR
  python3 tests/validate-no-private-data.py --commits RANGE  # check this commit range instead
  python3 tests/validate-no-private-data.py --branch NAME    # also check a branch name to publish
  python3 tests/validate-no-private-data.py --pr-text FILE   # also check pull request or release text
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF = Path(__file__).resolve()

TEXT_SUFFIXES = {
    ".md", ".py", ".sh", ".yaml", ".yml", ".json", ".toml", ".txt", ".base",
    ".canvas", ".cfg", ".ini", ".html", ".css", ".js", "",
}
SKIP_PARTS = {".git", ".dev", "__pycache__", "node_modules", "tars-cowork-plugin", ".venv"}

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)\b")
RESERVED_DOMAINS = re.compile(
    r"(^|\.)(example\.(com|org|net)|example|test|invalid|localhost)$", re.IGNORECASE
)
# Addresses that are tool identities, not people.
ALLOWED_EMAILS = {"noreply@anthropic.com"}

USER_PATH_RE = re.compile(r"(/Users/|/home/|C:\\\\?Users\\\\?)([A-Za-z0-9._-]+)")
PLACEHOLDER_USERS = {
    "you", "your-name", "yourname", "username", "user", "me", "example", "name",
    "alex", "runner", "shared", "jane", "dev", "x",
}

UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)
RECORD_ID_RE = re.compile(r"\b(app|tbl|fld|viw|rec|sel|usr|wsp)[A-Za-z0-9]{14}\b")
FAKE_UUID_PREFIX = "00000000-"

# Provider names that must not appear in behaviour files. Case-sensitive where
# the name is also an ordinary word.
PROVIDER_PATTERNS = [
    r"\bApple (Calendar|Reminders|Notes)\b", r"\bapple[-_](calendar|reminders)\b",
    r"\bOutlook\b", r"\bMicrosoft 365\b", r"\bmicrosoft[-_]365\b", r"\bM365\b", r"\bOffice 365\b",
    r"\bMicrosoft Teams\b", r"\bMS Teams\b", r"\bTeams (chat|meeting|transcript)s?\b",
    r"\bSharePoint\b", r"\bOneDrive\b", r"\bZoom\b", r"\bSlack\b", r"\bGmail\b",
    r"\bGoogle (Calendar|Drive|Docs|Meet|Workspace)\b", r"\bFireflies\b", r"\bOtter(\.ai)?\b",
    r"\bGranola\b", r"\bMinutes\.app\b", r"\bminutes-app\b", r"\bFathom\b", r"\bGong\b",
    r"\bWebex\b", r"\bAirtable\b", r"\bairtable\b", r"\bNotion\b", r"\bConfluence\b",
    r"\bJira\b", r"\bAsana\b", r"\bTodoist\b", r"\bTrello\b", r"\bClickUp\b", r"\bmonday\.com\b",
    r"\bHubSpot\b", r"\bSalesforce\b", r"\bFigma\b", r"\bSnowflake\b", r"\bBigQuery\b",
    r"\bDatabricks\b", r"\bPendo\b", r"\bAmplitude\b", r"\bMixpanel\b", r"\bDatadog\b",
    r"\bPagerDuty\b", r"\bDropbox\b", r"\biCloud\b", r"\bTana\b",
]
PROVIDER_RE = re.compile("|".join(PROVIDER_PATTERNS))
PROVIDER_SCOPES = ("skills/", "commands/", "hooks/", "templates/", "mcp/tars-vault/src/", "_views/", "CLAUDE.md")
# Files where provider names are the point: the catalog, secret-scanning
# patterns (token formats), and the Obsidian helper skills.
PROVIDER_ALLOWED_FILES = {
    "mcp/tars-vault/src/tars_vault/data/provider-catalog.yaml",
    "templates/system/guardrails.yaml",
}

LINE_ALLOW_MARKER = "tars:allow-private-data"


def author_identity() -> tuple[set[str], set[str]]:
    """Author name/email/handle from plugin.json; allowed only in attribution."""
    try:
        data = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set(), set()
    author = data.get("author") or {}
    names = {str(author.get("name") or "")} - {""}
    emails = {str(author.get("email") or "")} - {""}
    return names, emails


ATTRIBUTION_FILES = {
    ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json",
    "mcp/tars-vault/pyproject.toml", "LICENSE",
}
ATTRIBUTION_LINE = re.compile(r"Copyright \d{4} |github\.com/|Required Notice|`author` field|\"author\"")


def denylist_path() -> Path:
    return Path(os.environ.get("TARS_PRIVATE_DENYLIST") or ROOT / ".tars-private-denylist").resolve()


def load_denylist() -> list[str]:
    path = denylist_path()
    if not path.is_file():
        return []
    terms = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if len(line) >= 2:
            terms.append(line)
    return terms


def candidate_files(root: Path, use_git: bool) -> list[Path]:
    files: list[Path] = []
    if use_git:
        try:
            out = subprocess.run(
                ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                cwd=root, capture_output=True, check=True,
            ).stdout.decode("utf-8", "replace")
            files = [root / p for p in out.split("\0") if p]
        except (OSError, subprocess.CalledProcessError):
            use_git = False
    if not use_git:
        files = [p for p in root.rglob("*") if p.is_file()]
    out_files = []
    for path in files:
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_PARTS for part in rel_parts) or not path.is_file():
            continue
        if path.resolve() in (SELF, denylist_path()) or path.name == ".tars-private-denylist":
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        out_files.append(path)
    return sorted(out_files)


def scan(root: Path, use_git: bool = True) -> list[str]:
    names, emails = author_identity()
    denylist = [
        (t, re.compile(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])", re.IGNORECASE))
        for t in load_denylist()
    ]
    author_tokens = {tok.lower() for name in names for tok in name.split()}
    findings: list[str] = []
    for path in candidate_files(root, use_git):
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        attribution_file = rel in ATTRIBUTION_FILES
        provider_scope = rel.startswith(PROVIDER_SCOPES) and rel not in PROVIDER_ALLOWED_FILES
        for lineno, line in enumerate(text.splitlines(), 1):
            if LINE_ALLOW_MARKER in line:
                continue
            where = f"{rel}:{lineno}"
            attribution_ok = attribution_file or bool(ATTRIBUTION_LINE.search(line))
            for match in EMAIL_RE.finditer(line):
                addr = match.group(0)
                if RESERVED_DOMAINS.search(match.group(1)) or addr in ALLOWED_EMAILS:
                    continue
                if addr in emails and attribution_ok:
                    continue
                findings.append(f"{where}: email address {addr!r} outside reserved example domains")
            for match in USER_PATH_RE.finditer(line):
                user = match.group(2).lower()
                if user in PLACEHOLDER_USERS or user.startswith(("<", "$", "{", "%")):
                    continue
                findings.append(f"{where}: absolute user path {match.group(0)!r}")
            for match in UUID_RE.finditer(line):
                if not match.group(0).startswith(FAKE_UUID_PREFIX):
                    findings.append(f"{where}: opaque identifier {match.group(0)!r} (use 00000000-… for fixtures)")
            for match in RECORD_ID_RE.finditer(line):
                findings.append(f"{where}: record-style identifier {match.group(0)!r}")
            if provider_scope:
                for match in PROVIDER_RE.finditer(line):
                    findings.append(f"{where}: provider name {match.group(0)!r} outside the provider catalog")
            if names and not attribution_ok:
                for name in names:
                    if name.lower() in line.lower():
                        findings.append(f"{where}: author name outside attribution lines")
            for term, pattern in denylist:
                if pattern.search(line):
                    if attribution_ok and term.lower() in author_tokens | {n.lower() for n in names}:
                        continue
                    findings.append(f"{where}: local denylist term {term!r}")
    return findings


def scan_text(label: str, text: str) -> list[str]:
    """Denylist terms and real email addresses in text that becomes public outside the files."""
    names, _ = author_identity()
    author_tokens = {tok.lower() for name in names for tok in name.split()} | {n.lower() for n in names}
    findings = [
        f"{label}: local denylist term {term!r}" for term in load_denylist()
        if term.lower() not in author_tokens
        and re.search(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", text, re.IGNORECASE)
    ]
    for match in EMAIL_RE.finditer(text):
        if not RESERVED_DOMAINS.search(match.group(1)) and match.group(0) not in ALLOWED_EMAILS \
                and not match.group(1).endswith("noreply.github.com"):
            findings.append(f"{label}: email address {match.group(0)!r}")
    return findings


def current_branch() -> str:
    try:
        return subprocess.run(["git", "branch", "--show-current"], cwd=ROOT, capture_output=True,
                              check=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def scan_commits(commit_range: str) -> list[str]:
    """Denylist terms in commit messages and in author or committer addresses."""
    names, _ = author_identity()
    author_tokens = {tok.lower() for name in names for tok in name.split()}
    terms = [t for t in load_denylist() if t.lower() not in author_tokens]
    if not terms:
        return []
    try:
        log = subprocess.run(
            ["git", "log", "-z", "--format=%h%n%ae%n%ce%n%B", commit_range, "--"],
            cwd=ROOT, capture_output=True, check=True,
        ).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.CalledProcessError):
        return []  # no such range here, e.g. a shallow clone
    findings = []
    for record in filter(None, log.split("\0")):
        commit, author, committer, message = (record.lstrip("\n").split("\n", 3) + [""] * 3)[:4]
        for where, text in (("author address", author), ("committer address", committer), ("message", message)):
            for term in terms:
                if re.search(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", text, re.IGNORECASE):
                    findings.append(f"commit {commit}: local denylist term {term!r} in {where}")
    return findings


def main(argv: list[str]) -> int:
    root = ROOT
    use_git = True
    commit_range = argv[argv.index("--commits") + 1] if "--commits" in argv else "origin/main..HEAD"
    if "--root" in argv:
        root = Path(argv[argv.index("--root") + 1]).resolve()
        use_git = False
    findings = scan(root, use_git)
    if use_git:
        findings += scan_commits(commit_range)
    if "--branch" in argv:
        findings += scan_text("branch name", argv[argv.index("--branch") + 1])
    elif use_git:
        for warning in scan_text("current branch name", current_branch()):
            print(f"WARN {warning}: publish under another name")
    if "--pr-text" in argv:
        path = Path(argv[argv.index("--pr-text") + 1])
        findings += scan_text(path.name, path.read_text(encoding="utf-8"))
    for finding in findings:
        print(f"FAIL {finding}")
    if findings:
        print(f"\n{len(findings)} private-data finding(s). Replace with fictional examples, "
              "a setting, or a local extension (see CONTRIBUTING.md).")
        return 1
    print("OK no private data found")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
