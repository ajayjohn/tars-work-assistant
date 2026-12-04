"""Shared helpers for TARS hooks.

Stdlib-only. Imported by every hook script. Keep this surface minimal — hooks
must stay fast (sub-second) so heavy work belongs in detached subprocesses.
"""
import json
import os
import re
import sys
from fnmatch import fnmatch
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def read_event() -> dict[str, Any]:
    """Read a JSON event from stdin. Returns {} if stdin is empty/invalid."""
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return {}
        return json.loads(raw)
    except Exception:
        return {}


def write_output(output: dict[str, Any]) -> None:
    """Write a JSON response to stdout."""
    json.dump(output, sys.stdout)


# ---------------------------------------------------------------------------
# Workspace-path resolution
# ---------------------------------------------------------------------------

def _candidate_has_install(path: Path) -> bool:
    return (path / "_system" / "install.yaml").is_file()


def _candidate_has_config(path: Path) -> bool:
    return (path / "_system" / "config.md").is_file()


def _read_install_yaml(path: Path) -> dict[str, Any] | None:
    """Parse a flat install.yaml file. Stdlib-only mini parser.

    Supports `key: value` lines with string/bool scalars and `# comments`.
    Returns None if the file is missing or unreadable.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    out: dict[str, Any] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*?)\s*$", line)
        if not m:
            continue
        key = m.group(1)
        value = m.group(2)
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        if value.lower() in ("true", "yes"):
            out[key] = True
        elif value.lower() in ("false", "no"):
            out[key] = False
        elif value.lower() in ("null", "~", ""):
            out[key] = None if value else ""
        else:
            out[key] = value
    return out


def read_install_config(vault: Path | None = None) -> dict[str, Any] | None:
    """Return the parsed _system/install.yaml for ``vault`` (or the CWD)."""
    base = Path(vault) if vault else Path.cwd()
    target = base / "_system" / "install.yaml"
    if not target.is_file():
        return None
    return _read_install_yaml(target)


def read_acknowledged_notices(vault: Path) -> dict[str, datetime]:
    target = Path(vault) / "_system" / "install.yaml"
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    notices: dict[str, datetime] = {}
    in_block = False
    for raw in text.splitlines():
        if re.match(r"^acknowledged_notices\s*:\s*$", raw):
            in_block = True
            continue
        if in_block and raw and not raw[0].isspace():
            break
        if not in_block:
            continue
        m = re.match(r"^\s+([A-Za-z0-9_-]+)\s*:\s*(.*?)\s*$", raw)
        if not m:
            continue
        value = m.group(2).strip().strip('"').strip("'")
        if not value:
            continue
        try:
            notices[m.group(1)] = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            continue
    return notices


def is_notice_suppressed(vault: Path, notice_id: str, ttl_days: int = 7) -> bool:
    seen = read_acknowledged_notices(vault).get(notice_id)
    if not seen:
        return False
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - seen).days < ttl_days


def mark_notice_acknowledged(vault: Path, notice_id: str, when: datetime | None = None) -> None:
    target = Path(vault) / "_system" / "install.yaml"
    when = when or datetime.now(timezone.utc)
    stamp = when.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    try:
        text = target.read_text(encoding="utf-8") if target.is_file() else ""
    except (OSError, UnicodeDecodeError):
        return
    lines = text.splitlines()
    out: list[str] = []
    in_block = False
    wrote = False
    found_block = False
    for raw in lines:
        if re.match(r"^acknowledged_notices\s*:\s*$", raw):
            found_block = True
            in_block = True
            out.append(raw)
            continue
        if in_block and raw and not raw[0].isspace():
            if not wrote:
                out.append(f"  {notice_id}: \"{stamp}\"")
                wrote = True
            in_block = False
        if in_block:
            m = re.match(r"^(\s+)([A-Za-z0-9_-]+)\s*:", raw)
            if m and m.group(2) == notice_id:
                out.append(f"{m.group(1)}{notice_id}: \"{stamp}\"")
                wrote = True
                continue
        out.append(raw)
    if in_block and not wrote:
        out.append(f"  {notice_id}: \"{stamp}\"")
    if not found_block:
        if out and out[-1].strip():
            out.append("")
        out.append("acknowledged_notices:")
        out.append(f"  {notice_id}: \"{stamp}\"")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(out) + "\n", encoding="utf-8")
    except OSError:
        return


def _is_unexpanded_var(value: str) -> bool:
    """Return True if value looks like an unexpanded shell variable.

    Claude Code's MCP runtime does not perform shell variable expansion, so a
    config entry like ``"TARS_VAULT_PATH": "${TARS_VAULT_PATH}"`` passes the
    literal string through.  Detect both ``${VAR}`` and ``$VAR`` forms.
    """
    return bool(re.search(r"\$\{[^}]+\}|\$[A-Za-z_][A-Za-z0-9_]*", value))


def resolve_vault() -> tuple[Path | None, dict[str, Any]]:
    """Resolve the vault path with diagnostic status.

    Resolution order:
      1. ``TARS_VAULT_PATH`` env var (explicit override always wins).
         If the value contains an unexpanded shell variable (e.g. ``${TARS_VAULT_PATH}``),
         the env var is rejected and resolution continues to step 2 — the unexpanded
         literal would create a mis-named directory and silently misroute writes.
      2. CWD if it contains ``_system/install.yaml``.
      3. CWD if it contains ``_system/config.md`` (legacy vault without
         install.yaml — works, but flagged so /welcome can offer to upgrade).
      4. install.yaml.workspace_path / vault_path on a previously known install if reachable.
      5. None.

    Returns (path_or_none, status). ``status`` includes:
      * ``source``: which step matched (env|cwd-install|cwd-config|install-file|none)
      * ``mismatch``: True if install.yaml.vault_path disagrees with CWD
      * ``install``: parsed install.yaml when one was located
      * ``unexpanded_env``: True when TARS_VAULT_PATH contained an unexpanded variable
    """
    status: dict[str, Any] = {
        "source": "none",
        "mismatch": False,
        "install": None,
        "unexpanded_env": False,
    }

    env_value = os.environ.get("TARS_VAULT_PATH")
    if env_value:
        if _is_unexpanded_var(env_value):
            # Record the problem but do NOT use this value — fall through to CWD.
            status["unexpanded_env"] = True
            status["raw_env_value"] = env_value
        else:
            env_path = Path(env_value).expanduser()
            status["source"] = "env"
            install = read_install_config(env_path)
            if install:
                status["install"] = install
                stored = install.get("workspace_path") or install.get("vault_path")
                if stored and Path(str(stored)).expanduser().resolve() != env_path.resolve():
                    status["mismatch"] = True
            return env_path, status

    cwd = Path.cwd()
    if _candidate_has_install(cwd):
        install = read_install_config(cwd)
        status["source"] = "cwd-install"
        status["install"] = install
        stored = (install.get("workspace_path") or install.get("vault_path")) if install else None
        if stored:
            stored_path = Path(str(stored)).expanduser().resolve()
            if stored_path != cwd.resolve():
                status["mismatch"] = True
        return cwd, status

    if _candidate_has_config(cwd):
        status["source"] = "cwd-config"
        return cwd, status

    pointed = read_install_pointer_workspace()
    if pointed is not None:
        status["source"] = "install-pointer"
        status["install"] = read_install_config(pointed)
        return pointed, status

    status["pointer_exists"] = install_pointer_path().is_file()
    return None, status


# ---------------------------------------------------------------------------
# User-level install pointer (written by /welcome). Holds only the workspace
# path, plugin version, and the tool patterns of fail_closed extensions so the
# guard can still deny when the workspace cannot be resolved.
# ---------------------------------------------------------------------------

def install_pointer_path() -> Path:
    override = os.environ.get("TARS_INSTALL_POINTER")
    if override and not _is_unexpanded_var(override):
        return Path(override).expanduser()
    return Path.home() / ".tars" / "install.json"


def read_install_pointer() -> dict[str, Any]:
    try:
        data = json.loads(install_pointer_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def read_install_pointer_workspace() -> Path | None:
    raw = str(read_install_pointer().get("workspace_path") or "")
    if not raw:
        return None
    path = Path(raw).expanduser()
    if (path / "_system" / "install.yaml").is_file():
        return path.resolve()
    return None


def sync_pointer_guards(vault: Path) -> None:
    """Copy fail_closed provider tool patterns into the pointer (same workspace only)."""
    pointer = read_install_pointer()
    raw = str(pointer.get("workspace_path") or "")
    if not raw:
        return
    try:
        if Path(raw).expanduser().resolve() != Path(vault).resolve():
            return
    except Exception:
        return
    guards = sorted({
        str(pattern)
        for policy in enabled_extension_policies(vault)
        if policy.get("enforcement") == "fail_closed"
        for pattern in policy.get("provider_tools", [])
    })
    if pointer.get("fail_closed_tools") == guards:
        return
    pointer["fail_closed_tools"] = guards
    try:
        install_pointer_path().write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8")
    except OSError:
        return


def vault_path() -> Path | None:
    """Return the active vault path, or None.

    Backwards-compatible signature: callers that only need a path get one.
    Use ``resolve_vault()`` when diagnostics matter (e.g., SessionStart).
    """
    path, _status = resolve_vault()
    return path


def in_recursion() -> bool:
    """True when running inside a hook-spawned subprocess."""
    return bool(os.environ.get("TARS_IN_HOOK"))


def log_stderr(message: str) -> None:
    sys.stderr.write(message.rstrip() + "\n")


def append_telemetry(vault: Path, event: dict[str, Any]) -> None:
    """Append one JSONL event to ``_system/telemetry/YYYY-MM-DD.jsonl``.

    Mirrors ``tars_vault.telemetry.append_event`` so hook scripts (which can't
    always import the MCP package) have a stdlib-only path. Silently no-ops if
    ``TARS_DISABLE_TELEMETRY`` is set, or on any IO failure — telemetry must
    never take the session down.
    """
    if os.environ.get("TARS_DISABLE_TELEMETRY"):
        return
    try:
        from datetime import datetime
        day = datetime.now().astimezone().strftime("%Y-%m-%d")
        target = Path(vault) / "_system" / "telemetry" / f"{day}.jsonl"
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = dict(event)
        payload.setdefault("ts", datetime.now().astimezone().isoformat(timespec="seconds"))
        with target.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, separators=(",", ":")) + "\n")
    except Exception:
        return


# ---------------------------------------------------------------------------
# Extension runtime state and policy helpers
# ---------------------------------------------------------------------------

EXTENSION_RUNTIME = "_system/extension-runtime.json"


def _parse_scalar(value: str) -> Any:
    value = value.strip()
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part.strip()) for part in inner.split(",")]
    lowered = value.lower()
    if lowered in {"true", "yes"}:
        return True
    if lowered in {"false", "no"}:
        return False
    if lowered in {"null", "~", "none"}:
        return None
    return value


def _parse_yaml_mapping(lines: list[str], index: int, indent: int) -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = {}
    i = index
    while i < len(lines):
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        current = len(raw) - len(raw.lstrip(" "))
        if current < indent:
            break
        if current > indent:
            i += 1
            continue
        match = re.match(r"^\s*([^:\s][^:]*):\s*(.*?)\s*$", raw)
        if not match:
            i += 1
            continue
        key = match.group(1).strip()
        inline = match.group(2).strip()
        if inline:
            result[key] = _parse_scalar(inline)
            i += 1
            continue
        next_i = _next_yaml_content(lines, i + 1)
        if next_i is None:
            result[key] = {}
            i += 1
            continue
        next_raw = lines[next_i]
        next_indent = len(next_raw) - len(next_raw.lstrip(" "))
        if next_indent <= current:
            result[key] = {}
            i += 1
            continue
        if next_raw.lstrip().startswith("- "):
            result[key], i = _parse_yaml_list(lines, next_i, next_indent)
        else:
            result[key], i = _parse_yaml_mapping(lines, next_i, next_indent)
    return result, i


def _parse_yaml_list(lines: list[str], index: int, indent: int) -> tuple[list[Any], int]:
    result: list[Any] = []
    i = index
    while i < len(lines):
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        current = len(raw) - len(raw.lstrip(" "))
        if current < indent:
            break
        if current > indent:
            i += 1
            continue
        match = re.match(r"^\s*-\s*(.*?)\s*$", raw)
        if not match:
            break
        result.append(_parse_scalar(match.group(1)))
        i += 1
    return result, i


def _next_yaml_content(lines: list[str], index: int) -> int | None:
    for i in range(index, len(lines)):
        stripped = lines[i].strip()
        if stripped and not stripped.startswith("#"):
            return i
    return None


def _shared_yaml_parse():
    """The helper's YAML reader (``tars_vault.yaml_lite``), so hooks and helper
    read manifests and the registry the same way. It is one stdlib-only module
    shipped beside the hooks; the local subset parser stays as a fallback."""
    try:
        import importlib.util

        src = Path(__file__).resolve().parents[1] / "mcp" / "tars-vault" / "src" / "tars_vault" / "yaml_lite.py"
        spec = importlib.util.spec_from_file_location("_tars_yaml_lite", src)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.parse
    except Exception:
        return None


_YAML_PARSE = _shared_yaml_parse()


def read_yaml_subset(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    if _YAML_PARSE is not None:
        try:
            return _YAML_PARSE(text, empty={})
        except Exception:
            pass
    parsed, _ = _parse_yaml_mapping(text.splitlines(), 0, 0)
    return parsed


def _list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item not in (None, "")]
    if value in (None, ""):
        return []
    return [str(value)]


def load_extension_runtime(vault: Path) -> dict[str, Any]:
    target = Path(vault) / EXTENSION_RUNTIME
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def write_extension_runtime(vault: Path, state: dict[str, Any]) -> None:
    target = Path(vault) / EXTENSION_RUNTIME
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except OSError:
        return


def _session_state(state: dict[str, Any], session_id: str) -> dict[str, Any]:
    sessions = state.setdefault("sessions", {})
    if not isinstance(sessions, dict):
        state["sessions"] = sessions = {}
    session = sessions.setdefault(session_id or "unknown", {})
    if not isinstance(session, dict):
        sessions[session_id or "unknown"] = session = {}
    return session


def record_skill_loaded(vault: Path, session_id: str, skill: str) -> None:
    state = load_extension_runtime(vault)
    session = _session_state(state, session_id)
    session["last_skill"] = skill
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    write_extension_runtime(vault, state)


def record_extension_read(
    vault: Path,
    session_id: str,
    extension_id: str,
    *,
    offset: int,
    end: int,
    total: int,
) -> bool:
    """Record a page of the instructions entrypoint read in this session.

    The extension counts as loaded only when the pages read cover the whole
    file (offset 0 to the end). Returns True once loaded.
    """
    state = load_extension_runtime(vault)
    session = _session_state(state, session_id)
    reads = session.setdefault("instruction_reads", {})
    if not isinstance(reads, dict):
        session["instruction_reads"] = reads = {}
    record = reads.get(extension_id) if isinstance(reads.get(extension_id), dict) else {}
    if record.get("total") != total:
        record = {"total": total, "ranges": []}
    ranges = [list(r) for r in record.get("ranges", []) if isinstance(r, list) and len(r) == 2]
    ranges.append([max(0, int(offset)), max(0, int(end))])
    ranges.sort()
    merged: list[list[int]] = []
    for start, stop in ranges:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], stop)
        else:
            merged.append([start, stop])
    record["ranges"] = merged
    reads[extension_id] = record
    complete = bool(merged) and merged[0][0] == 0 and merged[0][1] >= total
    if complete:
        loaded = session.setdefault("loaded_extensions", {})
        if not isinstance(loaded, dict):
            session["loaded_extensions"] = loaded = {}
        loaded[extension_id] = datetime.now(timezone.utc).isoformat()
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    write_extension_runtime(vault, state)
    return complete


def record_extension_loaded(vault: Path, session_id: str, extension_id: str) -> None:
    """Mark an extension loaded outright (tests and legacy callers)."""
    record_extension_read(vault, session_id, extension_id, offset=0, end=1, total=1)


def extension_loaded(vault: Path, session_id: str, extension_id: str) -> bool:
    session = (load_extension_runtime(vault).get("sessions") or {}).get(session_id or "unknown") or {}
    loaded = session.get("loaded_extensions") or {}
    return isinstance(loaded, dict) and extension_id in loaded


def record_hook_error(hook: str, exc: BaseException, vault: Path | None = None) -> None:
    """Log a hook exception to telemetry and keep it for the next session digest."""
    try:
        if vault is None:
            vault, _ = resolve_vault()
        if vault is None:
            return
        message = f"{type(exc).__name__}: {exc}"[:300]
        append_telemetry(vault, {"event": "hook_error", "hook": hook, "error": message})
        state = load_extension_runtime(vault)
        errors = state.get("hook_errors") if isinstance(state.get("hook_errors"), list) else []
        errors.append({"hook": hook, "error": message, "at": datetime.now(timezone.utc).isoformat()})
        state["hook_errors"] = errors[-20:]
        write_extension_runtime(vault, state)
    except Exception:
        return


def advisory_governor(vault: Path, session_id: str, tool_name: str) -> str:
    """Id of an advisory extension that governs ``tool_name`` and is not loaded yet."""
    for policy in enabled_extension_policies(vault):
        if policy.get("enforcement") not in {"advisory", "", None}:
            continue
        patterns = [str(p) for p in policy.get("provider_tools", [])]
        skip = set(ambiguous_tool_patterns(vault, patterns))
        if not any(provider_tool_matches(p, tool_name) for p in patterns if p not in skip):
            continue
        extension_id = str(policy.get("extension_id") or "")
        if extension_id and not extension_loaded(vault, session_id, extension_id):
            return extension_id
    return ""


def record_advisory_skip(vault: Path, session_id: str, extension_id: str, tool_name: str) -> None:
    """Count a provider call made without loading its advisory extension."""
    append_telemetry(vault, {
        "event": "advisory_extension_skipped",
        "session_id": session_id,
        "extension_id": extension_id,
        "tool": tool_name,
    })
    state = load_extension_runtime(vault)
    skips = state.get("advisory_skips") if isinstance(state.get("advisory_skips"), dict) else {}
    skips[extension_id] = int(skips.get(extension_id) or 0) + 1
    state["advisory_skips"] = skips
    write_extension_runtime(vault, state)


def pop_advisory_skips(vault: Path) -> dict[str, int]:
    state = load_extension_runtime(vault)
    skips = state.get("advisory_skips") if isinstance(state.get("advisory_skips"), dict) else {}
    if skips:
        state["advisory_skips"] = {}
        write_extension_runtime(vault, state)
    return {str(k): int(v) for k, v in skips.items()}


def pop_hook_errors(vault: Path) -> list[dict[str, Any]]:
    state = load_extension_runtime(vault)
    errors = state.get("hook_errors") if isinstance(state.get("hook_errors"), list) else []
    if errors:
        state["hook_errors"] = []
        write_extension_runtime(vault, state)
    return errors


def parse_tool_response(tool_response: Any) -> dict[str, Any]:
    """Extract the helper's JSON payload from a PostToolUse ``tool_response``."""
    if isinstance(tool_response, dict):
        if "status" in tool_response or "offset" in tool_response:
            return tool_response
        content = tool_response.get("content")
        if content is not None:
            return parse_tool_response(content)
        return {}
    if isinstance(tool_response, list):
        for item in tool_response:
            parsed = parse_tool_response(item.get("text") if isinstance(item, dict) else item)
            if parsed:
                return parsed
        return {}
    if isinstance(tool_response, str):
        try:
            data = json.loads(tool_response)
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}
    return {}


def last_loaded_skill(vault: Path, session_id: str) -> str:
    session = (load_extension_runtime(vault).get("sessions") or {}).get(session_id or "unknown") or {}
    return str(session.get("last_skill") or "")


def normalize_skill(name: str | None) -> str:
    text = str(name or "").strip().lstrip("/").lower()
    return text.rsplit(":", 1)[-1] if ":" in text else text


def normalize_applies_to(applies_to: Any) -> dict[str, list[str]]:
    """Mirror of tars_vault.tools.extension_common.normalize_applies_to (map only)."""
    out: dict[str, list[str]] = {}
    if isinstance(applies_to, list):
        return {normalize_skill(s): [] for s in applies_to if s not in (None, "")}
    if not isinstance(applies_to, dict):
        return out
    keys = set(applies_to)
    if keys and keys <= {"skills", "modes"} and isinstance(applies_to.get("skills", []), list):
        return {normalize_skill(s): [] for s in applies_to.get("skills") or [] if s not in (None, "")}
    for skill, modes in applies_to.items():
        if isinstance(modes, dict) or modes in (None, "", "all", "*"):
            out[normalize_skill(skill)] = []
        else:
            out[normalize_skill(skill)] = [m.lower() for m in _list(modes) if m not in ("all", "*")]
    return out


def _provided_tools(manifest: dict[str, Any]) -> list[str]:
    provides = manifest.get("provides")
    out: list[str] = []
    if isinstance(provides, dict):
        for spec in provides.values():
            if isinstance(spec, dict):
                out.extend(_list(spec.get("tools")))
    return out


def _provided_capabilities(manifest: dict[str, Any]) -> list[str]:
    caps = [c.lower() for c in _list(manifest.get("capabilities"))]
    provides = manifest.get("provides")
    if isinstance(provides, dict):
        caps.extend(str(c).lower() for c in provides)
    return sorted(set(caps))


def extension_rows(vault: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (enabled, invalid) extension summaries for the session digest.

    Validation here is a light structural check; the helper's validate_extension
    is authoritative. Invalid rows carry ``errors``.
    """
    registry = read_yaml_subset(Path(vault) / "_system" / "extensions.yaml")
    entries = registry.get("extensions") if isinstance(registry.get("extensions"), dict) else {}
    enabled: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    for extension_id, entry in sorted(entries.items()):
        if not isinstance(entry, dict) or not entry.get("enabled", False):
            continue
        errors: list[str] = []
        rel = str(entry.get("path") or "")
        manifest: dict[str, Any] = {}
        if not rel or Path(rel).is_absolute() or not rel.replace("\\", "/").startswith("extensions/"):
            errors.append("registry path must be under extensions/")
        else:
            ext_dir = (Path(vault) / rel).resolve()
            try:
                ext_dir.relative_to((Path(vault) / "extensions").resolve())
            except ValueError:
                errors.append("registry path escapes extensions/")
            if not (ext_dir / "extension.yaml").is_file():
                errors.append("missing extension.yaml")
            else:
                manifest = read_yaml_subset(ext_dir / "extension.yaml")
                entry_points = manifest.get("entrypoints") if isinstance(manifest.get("entrypoints"), dict) else {}
                instructions = entry_points.get("instructions") or manifest.get("instructions")
                if not instructions:
                    errors.append("entrypoints.instructions is required")
                elif not (ext_dir / str(instructions)).is_file():
                    errors.append("instructions file is missing")
                activation = str(manifest.get("activation") or "matched")
                if activation not in {"always", "matched"}:
                    errors.append("activation must be always or matched")
                if not normalize_applies_to(manifest.get("applies_to")):
                    errors.append("applies_to is missing or empty")
        row = {
            "id": str(extension_id),
            "path": rel,
            "manifest": manifest,
            "capabilities": _provided_capabilities(manifest),
            "activation": str(manifest.get("activation") or "matched"),
            "summary": str(manifest.get("summary") or ""),
            "applies_to": normalize_applies_to(manifest.get("applies_to")),
        }
        if errors:
            row["errors"] = errors
            invalid.append(row)
        else:
            enabled.append(row)
    return enabled, invalid


def enabled_extension_policies(vault: Path) -> list[dict[str, Any]]:
    """Enforcement policies. Uses owns.provider_tools and provides.tools only;
    provider.detection is scoring data and never gates a call."""
    policies: list[dict[str, Any]] = []
    enabled, _invalid = extension_rows(vault)
    for row in enabled:
        manifest = row["manifest"]
        owns = manifest.get("owns") if isinstance(manifest.get("owns"), dict) else {}
        entrypoints = manifest.get("entrypoints") if isinstance(manifest.get("entrypoints"), dict) else {}
        policies.append(
            {
                "extension_id": row["id"],
                "name": str(manifest.get("name") or row["id"]),
                "provider_tools": _list(owns.get("provider_tools")) + _provided_tools(manifest),
                "workspace_paths": _list(owns.get("workspace_paths")),
                "tags": _list(owns.get("tags")),
                "enforcement": str(owns.get("enforcement") or "advisory"),
                "instructions": str(entrypoints.get("instructions") or manifest.get("instructions") or ""),
                "tool_contract": str(entrypoints.get("tool_contract") or ""),
            }
        )
    return policies


def tool_suffix(tool_name: str) -> str:
    text = str(tool_name or "").strip()
    if text.startswith("mcp__") and text.count("__") >= 2:
        return text.split("__", 2)[2]
    return text


def provider_tool_matches(pattern: str, tool_name: str) -> bool:
    """Mirror of tars_vault.tools.extension_common.tool_pattern_matches."""
    pat = str(pattern or "").strip()
    if not pat:
        return False
    norm = lambda v: v.lower().replace("-", "_")  # noqa: E731
    candidates = {norm(tool_name), norm(tool_suffix(tool_name))}
    p = norm(pat)
    for cand in candidates:
        if cand == p or fnmatch(cand, p):
            return True
        if "__" in p and p.startswith("*") and fnmatch(cand, p.split("__")[-1]):
            return True
    if any(ch in pat for ch in "^$()[]|+\\."):
        try:
            return any(re.fullmatch(p.strip("^$"), cand, re.IGNORECASE) for cand in candidates)
        except re.error:
            return False
    return False


def ambiguous_tool_patterns(vault: Path, patterns: list[str]) -> list[str]:
    """Patterns that match tools on more than one server in the tools registry.

    Such patterns cannot identify a provider, so the guard does not enforce them
    (it would gate an unrelated connector). They are reported in the digest.
    """
    registry = read_yaml_subset(Path(vault) / "_system" / "tools-registry.yaml")
    servers = registry.get("mcp_servers") if isinstance(registry.get("mcp_servers"), dict) else {}
    out = []
    for pattern in patterns:
        hits = {
            str(name)
            for name, meta in servers.items()
            if isinstance(meta, dict)
            for tool in _list(meta.get("tools"))
            if provider_tool_matches(pattern, tool)
        }
        if len(hits) > 1:
            out.append(pattern)
    return out


def normalized_tool_name(tool_name: str) -> str:
    return str(tool_name or "").strip().lower().replace("-", "_")


def tool_action(tool_name: str) -> str:
    normalized = normalized_tool_name(tool_name)
    if "__" in normalized:
        return normalized.rsplit("__", 1)[-1]
    return normalized.rsplit(".", 1)[-1]


def is_tars_vault_tool(tool_name: str) -> bool:
    normalized = normalized_tool_name(tool_name)
    if not normalized.startswith("mcp__"):
        return False
    parts = [part for part in normalized.split("__")[1:] if part]
    return any("tars" in part for part in parts) and any("vault" in part for part in parts)


def is_tars_vault_action(tool_name: str, action: str) -> bool:
    return is_tars_vault_tool(tool_name) and tool_action(tool_name) == normalized_tool_name(action)


# ---------------------------------------------------------------------------
# Session markers (inbox/sessions/<session_id>.json). One per session on this
# machine, written into the workspace the install pointer names, so the sweep
# can digest sessions TARS did not capture live. Holds only the session id, the
# transcript pointer, the working directory, times and the live-capture flag.
# ---------------------------------------------------------------------------

def excluded_projects(vault: Path) -> list[str]:
    try:
        data = read_yaml_subset(Path(vault) / "_system" / "settings.yaml")
    except Exception:
        return []
    sessions = data.get("sessions") if isinstance(data.get("sessions"), dict) else {}
    return _list(sessions.get("excluded_projects") or data.get("sessions.excluded_projects"))


def _is_excluded(cwd: str, excluded: list[str]) -> bool:
    if not cwd:
        return False
    here = Path(cwd).expanduser()
    for item in excluded:
        base = Path(str(item)).expanduser()
        if here == base or base in here.parents:
            return True
    return False


def session_marker(vault: Path, event: dict[str, Any], **updates: Any) -> Path | None:
    """Create or update this session's marker. Never raises."""
    try:
        import re
        import tempfile
        from datetime import datetime
        session_id = str(event.get("session_id") or "")
        if not session_id:
            return None
        cwd = str(event.get("cwd") or os.getcwd())
        if _is_excluded(cwd, excluded_projects(vault)):
            return None
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id)[:80]
        folder = Path(vault) / "inbox" / "sessions"
        path = folder / f"{safe}.json"
        data: dict[str, Any] = {}
        if path.is_file():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                data = loaded if isinstance(loaded, dict) else {}
            except (OSError, ValueError):
                data = {}
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        data.setdefault("session_id", session_id)
        data.setdefault("started_at", now)
        data.setdefault("captured_live", False)
        data.setdefault("read_at", None)
        if event.get("transcript_path"):
            data["transcript_path"] = str(event.get("transcript_path"))
        data.setdefault("transcript_path", "")
        data.setdefault("cwd", cwd)
        for key, value in updates.items():
            if key == "captured_live":
                data[key] = bool(data.get(key)) or bool(value)
            else:
                data[key] = value
        folder.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(folder))
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
        os.replace(tmp, path)
        return path
    except Exception:
        return None
