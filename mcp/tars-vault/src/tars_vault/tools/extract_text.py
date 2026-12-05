"""extract_text — Plain text from a large saved tool result, inside the helper.

When a provider returns a very large result (a long mail thread can be 90,000
to 150,000 characters of HTML), the host saves it to a file instead of
returning it. An unattended run usually has no shell to strip that markup, so
this tool does it: it reads the file, drops markup, scripts and styles, and
returns the readable text in pages. Read-only; nothing is stored.

Arguments:
  vault:     required (the workspace; resolves where files may be read from).
  path:      required absolute path of the saved result. Allowed: a file inside
             the workspace, under the system temporary folders, or in a folder
             named ``tool-results`` (where hosts save oversized results).
  max_chars: characters of text to return, default 20000 (at most 200000).
  offset:    character offset into the extracted text, for the next page.

Returns {status: ok, text, chars_total, offset, next_offset (null at the end),
source_chars, format: html|json|text}.
"""
from __future__ import annotations

import html
import json
import os
import re
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .. import _common

MAX_FILE_BYTES = 20 * 1024 * 1024
SKIP_TAGS = {"script", "style", "head", "title", "noscript", "svg"}
BREAK_TAGS = {"br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "table", "hr"}


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in SKIP_TAGS:
            self.skip += 1
        elif tag in BREAK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1
        elif tag in BREAK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def strip_markup(text: str) -> str:
    if "<" in text and re.search(r"<[a-zA-Z/!][^>]*>", text):
        parser = _Text()
        parser.feed(text)
        parser.close()
        text = "".join(parser.parts)
    else:
        text = html.unescape(text)
    text = text.replace("\r", "").replace(" ", " ")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def _allowed(path: Path, vault: Path) -> bool:
    roots = [vault.resolve()]
    for tmp in {tempfile.gettempdir(), "/tmp", "/private/tmp", "/var/folders", "/private/var/folders",
                os.environ.get("TMPDIR", "")}:
        if tmp:
            try:
                roots.append(Path(tmp).resolve())
            except OSError:
                pass
    if any(part == "tool-results" for part in path.parts):
        return True
    for root in roots:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def extract_text(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    raw = str(kwargs.get("path") or "")
    if not raw or not os.path.isabs(raw):
        return _common.error("'path' must be the absolute path of the saved result file")
    path = Path(raw).resolve()
    if not _allowed(path, vault_p):
        return _common.error("path must be inside the workspace, a temporary folder, or a tool-results folder")
    if not path.is_file():
        return _common.error(f"no such file: {raw}")
    if path.stat().st_size > MAX_FILE_BYTES:
        return _common.error(f"file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB")
    try:
        max_chars = max(1, min(200000, int(kwargs.get("max_chars") or 20000)))
        offset = max(0, int(kwargs.get("offset") or 0))
    except (TypeError, ValueError):
        return _common.error("'max_chars' and 'offset' must be whole numbers")
    source = path.read_text(encoding="utf-8", errors="replace")
    fmt = "text"
    try:
        parsed = json.loads(source)
        pieces = _strings(parsed)
        fmt = "json"
        text = "\n\n".join(t for t in (strip_markup(p) for p in pieces) if t)
    except ValueError:
        text = strip_markup(source)
        if text != source.strip():
            fmt = "html"
    if fmt == "json" and any("<" in p for p in _strings(parsed)):
        fmt = "html"
    page = text[offset:offset + max_chars]
    end = offset + len(page)
    return _common.ok(text=page, chars_total=len(text), offset=offset,
                      next_offset=end if end < len(text) else None, source_chars=len(source), format=fmt)
