"""One stdlib-only YAML reader for every TARS file the helper parses.

Frontmatter, ``_system/*.yaml``, extension manifests, the extension registry
and settings all go through :func:`parse`, so two tools never read the same
file differently. It covers the YAML that people and TARS actually write:

* mappings and lists nested to any depth, including lists of mappings
  (``- id: x`` followed by more keys) and lists at the same indent as their key;
* block scalars: literal ``|`` and folded ``>``, with ``-``/``+`` chomping and
  an optional indentation indicator;
* plain and quoted scalars wrapped over several lines (folded with spaces; a
  blank line becomes a newline);
* flow collections ``[a, b]`` and ``{k: v}``, nested, possibly over lines;
* comments on their own line, and after a block indicator or an empty value.

Scalars keep the long-standing TARS typing: ``true/yes`` and ``false/no`` are
booleans, ``null/~/none`` is None, integers and decimals are numbers, anything
else (dates included) is a string. As in YAML, `` #`` after a value starts a
comment (``activation: matched  # or always``); a ``#`` with no space before it
is text, and TARS quotes any value containing ``#`` when it writes one. Inside
double quotes only ``\"`` and ``\\`` are escapes: older TARS versions wrote
quoted values without escaping, so ``"C:\new"`` stays as written.

Anchors, aliases, tags, multi-document streams and complex keys are not
supported; they are read as plain text.
"""
from __future__ import annotations

import re
from typing import Any

_BLOCK_RE = re.compile(r"^([|>])([+-]?)([1-9]?)([+-]?)\s*(?:#.*)?$")
_EMPTY_COMMENT_RE = re.compile(r"^#")


def parse(text: str, *, empty: Any = None) -> dict[str, Any]:
    """Parse a YAML document whose root is a mapping.

    ``empty`` is the value given to a key with nothing after it (``key:`` and
    no indented block). Frontmatter readers pass ``""``, registry readers
    ``{}``; YAML itself says None.
    """
    lines = text.replace("\r\n", "\n").replace("\t", "  ").split("\n")
    parser = _Parser(lines, empty)
    start = parser.next_content(0)
    if start is None:
        return {}
    value, _ = parser.node(start, parser.indent(start))
    return value if isinstance(value, dict) else {}


class _Parser:
    def __init__(self, lines: list[str], empty: Any) -> None:
        self.lines = lines
        self.empty = empty

    # -- line helpers ---------------------------------------------------------
    @staticmethod
    def _is_blank(line: str) -> bool:
        stripped = line.strip()
        return not stripped or stripped.startswith("#")

    def next_content(self, i: int) -> int | None:
        while i < len(self.lines):
            if not self._is_blank(self.lines[i]):
                return i
            i += 1
        return None

    def indent(self, i: int) -> int:
        line = self.lines[i]
        return len(line) - len(line.lstrip(" "))

    @staticmethod
    def _is_item(content: str) -> bool:
        return content == "-" or content.startswith("- ")

    # -- structure ----------------------------------------------------------------
    def node(self, i: int, ind: int) -> tuple[Any, int]:
        content = self.lines[i].strip()
        if self._is_item(content):
            return self.seq(i, ind)
        if _split_key(content) is None:
            # A bare scalar where a collection was expected.
            return self.scalar_lines(content, i, ind - 1)
        return self.mapping(i, ind)

    def mapping(self, i: int, ind: int) -> tuple[dict[str, Any], int]:
        result: dict[str, Any] = {}
        while True:
            nxt = self.next_content(i)
            if nxt is None:
                return result, len(self.lines)
            i = nxt
            cur = self.indent(i)
            if cur < ind:
                return result, i
            content = self.lines[i].strip()
            if cur > ind or self._is_item(content):
                if cur == ind:
                    return result, i  # a sibling list ends this mapping
                i += 1  # stray deeper line: skip rather than misread it
                continue
            split = _split_key(content)
            if split is None:
                i += 1
                continue
            key, rest = split
            result[key], i = self.value(rest, i, ind)

    def seq(self, i: int, ind: int) -> tuple[list[Any], int]:
        result: list[Any] = []
        while True:
            nxt = self.next_content(i)
            if nxt is None:
                return result, len(self.lines)
            i = nxt
            cur = self.indent(i)
            content = self.lines[i].strip()
            if cur != ind or not self._is_item(content):
                if cur > ind:
                    i += 1
                    continue
                return result, i
            rest = content[1:].lstrip(" ")
            if not rest or _EMPTY_COMMENT_RE.match(rest):
                value, i = self.child(i, ind, allow_same_indent_list=False)
                result.append(value)
                continue
            col = len(self.lines[i]) - len(self.lines[i].lstrip(" ")) + (len(content) - len(rest))
            if _split_key(rest) is not None and not rest.startswith(("[", "{", '"', "'")):
                # "- key: value" starts a mapping whose keys sit at ``col``.
                self.lines[i] = " " * col + rest
                value, i = self.mapping(i, col)
                result.append(value)
                continue
            value, i = self.value(rest, i, ind)
            result.append(value)

    def child(self, i: int, ind: int, *, allow_same_indent_list: bool = True) -> tuple[Any, int]:
        """The block under line ``i`` (owner indent ``ind``), or ``empty``."""
        nxt = self.next_content(i + 1)
        if nxt is None:
            return self.empty, len(self.lines)
        cur = self.indent(nxt)
        if cur > ind:
            return self.node(nxt, cur)
        if allow_same_indent_list and cur == ind and self._is_item(self.lines[nxt].strip()):
            return self.seq(nxt, cur)
        return self.empty, i + 1

    def value(self, rest: str, i: int, ind: int) -> tuple[Any, int]:
        """The value of a key or list item on line ``i`` whose text is ``rest``."""
        if not rest or _EMPTY_COMMENT_RE.match(rest):
            return self.child(i, ind)
        block = _BLOCK_RE.match(rest)
        if block:
            return self.block_scalar(block, i, ind)
        return self.scalar_lines(rest, i, ind)

    # -- scalars ------------------------------------------------------------------
    def scalar_lines(self, first: str, i: int, ind: int) -> tuple[Any, int]:
        """A scalar or flow value starting with ``first`` that may continue on
        following lines indented deeper than ``ind``."""
        parts = [first]
        j = i + 1
        opener = first[:1]
        if opener in "[{":
            depth = _flow_depth(first)
            while depth > 0 and j < len(self.lines):
                parts.append(self.lines[j].strip())
                depth += _flow_depth(self.lines[j])
                j += 1
            return _parse_flow(" ".join(p for p in parts if p)), j
        if opener in "\"'":
            while not _closed_quote(" ".join(parts)) and j < len(self.lines):
                parts.append(self.lines[j].strip())
                j += 1
            return _parse_scalar(_cut_after_quote(_fold(parts))), j
        # Plain scalar: continuation lines are deeper than the owner and are
        # never "key:" lines or list items at the owner's level.
        parts = [_strip_comment(first)]
        last = i
        while j < len(self.lines):
            line = self.lines[j]
            if not line.strip():
                parts.append("")
                j += 1
                continue
            if line.strip().startswith("#") or self.indent(j) <= ind:
                break
            parts.append(_strip_comment(line.strip()))
            last = j
            j += 1
        while parts and parts[-1] == "":
            parts.pop()
        return _parse_scalar(_fold(parts)), last + 1

    def block_scalar(self, match: re.Match, i: int, ind: int) -> tuple[str, int]:
        style = match.group(1)
        chomp = match.group(2) or match.group(4)
        explicit = int(match.group(3)) if match.group(3) else 0
        j = i + 1
        body: list[str] = []
        content_indent = ind + explicit if explicit else None
        while j < len(self.lines):
            line = self.lines[j]
            if not line.strip():
                body.append("")
                j += 1
                continue
            cur = len(line) - len(line.lstrip(" "))
            if content_indent is None:
                if cur <= ind:
                    break
                content_indent = cur
            if cur < content_indent:
                break
            body.append(line[content_indent:])
            j += 1
        trailing = 0
        while body and body[-1] == "":
            body.pop()
            trailing += 1
        end = j
        if style == "|":
            text = "\n".join(body)
        else:
            text = _fold_block(body)
        if not body:
            return "", end
        if chomp == "-":
            return text, end
        if chomp == "+":
            return text + "\n" + "\n" * trailing, end
        return text + "\n", end


# -- scalar helpers -----------------------------------------------------------------

def _split_key(content: str) -> tuple[str, str] | None:
    """Split ``key: rest`` (or ``key:``). Keys may be quoted; a colon inside a
    plain key must not be followed by a space."""
    if content.startswith(("'", '"')):
        quote = content[0]
        end = content.find(quote, 1)
        while end > 0 and quote == '"' and content[end - 1] == "\\":
            end = content.find(quote, end + 1)
        if end < 0:
            return None
        after = content[end + 1:]
        if after.startswith(":") and (len(after) == 1 or after[1] == " "):
            return content[1:end], after[1:].strip()
        return None
    if content.startswith(("[", "{", "#", "- ")) or content == "-":
        return None
    for match in re.finditer(r":(?= |$)", content):
        key = content[:match.start()].strip()
        if key:
            return key, content[match.end():].strip()
    return None


def _strip_comment(text: str) -> str:
    return re.sub(r"\s+#.*$", "", text)


def _closing_quote(text: str) -> int:
    """Index of the quote that closes ``text[0]``, or -1."""
    quote = text[0]
    i = 1
    while i < len(text):
        ch = text[i]
        if quote == '"' and ch == "\\":
            i += 2
            continue
        if ch == quote:
            if quote == "'" and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            return i
        i += 1
    return -1


def _cut_after_quote(text: str) -> str:
    """Drop a trailing comment after a quoted value. Older TARS files may hold
    unescaped quotes inside a quoted value (``"say "hi""``); those are kept
    whole, as before, when the text still ends with the quote."""
    if text.endswith(text[0]):
        return text
    end = _closing_quote(text)
    return text[:end + 1] if end > 0 else text


def _closed_quote(text: str) -> bool:
    quote = text[0]
    i = 1
    while i < len(text):
        ch = text[i]
        if quote == '"' and ch == "\\":
            i += 2
            continue
        if ch == quote:
            if quote == "'" and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            return True
        i += 1
    return False


def _fold(parts: list[str]) -> str:
    out = ""
    pending_newlines = 0
    for part in parts:
        if part == "":
            pending_newlines += 1
            continue
        if out:
            out += "\n" * pending_newlines if pending_newlines else " "
        out += part
        pending_newlines = 0
    return out


def _fold_block(lines: list[str]) -> str:
    out: list[str] = []
    prev_more_indented = False
    for line in lines:
        more_indented = line.startswith((" ", "\t"))
        if not out:
            out.append(line)
        elif line == "":
            out.append("\n")
        elif out[-1] == "\n" or more_indented or prev_more_indented:
            out.append(("" if out[-1] == "\n" else "\n") + line)
        else:
            out.append(" " + line)
        prev_more_indented = more_indented
    return "".join(out)


def _flow_depth(text: str) -> int:
    depth = 0
    quote = ""
    for ch in text:
        if quote:
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
    return depth


def _parse_flow(text: str) -> Any:
    value, _ = _flow_value(text.strip(), 0)
    return value


def _flow_value(text: str, i: int) -> tuple[Any, int]:
    while i < len(text) and text[i] == " ":
        i += 1
    if i >= len(text):
        return "", i
    ch = text[i]
    if ch == "[":
        items: list[Any] = []
        i += 1
        while i < len(text):
            while i < len(text) and text[i] in " ,":
                i += 1
            if i < len(text) and text[i] == "]":
                return items, i + 1
            item, i = _flow_value(text, i)
            items.append(item)
        return items, i
    if ch == "{":
        mapping: dict[str, Any] = {}
        i += 1
        while i < len(text):
            while i < len(text) and text[i] in " ,":
                i += 1
            if i < len(text) and text[i] == "}":
                return mapping, i + 1
            key, i = _flow_token(text, i, stop=":,}")
            if i < len(text) and text[i] == ":":
                value, i = _flow_value(text, i + 1)
            else:
                value = None
            mapping[str(key)] = value
        return mapping, i
    token, i = _flow_token(text, i, stop=",]}")
    return token, i


def _flow_token(text: str, i: int, *, stop: str) -> tuple[Any, int]:
    while i < len(text) and text[i] == " ":
        i += 1
    if i < len(text) and text[i] in "\"'":
        quote = text[i]
        j = i + 1
        while j < len(text):
            if quote == '"' and text[j] == "\\":
                j += 2
                continue
            if text[j] == quote:
                if quote == "'" and j + 1 < len(text) and text[j + 1] == "'":
                    j += 2
                    continue
                break
            j += 1
        return _parse_scalar(text[i:j + 1]), j + 1
    j = i
    while j < len(text):
        ch = text[j]
        if ch == ":":
            # Only "key: value" separates; a colon inside a URL or time does not.
            if ":" in stop and (j + 1 >= len(text) or text[j + 1] in " ,}]"):
                break
        elif ch in stop:
            break
        j += 1
    return _parse_scalar(text[i:j].strip()), j


def _parse_scalar(value: str) -> Any:
    value = value.strip()
    if value == "":
        return ""
    if len(value) >= 2 and value[0] == value[-1] == '"':
        inner = value[1:-1]
        return re.sub(r'\\(["\\])', r"\1", inner)
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    lowered = value.lower()
    if lowered in ("true", "yes"):
        return True
    if lowered in ("false", "no"):
        return False
    if lowered in ("null", "~", "none"):
        return None
    if re.fullmatch(r"[-+]?\d+", value):
        return int(value)
    if re.fullmatch(r"[-+]?(\d+\.\d*|\.\d+)([eE][-+]?\d+)?", value):
        return float(value)
    return value
