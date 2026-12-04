"""Shared helpers for tars-vault tool handlers.

Stdlib-only frontmatter handling. Parsing goes through the shared reader in
``yaml_lite`` so every tool reads a file the same way. Full PyYAML is not a
dependency.

All tools read/write UTF-8. All file paths are relative to the vault root.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------

def resolve_vault_path(vault: str | Path) -> Path:
    """Normalize a vault path argument to an absolute, resolved Path."""
    return Path(vault).expanduser().resolve()


def _is_unexpanded_var(value: str) -> bool:
    return bool(re.search(r"\$\{[^}]+\}|\$[A-Za-z_][A-Za-z0-9_]*", value))


def resolve_vault_strict(
    *,
    env_value: str | None = None,
    cwd: Path | None = None,
    install_record: Path | None = None,
) -> tuple[Path | None, str | None]:
    """Resolve a vault without ever falling back to an arbitrary CWD."""
    raw_env = env_value if env_value is not None else os.environ.get("TARS_VAULT_PATH")
    current = (cwd or Path.cwd()).expanduser()

    unexpanded_error: str | None = None
    if raw_env and _is_unexpanded_var(raw_env):
        # Hosts pass "${TARS_VAULT_PATH}" literally when the variable is unset.
        # Fall through to the working directory and the install pointer.
        unexpanded_error = (
            f'TARS_VAULT_PATH reached the helper as the literal text "{raw_env}" (the host '
            "did not expand it), and there is no install pointer to fall back on. Pass "
            "vault=<workspace folder> on this call. The first call that names a TARS "
            "workspace records the install pointer, so later calls work without it."
        )
        raw_env = None
    if raw_env:
        env_path = Path(raw_env).expanduser().resolve()
        if (env_path / "_system").is_dir():
            return env_path, None
        return None, (
            f"TARS_VAULT_PATH is set to {env_path}, but that folder is not a "
            "TARS workspace. Run `/welcome` there first, or correct the path."
        )

    if (current / "_system" / "install.yaml").is_file():
        return current.resolve(), None
    if (current / "_system" / "config.md").is_file():
        return current.resolve(), None

    if install_record and install_record.is_dir() and (install_record / "_system").is_dir():
        return install_record.expanduser().resolve(), None

    pointed = read_install_pointer_workspace()
    if pointed is not None:
        return pointed, None

    if unexpanded_error:
        return None, unexpanded_error
    return None, (
        "TARS does not know which workspace to use. Set TARS_VAULT_PATH to "
        "your workspace folder, run from inside it, or run /welcome to record it."
    )


# --- user-level install pointer ---------------------------------------------
# /welcome records the workspace location outside the workspace so hooks and the
# helper can find it when the working directory is elsewhere. The pointer holds
# only the path and version; all TARS state stays inside the workspace.

def install_pointer_path() -> Path:
    override = os.environ.get("TARS_INSTALL_POINTER")
    if override and not _is_unexpanded_var(override):
        return Path(override).expanduser()
    return Path.home() / ".tars" / "install.json"


def read_install_pointer() -> dict[str, Any]:
    try:
        data = json.loads(install_pointer_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def read_install_pointer_workspace() -> Path | None:
    raw = str(read_install_pointer().get("workspace_path") or "")
    if not raw:
        return None
    path = Path(raw).expanduser()
    if (path / "_system" / "install.yaml").is_file():
        return path.resolve()
    return None


def write_install_pointer(workspace: Path, plugin_version: str) -> Path:
    from datetime import datetime, timezone

    target = install_pointer_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "workspace_path": str(Path(workspace).expanduser().resolve()),
        "plugin_version": plugin_version,
        "written_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return target


def read_install_workspace_path(vault: Path) -> str | None:
    """Read workspace_path/vault_path from a vault install record."""
    install = Path(vault) / "_system" / "install.yaml"
    if not install.is_file():
        return None
    try:
        text = install.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    fallback: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^(workspace_path|vault_path)\s*:\s*(.*?)\s*$", line)
        if not m:
            continue
        value = m.group(2).strip().strip('"').strip("'")
        if not value:
            continue
        if m.group(1) == "workspace_path":
            return value
        fallback = value
    return fallback


def verify_install_alignment(vault: str | Path) -> tuple[bool, str | None]:
    """Return whether the vault path matches its install record.

    Missing install records are allowed for first-run scaffolding. A case-only
    difference is treated as aligned to avoid false positives on common macOS
    case-insensitive volumes.
    """
    actual = Path(vault).expanduser().resolve()
    recorded = read_install_workspace_path(actual)
    if not recorded:
        return True, None
    try:
        recorded_real = Path(recorded).expanduser().resolve()
    except (OSError, RuntimeError):
        return True, None
    if recorded_real == actual or str(recorded_real).lower() == str(actual).lower():
        return True, None
    return False, (
        f"This folder ({actual}) does not match the workspace recorded in "
        f"the install record ({recorded_real}). Run `/welcome --relocate` before writing."
    )


def resolve_note_path(vault: Path, file_or_path: str) -> Path:
    """Given a vault root + a note reference, return the absolute note path.

    Accepts:
      * vault-relative path with or without .md extension
      * vault-relative system/config paths with explicit non-md extensions
      * bare filename (resolves to first match under memory/ or journal/)
    """
    vault = Path(vault)
    raw = str(file_or_path)
    candidate = raw
    explicit_suffix = bool(Path(raw).suffix)
    if not explicit_suffix:
        candidate = candidate + ".md"
    p = (vault / candidate).resolve()
    if explicit_suffix and not p.exists() and Path(raw).suffix != ".md":
        alt = (vault / f"{raw}.md").resolve()
        if alt.exists():
            p = alt
    # Must stay inside the vault
    try:
        p.relative_to(vault)
    except ValueError as exc:
        raise ValueError(f"path escapes vault: {file_or_path}") from exc
    return p


_PROTECTED_PREFIXES = ("_system/", "_views/", "archive/")
_PROTECTED_FILES = {"index.md"}


def is_protected_path(vault: Path, path: Path) -> bool:
    try:
        rel = str(path.resolve().relative_to(Path(vault).resolve())).replace("\\", "/")
    except ValueError:
        return True
    return rel in _PROTECTED_FILES or any(rel.startswith(prefix) for prefix in _PROTECTED_PREFIXES)


def protected_path_reason(vault: Path, path: Path) -> str:
    try:
        rel = str(path.resolve().relative_to(Path(vault).resolve())).replace("\\", "/")
    except ValueError:
        rel = str(path)
    return (
        f"{rel} is managed by TARS. Use the dedicated tool (install_extension/uninstall_extension for "
        "extensions, write_setting for settings, /doctor for repairs). If the owner asked for this exact "
        "change, every write tool accepts allow_protected_paths=true."
    )


# ---------------------------------------------------------------------------
# Frontmatter parser (stdlib-only)
# ---------------------------------------------------------------------------

_FM_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


def split_frontmatter(text: str) -> tuple[dict[str, Any] | None, str]:
    """Return (frontmatter_dict | None, body). Missing/invalid FM → (None, text)."""
    m = _FM_RE.match(text)
    if not m:
        return None, text
    fm = parse_simple_yaml(m.group(1))
    body = text[m.end():]
    return fm, body


def parse_full_content(blob: str) -> tuple[dict[str, Any], str]:
    """Split a full Markdown document into frontmatter and body."""
    fm, body = split_frontmatter(blob)
    return fm or {}, body


def parse_simple_yaml(src: str) -> dict[str, Any]:
    """Parse frontmatter or a system YAML file with the shared reader.

    See :mod:`tars_vault.yaml_lite` for what it covers (nesting at any depth,
    block scalars, wrapped scalars, flow collections). A key with no value
    reads as ``""`` here, as frontmatter always has.
    """
    from .yaml_lite import parse

    return parse(src, empty="")


# ---------------------------------------------------------------------------
# Frontmatter serializer
# ---------------------------------------------------------------------------

def serialize_frontmatter(fm: dict[str, Any]) -> str:
    """Render a frontmatter dict back into YAML-compatible text (no leading/trailing ---)."""
    out = io.StringIO()
    for key, value in fm.items():
        out.write(_serialize_pair(key, value, indent=0))
    return out.getvalue().rstrip() + "\n"


def _serialize_pair(key: str, value: Any, indent: int) -> str:
    pad = " " * indent
    if isinstance(value, dict):
        if not value:
            return f"{pad}{key}: {{}}\n"
        s = f"{pad}{key}:\n"
        for k, v in value.items():
            s += _serialize_pair(k, v, indent + 2)
        return s
    if isinstance(value, list):
        if not value and indent == 0:
            return f"{pad}{key}: []\n"
        s = f"{pad}{key}:\n"
        for item in value:
            s += f"{pad}  - {_serialize_scalar(item)}\n"
        return s
    return f"{pad}{key}: {_serialize_scalar(value)}\n"


def _serialize_scalar(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    # Quote if it contains reserved chars, has leading/trailing space, or starts
    # with a YAML indicator ("[[Link]]" would otherwise parse as a nested list).
    indicator = bool(s) and (s[0] in "[]{}&*!|>'\"%@`,?" or s == "-" or s.startswith("- "))
    if re.search(r"[:\#\n]", s) or s != s.strip() or indicator:
        return f'"{s}"'
    return s


# ---------------------------------------------------------------------------
# Note read/write
# ---------------------------------------------------------------------------

def read_note_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_note_text(path: Path, text: str, *, backup: bool = True) -> None:
    """Write a note. Prior versions go to ``_system/backups/<rel>/`` (latest 3,
    at most 90 days); the keyword index is refreshed for the note."""
    from . import knowledge, search_index

    path.parent.mkdir(parents=True, exist_ok=True)
    vault = knowledge.find_vault(path)
    if backup and path.exists():
        if vault is not None:
            knowledge.backup_note(path, vault)
        else:
            bak = path.with_suffix(path.suffix + ".bak")
            if not bak.exists():
                shutil.copy2(path, bak)
    path.write_text(text, encoding="utf-8")
    if vault is not None:
        search_index.refresh_note(vault, path)


def note_payload(text: str) -> dict[str, Any]:
    """Split a note's text into {'frontmatter': ..., 'body': ...} and return both the
    parsed frontmatter dict and the raw body string."""
    fm, body = split_frontmatter(text)
    return {"frontmatter": fm or {}, "body": body, "has_frontmatter": fm is not None}


def build_note_text(frontmatter: dict[str, Any] | None, body: str) -> str:
    if frontmatter:
        return f"---\n{serialize_frontmatter(frontmatter)}---\n{body.lstrip()}"
    return body


# ---------------------------------------------------------------------------
# Error shaping (every tool returns a dict)
# ---------------------------------------------------------------------------

def ok(**kwargs: Any) -> dict[str, Any]:
    return {"status": "ok", **kwargs}


def error(reason: str, **kwargs: Any) -> dict[str, Any]:
    return {"status": "error", "reason": reason, **kwargs}


def to_json(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, default=str)
