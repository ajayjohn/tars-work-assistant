"""Knowledge model helpers: note nature, sections, backups, links, hubs.

Living notes (``memory/**`` except decisions) hold the current truth and are
edited in place; records (journal, decisions, meetings, transcripts, artifacts,
briefings) are what was true at a point in time. See docs/KNOWLEDGE-MODEL.md.
Stdlib only.
"""
from __future__ import annotations

import re
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

from . import _common

LIVING = "living"
RECORD = "record"

BACKUP_DIR = "_system/backups"
BACKUP_KEEP = 3
BACKUP_MAX_DAYS = 90
SOURCES_HEADING = "Sources"
SOURCES_MAX = 10
MILESTONES_HEADING = "Milestones"
MILESTONES_MAX = 7
HUB_START = "<!-- tars:hub -->"
HUB_END = "<!-- tars:hub:end -->"
SKIP_DIRS = (".git/", ".obsidian/", ".claude/", "_system/", ".trash/")

_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_TEXT_RE = re.compile(
    r"(\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b" + _MONTH + r"\s+\d{1,2},?\s+\d{4}\b|\b\d{1,2}\s+" + _MONTH + r"\s+\d{4}\b)",
    re.IGNORECASE,
)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(#[^\]|]*)?(\|[^\]]*)?\]\]")


def today() -> str:
    return date.today().isoformat()


# ---------------------------------------------------------------------------
# Nature
# ---------------------------------------------------------------------------

def nature(rel: str, frontmatter: dict[str, Any] | None) -> str:
    """``living`` or ``record``. Explicit ``tars-nature`` wins; otherwise
    ``memory/**`` is living except decisions, and everything else is a record."""
    fm = frontmatter or {}
    explicit = str(fm.get("tars-nature") or "").strip().lower()
    if explicit in (LIVING, RECORD):
        return explicit
    rel = rel.replace("\\", "/")
    tags = fm.get("tags") or []
    if isinstance(tags, str):
        tags = [tags]
    if "tars/decision" in tags or rel.startswith("memory/decisions/"):
        return RECORD
    if rel.startswith("memory/"):
        return LIVING
    return RECORD


def is_superseded(frontmatter: dict[str, Any] | None) -> bool:
    fm = frontmatter or {}
    if fm.get("tars-superseded-by"):
        return True
    return str(fm.get("tars-status") or "").lower() == "superseded"


def is_dated_heading(heading_text: str) -> bool:
    return bool(DATE_TEXT_RE.search(heading_text or ""))


def dated_headings(body: str) -> list[str]:
    out = []
    in_hub = False
    for line in body.splitlines():
        if line.strip() == HUB_START:
            in_hub = True
        elif line.strip() == HUB_END:
            in_hub = False
        if in_hub:
            continue
        m = HEADING_RE.match(line)
        if m and is_dated_heading(m.group(2)) and m.group(2).strip().lower() != MILESTONES_HEADING.lower():
            out.append(line.strip())
    return out


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------

def _norm_heading(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lstrip("#").strip()).lower()


def sections(body: str, level: int = 2) -> list[dict[str, Any]]:
    """Top-level sections at ``level``: [{heading, start, end, body_start}] by line index."""
    lines = body.split("\n")
    found: list[dict[str, Any]] = []
    in_code = False
    for idx, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_code = not in_code
        if in_code:
            continue
        m = HEADING_RE.match(line)
        if not m:
            continue
        depth = len(m.group(1))
        if depth <= level:
            if found and found[-1]["end"] is None:
                found[-1]["end"] = idx
            if depth == level:
                found.append({"heading": m.group(2).strip(), "start": idx, "end": None})
    if found and found[-1]["end"] is None:
        found[-1]["end"] = len(lines)
    return found


def get_section(body: str, heading: str) -> str | None:
    lines = body.split("\n")
    for sec in sections(body):
        if _norm_heading(sec["heading"]) == _norm_heading(heading):
            return "\n".join(lines[sec["start"] + 1:sec["end"]]).strip("\n")
    return None


def set_section(body: str, heading: str, content: str, *, order: Iterable[str] | None = None) -> tuple[str, bool]:
    """Replace the body of ``## heading`` (or insert it). Returns (body, created)."""
    lines = body.split("\n")
    content = content.strip("\n")
    block = [f"## {heading.strip().lstrip('#').strip()}"] + ([content] if content else []) + [""]
    secs = sections(body)
    for sec in secs:
        if _norm_heading(sec["heading"]) == _norm_heading(heading):
            new_lines = lines[:sec["start"]] + block + lines[sec["end"]:]
            return _tidy("\n".join(new_lines)), False
    # Insert: follow template order when known, else before Related/Sources/Milestones.
    insert_at = len(lines)
    order_list = [_norm_heading(h) for h in (order or [])]
    target = _norm_heading(heading)
    if target in order_list:
        later = set(order_list[order_list.index(target) + 1:])
        for sec in secs:
            if _norm_heading(sec["heading"]) in later:
                insert_at = sec["start"]
                break
    else:
        tail = {"related", "sources", "milestones"}
        for sec in secs:
            if _norm_heading(sec["heading"]) in tail:
                insert_at = sec["start"]
                break
    new_lines = lines[:insert_at] + ([""] if insert_at and lines[insert_at - 1].strip() else []) + block + lines[insert_at:]
    return _tidy("\n".join(new_lines)), True


def _tidy(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.rstrip("\n") + "\n"


def bullet_items(section_text: str | None) -> list[str]:
    return [ln.strip()[2:].strip() for ln in (section_text or "").splitlines() if ln.strip().startswith(("- ", "* "))]


def add_source(body: str, source: str) -> str:
    source = str(source or "").strip()
    if not source:
        return body
    items = [i for i in bullet_items(get_section(body, SOURCES_HEADING)) if i.lower() != source.lower()]
    items = [source] + items
    items = items[:SOURCES_MAX]
    new, _ = set_section(body, SOURCES_HEADING, "\n".join(f"- {i}" for i in items))
    return new


# ---------------------------------------------------------------------------
# Backups and changelog
# ---------------------------------------------------------------------------

def find_vault(path: Path) -> Path | None:
    for parent in [path.parent, *path.parents]:
        if (parent / "_system").is_dir() and ((parent / "_system" / "install.yaml").is_file() or (parent / "_system" / "config.md").is_file()):
            return parent
    return None


def _backup_folder(vault: Path, note: Path) -> Path:
    rel = note.resolve().relative_to(vault.resolve()).as_posix()
    return vault / BACKUP_DIR / rel


def backup_note(note: Path, vault: Path | None = None) -> Path | None:
    """Copy ``note`` into ``_system/backups/<rel>/<timestamp>.md`` and prune."""
    vault = vault or find_vault(note)
    if vault is None or not note.is_file():
        return None
    folder = _backup_folder(vault, note)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = folder / f"{stamp}.md"
    shutil.copy2(note, target)
    sweep_stray_backup(note, vault)
    prune_backups(folder)
    return target


def prune_backups(folder: Path, now: datetime | None = None) -> int:
    """Apply retention to TARS's own backups.

    Legacy backups (``*-legacy.md``, moved from ``<note>.md.bak``) are never
    pruned: they predate TARS's backups, carry the old file's age, and are the
    owner's to delete.
    """
    now = now or datetime.now(timezone.utc)
    files = sorted(
        (p for p in folder.glob("*.md") if p.is_file() and not p.name.endswith("-legacy.md")),
        key=lambda p: p.name,
        reverse=True,
    )
    removed = 0
    for idx, path in enumerate(files):
        age = now - datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        if idx >= BACKUP_KEEP or age > timedelta(days=BACKUP_MAX_DAYS):
            path.unlink(missing_ok=True)
            removed += 1
    return removed


def sweep_stray_backup(note: Path, vault: Path) -> bool:
    """Move a legacy ``<note>.md.bak`` into the backups folder."""
    stray = note.with_suffix(note.suffix + ".bak")
    if not stray.is_file():
        return False
    folder = _backup_folder(vault, note)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromtimestamp(stray.stat().st_mtime, timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    shutil.move(str(stray), str(folder / f"{stamp}-legacy.md"))
    return True


def stray_backups(vault: Path) -> list[str]:
    out = []
    for path in vault.rglob("*.bak"):
        rel = path.relative_to(vault).as_posix()
        if not rel.startswith(SKIP_DIRS):
            out.append(rel)
    return sorted(out)


def sweep_all_stray_backups(vault: Path) -> list[str]:
    moved = []
    for rel in stray_backups(vault):
        stray = vault / rel
        note = stray.with_suffix("")
        if note.suffix != ".md":
            continue
        if sweep_stray_backup(note, vault):
            prune_backups(_backup_folder(vault, note))
            moved.append(rel)
    return moved


def log_change(vault: Path, rel: str, tool: str, summary: str, *, tier: str = "silent") -> None:
    """Append one line to ``_system/changelog/YYYY-MM-DD.md`` (reversible from backups)."""
    try:
        folder = vault / "_system" / "changelog"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{today()}.md"
        stamp = datetime.now(timezone.utc).strftime("%H:%M:%SZ")
        line = f"- {stamp} [{tier}] {tool} `{rel}`: {summary.strip()[:300]}\n"
        if not path.exists():
            path.write_text(f"# Changelog {today()}\n\n", encoding="utf-8")
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------

def note_names(rel: str, frontmatter: dict[str, Any] | None) -> list[str]:
    """Names a wikilink may use for a note: stem, path without .md, aliases, title."""
    rel = rel.replace("\\", "/")
    names = [Path(rel).stem, rel.removesuffix(".md")]
    fm = frontmatter or {}
    aliases = fm.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    names += [str(a) for a in aliases if str(a).strip()]
    if fm.get("title"):
        names.append(str(fm["title"]))
    seen, out = set(), []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return out


def iter_notes(vault: Path) -> Iterable[tuple[str, Path]]:
    for path in vault.rglob("*.md"):
        rel = path.relative_to(vault).as_posix()
        if rel.startswith(SKIP_DIRS):
            continue
        yield rel, path


def read_fm(path: Path) -> tuple[dict[str, Any], str]:
    try:
        fm, body = _common.split_frontmatter(_common.read_note_text(path))
    except (OSError, UnicodeDecodeError):
        return {}, ""
    return fm or {}, body


def links_in(text: str) -> list[str]:
    return [m.group(1).strip() for m in WIKILINK_RE.finditer(text or "")]


def rewrite_links(vault: Path, old_names: Iterable[str], new_name: str, *, skip: Iterable[Path] = (),
                  keep_display: bool = True) -> int:
    """Point ``[[old]]``, ``[[old|x]]``, ``[[old#h]]`` at ``new_name``. Returns count.

    With ``keep_display`` (the default) a link without its own display text
    keeps reading as it did when it was written: ``[[old]]`` becomes
    ``[[new|old]]`` and ``[[old#h]]`` becomes ``[[new#h|old > h]]``, so a
    rename does not change what older notes say. Piped links keep their pipe.
    """
    olds = {n.lower() for n in old_names if n}
    skip_set = {p.resolve() for p in skip}
    total = 0
    for _rel, path in iter_notes(vault):
        if path.resolve() in skip_set:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "[[" not in text:
            continue

        count = 0

        def repl(m: re.Match) -> str:
            nonlocal count
            if m.group(1).strip().lower() in olds:
                count += 1
                heading, pipe = m.group(2) or "", m.group(3) or ""
                if not pipe and keep_display:
                    shown = m.group(1).strip()
                    if heading:
                        shown += " > " + heading[1:].strip()
                    pipe = "|" + shown
                return f"[[{new_name}{heading}{pipe}]]"
            return m.group(0)

        new_text = WIKILINK_RE.sub(repl, text)
        if count:
            backup_note(path, vault)
            path.write_text(new_text, encoding="utf-8")
            total += count
    return total


def backlinks(vault: Path, rel: str, frontmatter: dict[str, Any] | None) -> list[dict[str, Any]]:
    names = {n.lower() for n in note_names(rel, frontmatter)}
    self_path = (vault / rel).resolve()
    out = []
    for other_rel, path in iter_notes(vault):
        if path.resolve() == self_path:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "[[" not in text:
            continue
        if any(link.lower() in names for link in links_in(text)):
            fm, _ = _common.split_frontmatter(text)
            out.append({"path": other_rel, "frontmatter": fm or {}})
    return out


# ---------------------------------------------------------------------------
# Hub block
# ---------------------------------------------------------------------------

HUB_GROUPS = ("Decisions in force", "People", "Focus areas", "Subjects", "Recent records", "Artifacts")
RECENT_RECORDS = 10


def _tags(fm: dict[str, Any]) -> list[str]:
    tags = fm.get("tags") or []
    return [tags] if isinstance(tags, str) else [str(t) for t in tags]


def _record_date(rel: str, fm: dict[str, Any]) -> str:
    for key in ("tars-as-of", "tars-date", "tars-created"):
        if fm.get(key):
            return str(fm[key])[:10]
    m = re.search(r"\d{4}-\d{2}-\d{2}", rel)
    return m.group(0) if m else ""


def hub_groups(vault: Path, rel: str, frontmatter: dict[str, Any] | None) -> dict[str, list[tuple[str, str]]]:
    groups: dict[str, list[tuple[str, str]]] = {g: [] for g in HUB_GROUPS}
    for link in backlinks(vault, rel, frontmatter):
        other, fm = link["path"], link["frontmatter"]
        tags = _tags(fm)
        name = Path(other).stem
        when = _record_date(other, fm)
        if "tars/decision" in tags or other.startswith("memory/decisions/"):
            if not is_superseded(fm) and str(fm.get("tars-status") or "").lower() != "rejected":
                groups["Decisions in force"].append((name, when))
        elif "tars/person" in tags or other.startswith("memory/people/"):
            groups["People"].append((name, ""))
        elif "tars/focus-area" in tags or other.startswith("memory/focus-areas/"):
            groups["Focus areas"].append((name, ""))
        elif other.startswith("contexts/"):
            groups["Artifacts"].append((name, when))
        elif nature(other, fm) == LIVING:
            groups["Subjects"].append((name, ""))
        elif not is_superseded(fm) and not other.startswith("archive/"):
            groups["Recent records"].append((name, when))
    for key in groups:
        if key in ("People", "Focus areas", "Subjects"):
            groups[key].sort(key=lambda item: item[0].lower())
        else:
            groups[key].sort(key=lambda item: (item[1] or "", item[0]), reverse=True)
    groups["Recent records"] = groups["Recent records"][:RECENT_RECORDS]
    return groups


def render_hub(groups: dict[str, list[tuple[str, str]]]) -> str:
    lines = [HUB_START, "_Generated by TARS from links to this note; edits here are replaced._"]
    for group in HUB_GROUPS:
        items = groups.get(group) or []
        if not items:
            continue
        lines.append(f"**{group}**")
        for name, when in items:
            lines.append(f"- [[{name}]]" + (f" ({when})" if when and group != "Decisions in force" else ""))
    if len(lines) == 2:
        lines.append("_Nothing links here yet._")
    lines.append(HUB_END)
    return "\n".join(lines)


def put_hub(body: str, block: str) -> str:
    if HUB_START in body and HUB_END in body:
        start = body.index(HUB_START)
        end = body.index(HUB_END) + len(HUB_END)
        return _tidy(body[:start] + block + body[end:])
    related = get_section(body, "Related")
    if related is not None:
        new_related = (related.rstrip() + "\n\n" if related.strip() else "") + block
        body, _ = set_section(body, "Related", new_related)
        return body
    body, _ = set_section(body, "Related", block)
    return body
