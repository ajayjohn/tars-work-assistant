"""Shared helpers for workspace-installed TARS extensions.

Extensions are always loaded from ``<workspace>/extensions``. The plugin root is
not an extension runtime location; catalog extensions must be installed into the
workspace before use.
"""
from __future__ import annotations

import re
import shutil
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from .. import _common


EXTENSION_SCHEMA_VERSION = "1"
EXTENSION_ROOT = "extensions"
REGISTRY_PATH = "_system/extensions.yaml"
ALLOWED_TYPES = {
    "provider-adapter",
    "workflow",
    "template-pack",
    "retrieval-pack",
    "validation-pack",
}


def extension_root(vault: Path) -> Path:
    return (vault / EXTENSION_ROOT).resolve()


def registry_path(vault: Path) -> Path:
    return (vault / REGISTRY_PATH).resolve()


def parse_yaml_subset(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    parsed, _ = _parse_mapping(lines, 0, 0)
    return parsed


def _parse_mapping(lines: list[str], index: int, indent: int) -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = {}
    i = index
    while i < len(lines):
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        current_indent = len(raw) - len(raw.lstrip(" "))
        if current_indent < indent:
            break
        if current_indent > indent:
            i += 1
            continue
        match = re.match(r"^\s*([^:\s][^:]*):\s*(.*?)\s*$", raw)
        if not match:
            i += 1
            continue
        key = match.group(1).strip()
        inline = match.group(2).strip()
        if inline:
            result[key] = _parse_scalar_or_flow(inline)
            i += 1
            continue

        next_i = _next_content_index(lines, i + 1)
        if next_i is None:
            result[key] = {}
            i += 1
            continue
        next_raw = lines[next_i]
        next_indent = len(next_raw) - len(next_raw.lstrip(" "))
        if next_indent <= current_indent:
            result[key] = {}
            i += 1
            continue
        if next_raw.lstrip().startswith("- "):
            result[key], i = _parse_list(lines, next_i, next_indent)
        else:
            result[key], i = _parse_mapping(lines, next_i, next_indent)
    return result, i


def _parse_list(lines: list[str], index: int, indent: int) -> tuple[list[Any], int]:
    result: list[Any] = []
    i = index
    while i < len(lines):
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        current_indent = len(raw) - len(raw.lstrip(" "))
        if current_indent < indent:
            break
        if current_indent > indent:
            i += 1
            continue
        match = re.match(r"^\s*-\s*(.*?)\s*$", raw)
        if not match:
            break
        result.append(_parse_scalar_or_flow(match.group(1).strip()))
        i += 1
    return result, i


def _next_content_index(lines: list[str], index: int) -> int | None:
    for i in range(index, len(lines)):
        stripped = lines[i].strip()
        if stripped and not stripped.startswith("#"):
            return i
    return None


def _parse_scalar_or_flow(value: str) -> Any:
    if value == "":
        return ""
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part.strip()) for part in _split_commas(inner)]
    return _parse_scalar(value)


def _parse_scalar(value: str) -> Any:
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    lowered = value.lower()
    if lowered in {"true", "yes"}:
        return True
    if lowered in {"false", "no"}:
        return False
    if lowered in {"null", "~", "none"}:
        return None
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value


def _split_commas(value: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    quote: str | None = None
    for ch in value:
        if quote:
            current.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in {"'", '"'}:
            quote = ch
            current.append(ch)
            continue
        if ch == ",":
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return parts


def dump_yaml(data: dict[str, Any]) -> str:
    return _dump_mapping(data, 0)


def _dump_mapping(data: dict[str, Any], indent: int) -> str:
    lines: list[str] = []
    pad = " " * indent
    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"{pad}{key}:")
            lines.append(_dump_mapping(value, indent + 2).rstrip())
        elif isinstance(value, list):
            if not value:
                lines.append(f"{pad}{key}: []")
            else:
                lines.append(f"{pad}{key}:")
                for item in value:
                    lines.append(f"{pad}  - {_dump_scalar(item)}")
        else:
            lines.append(f"{pad}{key}: {_dump_scalar(value)}")
    return "\n".join(lines) + "\n"


def _dump_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if not text or text != text.strip() or re.search(r"[:#\n{}\[\],]", text):
        return '"' + text.replace('"', '\\"') + '"'
    return text


def load_yaml_file(path: Path) -> dict[str, Any]:
    try:
        return parse_yaml_subset(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return {}


def default_registry() -> dict[str, Any]:
    return {"version": EXTENSION_SCHEMA_VERSION, "extensions": {}}


def load_registry(vault: Path) -> dict[str, Any]:
    path = registry_path(vault)
    if not path.is_file():
        return default_registry()
    data = load_yaml_file(path)
    if not isinstance(data.get("extensions"), dict):
        data["extensions"] = {}
    if not data.get("version"):
        data["version"] = EXTENSION_SCHEMA_VERSION
    return data


def write_registry(vault: Path, registry: dict[str, Any]) -> None:
    registry.setdefault("version", EXTENSION_SCHEMA_VERSION)
    registry.setdefault("extensions", {})
    _common.write_note_text(registry_path(vault), dump_yaml(registry), backup=True)


def safe_workspace_relative_path(vault: Path, relpath: str) -> tuple[Path | None, str | None]:
    raw = Path(str(relpath))
    if raw.is_absolute():
        return None, "extension path must be workspace-relative"
    if raw.parts and raw.parts[0] != EXTENSION_ROOT:
        return None, "extension path must live under extensions/"
    target = (vault / raw).resolve()
    try:
        target.relative_to(extension_root(vault))
    except ValueError:
        return None, "extension path escapes workspace extensions/"
    return target, None


def extension_dir_from_id(vault: Path, extension_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "-", extension_id).strip(".-") or "extension"
    return (extension_root(vault) / safe).resolve()


def load_manifest(ext_dir: Path) -> dict[str, Any]:
    manifest_path = ext_dir / "extension.yaml"
    manifest = load_yaml_file(manifest_path)
    if "entrypoints" not in manifest:
        entrypoints: dict[str, Any] = {}
        if manifest.get("instructions"):
            entrypoints["instructions"] = manifest.get("instructions")
        if manifest.get("tool_contract"):
            entrypoints["tool_contract"] = manifest.get("tool_contract")
        if manifest.get("review_schema"):
            entrypoints["review_schema"] = manifest.get("review_schema")
        if entrypoints:
            manifest["entrypoints"] = entrypoints
    return manifest


def validate_manifest(vault: Path, ext_dir: Path) -> tuple[dict[str, Any], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    try:
        ext_dir.relative_to(extension_root(vault))
    except ValueError:
        errors.append("extension directory must be under workspace extensions/")
    manifest_path = ext_dir / "extension.yaml"
    if not manifest_path.is_file():
        return {}, ["missing extension.yaml"], warnings
    manifest = load_manifest(ext_dir)
    for field in (
        "id",
        "name",
        "version",
        "tars_extension_version",
        "type",
        "capabilities",
        "applies_to",
        "entrypoints",
        "safety",
    ):
        if field not in manifest:
            errors.append(f"missing required field: {field}")
    if str(manifest.get("tars_extension_version")) != EXTENSION_SCHEMA_VERSION:
        errors.append("unsupported tars_extension_version")
    ext_type = manifest.get("type")
    if ext_type and ext_type not in ALLOWED_TYPES:
        errors.append(f"unsupported extension type: {ext_type}")
    if not isinstance(manifest.get("capabilities"), list):
        errors.append("capabilities must be a list")
    applies_to = manifest.get("applies_to")
    if not isinstance(applies_to, (dict, list)) or not applies_to:
        errors.append("applies_to must be a list of skills or a map of skill to modes")
    entrypoints = manifest.get("entrypoints")
    instructions = entrypoints.get("instructions") if isinstance(entrypoints, dict) else None
    if not instructions:
        errors.append("entrypoints.instructions is required")
    elif _safe_entrypoint(ext_dir, str(instructions)) is None:
        errors.append("entrypoints.instructions escapes extension directory")
    elif not _safe_entrypoint(ext_dir, str(instructions)).is_file():
        errors.append("entrypoints.instructions file is missing")
    safety = manifest.get("safety")
    if not isinstance(safety, dict):
        errors.append("safety must be a mapping")
    elif safety.get("requires_review") is not True:
        errors.append("safety.requires_review must be true")
    for key in ("may_write_workspace", "may_mutate_external_provider"):
        if isinstance(safety, dict) and safety.get(key) is True:
            warnings.append(f"{key}=true requires parent skill approval at runtime")
    if isinstance(applies_to, (dict, list)):
        _skill_map, form = normalize_applies_to(applies_to)
        if form == "legacy":
            warnings.append(
                "applies_to uses the legacy skills/modes form; modes are used for ranking only. "
                "Prefer a map of skill to modes."
            )
        elif form == "invalid":
            errors.append("applies_to must be a list of skills or a map of skill to modes")
    activation = str(manifest.get("activation") or "matched")
    if activation not in ACTIVATIONS:
        errors.append("activation must be always or matched")
    summary = manifest.get("summary")
    if summary is not None and not isinstance(summary, str):
        errors.append("summary must be text")
    elif isinstance(summary, str) and len(summary) > SUMMARY_MAX:
        errors.append(f"summary exceeds {SUMMARY_MAX} characters")
    if activation == "always" and not (isinstance(summary, str) and summary.strip()):
        errors.append("activation: always requires a summary")
    provides = manifest.get("provides")
    if provides is not None:
        if not isinstance(provides, dict):
            errors.append("provides must be a map of capability to {tools: [patterns]}")
        else:
            for cap, spec in provides.items():
                if not isinstance(spec, dict) or not isinstance(spec.get("tools", []), list):
                    errors.append(f"provides.{cap} must be a mapping with a tools list")
                    continue
                for flag in ("supports_proposed", "supports_heartbeat"):
                    if flag in spec and not isinstance(spec.get(flag), bool):
                        errors.append(f"provides.{cap}.{flag} must be true or false")
                if str(cap).lower() == "messages":
                    scope = spec.get("scope")
                    if not isinstance(scope, (list, str)) or not _list(scope):
                        errors.append("provides.messages.scope must list the conversations the sweep may read")
    owns = manifest.get("owns")
    if owns is not None:
        if not isinstance(owns, dict):
            errors.append("owns must be a mapping")
        else:
            enforcement = str(owns.get("enforcement") or "advisory")
            if enforcement not in {"advisory", "required", "fail_closed"}:
                errors.append("owns.enforcement must be advisory, required, or fail_closed")
            for key in ("capabilities", "workspace_paths", "provider_tools"):
                if key in owns and not isinstance(owns.get(key), list):
                    errors.append(f"owns.{key} must be a list")
            if "tags" in owns and not isinstance(owns.get("tags"), (list, str)):
                errors.append("owns.tags must be a string or a list")
            for key in owns:
                if key not in OWNS_KEYS:
                    hint = " (did you mean tags?)" if key == "tag" else ""
                    warnings.append(f"unknown key owns.{key} is ignored{hint}")
    return manifest, errors, warnings


ACTIVATIONS = {"always", "matched"}
SUMMARY_MAX = 400
OWNS_KEYS = {"capability", "capabilities", "workspace_paths", "tags", "provider_tools", "enforcement"}


def normalize_skill(name: str | None) -> str:
    """Lower-case a skill name and strip a plugin namespace or slash prefix."""
    text = str(name or "").strip().lstrip("/").lower()
    if ":" in text:
        text = text.rsplit(":", 1)[-1]
    return text


def normalize_applies_to(applies_to: Any) -> tuple[dict[str, list[str]], str]:
    """Return ({skill: [modes]}, form). An empty mode list means all modes.

    Forms: ``list`` (skills, all modes), ``legacy`` ({skills: [...], modes: [...]};
    modes rank but never exclude), ``map`` ({skill: [modes] | null}), ``invalid``.
    """
    out: dict[str, list[str]] = {}
    if isinstance(applies_to, list):
        for skill in applies_to:
            if skill not in (None, ""):
                out[normalize_skill(str(skill))] = []
        return out, "list"
    if not isinstance(applies_to, dict):
        return {}, "invalid"
    keys = set(applies_to)
    if keys and keys <= {"skills", "modes"} and isinstance(applies_to.get("skills", []), list):
        for skill in applies_to.get("skills") or []:
            if skill not in (None, ""):
                out[normalize_skill(str(skill))] = []
        out["__legacy_modes__"] = [str(m).lower() for m in _list(applies_to.get("modes"))]
        return out, "legacy"
    for skill, modes in applies_to.items():
        if modes in (None, "", "all", "*") or modes == {}:
            mode_list: list[str] = []
        elif isinstance(modes, (list, str)):
            mode_list = [m.lower() for m in _list(modes) if m not in ("all", "*")]
        else:
            return {}, "invalid"
        out[normalize_skill(str(skill))] = mode_list
    return out, "map"


def provided_capabilities(manifest: dict[str, Any]) -> list[str]:
    caps = [str(c).lower() for c in _list(manifest.get("capabilities"))]
    provides = manifest.get("provides")
    if isinstance(provides, dict):
        caps.extend(str(c).lower() for c in provides)
    return sorted(set(caps))


def provider_flags(manifest: dict[str, Any], capability: str) -> dict[str, Any]:
    """Declared provider features for one capability (supports_proposed, scope...)."""
    provides = manifest.get("provides")
    if not isinstance(provides, dict):
        return {}
    for cap, spec in provides.items():
        if str(cap).lower() == capability.lower() and isinstance(spec, dict):
            flags = {k: bool(spec[k]) for k in ("supports_proposed", "supports_heartbeat") if k in spec}
            if "scope" in spec:
                flags["scope"] = _list(spec.get("scope"))
            return flags
    return {}


def provided_tool_patterns(manifest: dict[str, Any], capability: str | None = None) -> list[str]:
    provides = manifest.get("provides")
    if not isinstance(provides, dict):
        return []
    patterns: list[str] = []
    for cap, spec in provides.items():
        if capability and str(cap).lower() != capability.lower():
            continue
        if isinstance(spec, dict):
            patterns.extend(_list(spec.get("tools")))
    return patterns


def tool_suffix(tool_name: str) -> str:
    """Return the tool part of ``mcp__<server>__<tool>`` (server prefixes may be opaque)."""
    text = str(tool_name or "").strip()
    if text.startswith("mcp__") and text.count("__") >= 2:
        return text.split("__", 2)[2]
    return text


def tool_pattern_matches(pattern: str, tool_name: str) -> bool:
    """Match a declared tool pattern against a full or suffix tool name.

    Patterns may be globs (``*__search_records``), bare suffixes (``search_records``)
    or regular expressions. Hyphens and underscores are treated alike.
    """
    pat = str(pattern or "").strip()
    if not pat:
        return False
    name = str(tool_name or "").strip()
    norm = lambda s: s.lower().replace("-", "_")  # noqa: E731
    candidates = {norm(name), norm(tool_suffix(name))}
    p = norm(pat)
    for cand in candidates:
        if cand == p or fnmatch(cand, p):
            return True
        if "__" in p and fnmatch(cand, p.split("__")[-1]) and p.startswith("*"):
            return True
    if any(ch in pat for ch in "^$()[]|+\\."):
        try:
            return any(re.fullmatch(p.strip("^$"), cand, re.IGNORECASE) for cand in candidates)
        except re.error:
            return False
    return False


def _safe_entrypoint(ext_dir: Path, relpath: str) -> Path | None:
    raw = Path(relpath)
    if raw.is_absolute():
        return None
    target = (ext_dir / raw).resolve()
    try:
        target.relative_to(ext_dir.resolve())
    except ValueError:
        return None
    return target


def registry_entries(vault: Path) -> dict[str, dict[str, Any]]:
    registry = load_registry(vault)
    entries = registry.get("extensions", {})
    return entries if isinstance(entries, dict) else {}


def registered_extension_dirs(vault: Path) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for extension_id, entry in registry_entries(vault).items():
        if not isinstance(entry, dict):
            continue
        path = entry.get("path")
        if not path:
            continue
        target, error = safe_workspace_relative_path(vault, str(path))
        if error or target is None:
            continue
        out[str(extension_id)] = target
    return out


def scan_extension_dirs(vault: Path) -> dict[str, Path]:
    root = extension_root(vault)
    out: dict[str, Path] = {}
    if not root.is_dir():
        return out
    for manifest_path in root.rglob("extension.yaml"):
        ext_dir = manifest_path.parent.resolve()
        try:
            ext_dir.relative_to(root)
        except ValueError:
            continue
        manifest = load_manifest(ext_dir)
        extension_id = str(manifest.get("id") or "")
        if extension_id:
            out[extension_id] = ext_dir
    return out


def read_entrypoint(vault: Path, extension_id: str, file: str | None = None) -> tuple[dict[str, Any], Path | None, str | None]:
    ext_dir = registered_extension_dirs(vault).get(extension_id)
    if ext_dir is None:
        return {}, None, "extension is not registered"
    manifest, errors, _warnings = validate_manifest(vault, ext_dir)
    if errors:
        return manifest, None, "; ".join(errors)
    entrypoints = manifest.get("entrypoints") if isinstance(manifest.get("entrypoints"), dict) else {}
    rel = file or entrypoints.get("instructions")
    if not rel:
        return manifest, None, "no file requested and extension has no instructions entrypoint"
    target = _safe_entrypoint(ext_dir, str(rel))
    if target is None:
        return manifest, None, "requested extension file escapes extension directory"
    if not target.is_file():
        return manifest, None, "requested extension file is missing"
    return manifest, target, None


def install_from_source(vault: Path, source: Path, enable: bool, source_label: str) -> tuple[dict[str, Any], list[str], list[str]]:
    if not source.is_dir():
        return {}, ["source_path must be an extension directory"], []
    source_manifest = load_manifest(source)
    extension_id = str(source_manifest.get("id") or "").strip()
    if not extension_id:
        return {}, ["source extension.yaml is missing id"], []
    target = extension_dir_from_id(vault, extension_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)
    manifest, errors, warnings = validate_manifest(vault, target)
    if errors:
        shutil.rmtree(target, ignore_errors=True)
        return manifest, errors, warnings
    registry = load_registry(vault)
    entries = registry.setdefault("extensions", {})
    rel = target.relative_to(vault).as_posix()
    entries[extension_id] = {
        "enabled": bool(enable),
        "source": source_label,
        "root": "workspace",
        "path": rel,
        "installed_version": str(manifest.get("version") or ""),
    }
    write_registry(vault, registry)
    return manifest, errors, warnings


def match_extension(manifest: dict[str, Any], *, skill: str | None, mode: str | None, capability: str | None, provider: str | None, tool_names: list[str]) -> tuple[bool, int, list[str]]:
    """Decide whether an extension applies. Modes rank; they never exclude.

    ``activation: always`` extensions match every skill. A skill not listed in
    ``applies_to`` excludes a matched extension. Capability and provider filters
    exclude on mismatch. Detection patterns only add score.
    """
    reasons: list[str] = []
    score = 0
    always = str(manifest.get("activation") or "matched") == "always"
    if capability:
        if capability.lower() not in provided_capabilities(manifest):
            return False, 0, []
        score += 40
        reasons.append(f"capability:{capability.lower()}")
    skill_map, form = normalize_applies_to(manifest.get("applies_to"))
    legacy_modes = skill_map.pop("__legacy_modes__", []) if form == "legacy" else []
    skill_n = normalize_skill(skill) if skill else ""
    if skill_n:
        if skill_n in skill_map:
            score += 20
            reasons.append(f"skill:{skill_n}")
            modes = skill_map.get(skill_n) or legacy_modes
            mode_n = str(mode or "").strip().lower()
            if mode_n and modes and mode_n in modes:
                score += 10
                reasons.append(f"mode:{mode_n}")
            elif mode_n and modes:
                reasons.append("mode:fallback-to-skill")
        elif always:
            reasons.append("activation:always")
        elif skill_map:
            return False, 0, []
    elif always:
        reasons.append("activation:always")
    provider_meta = manifest.get("provider") if isinstance(manifest.get("provider"), dict) else {}
    if provider:
        declared = str(provider_meta.get("name") or "")
        if declared and declared.lower() != provider.lower():
            return False, 0, []
        if declared:
            score += 20
            reasons.append(f"provider:{provider.lower()}")
    detection = provider_meta.get("detection") if isinstance(provider_meta.get("detection"), dict) else {}
    patterns = _list(detection.get("tool_name_patterns")) + provided_tool_patterns(manifest, capability)
    if patterns and tool_names:
        matched = [p for p in patterns if any(tool_pattern_matches(p, t) or str(p).lower() in tool_suffix(t).lower() for t in tool_names)]
        if matched:
            score += min(10, len(matched) * 3)
            reasons.append("tool-pattern")
    return True, score, reasons


def _list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item not in (None, "")]
    if value in (None, ""):
        return []
    return [str(value)]


def _owned_capabilities(manifest: dict[str, Any], owns: dict[str, Any]) -> list[str]:
    declared = _list(owns.get("capabilities"))
    if not declared and owns.get("capability"):
        declared = _list(owns.get("capability"))
    if not declared:
        declared = _list(manifest.get("capabilities"))
    return declared


def enabled_extension_manifests(vault: Path) -> list[dict[str, Any]]:
    """Return validated enabled extension manifests with path metadata."""
    out: list[dict[str, Any]] = []
    for extension_id, entry in sorted(registry_entries(vault).items()):
        if not isinstance(entry, dict) or not entry.get("enabled", False):
            continue
        rel = entry.get("path")
        if not rel:
            continue
        target, path_error = safe_workspace_relative_path(vault, str(rel))
        if path_error or target is None:
            continue
        manifest, errors, _warnings = validate_manifest(vault, target)
        if errors:
            continue
        manifest = dict(manifest)
        manifest["_extension_id"] = str(extension_id)
        manifest["_extension_path"] = target.relative_to(vault).as_posix()
        out.append(manifest)
    return out


def extension_inventory(vault: Path) -> dict[str, list[dict[str, Any]]]:
    """Return {enabled: [...], invalid: [...], disabled: [...]} for the registry.

    Invalid extensions are reported with their errors instead of being dropped.
    Unregistered manifests found under extensions/ are reported as invalid.
    """
    enabled: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    disabled: list[dict[str, Any]] = []
    registered = set()
    for extension_id, entry in sorted(registry_entries(vault).items()):
        registered.add(str(extension_id))
        if not isinstance(entry, dict):
            invalid.append({"id": str(extension_id), "path": "", "errors": ["registry entry must be a mapping"]})
            continue
        rel = str(entry.get("path") or "")
        target, path_error = safe_workspace_relative_path(vault, rel) if rel else (None, "registry entry has no path")
        if path_error or target is None:
            invalid.append({"id": str(extension_id), "path": rel, "errors": [path_error or "bad path"]})
            continue
        manifest, errors, warnings = validate_manifest(vault, target)
        row = {
            "id": str(extension_id),
            "path": rel,
            "name": manifest.get("name") or str(extension_id),
            "capabilities": provided_capabilities(manifest),
            "activation": str(manifest.get("activation") or "matched"),
            "summary": manifest.get("summary") or "",
            "applies_to": {k: v for k, v in normalize_applies_to(manifest.get("applies_to"))[0].items() if k != "__legacy_modes__"},
            "enforcement": str((manifest.get("owns") or {}).get("enforcement") or "advisory") if isinstance(manifest.get("owns"), dict) else "advisory",
            "warnings": warnings,
        }
        if errors:
            row["errors"] = errors
            invalid.append(row)
        elif entry.get("enabled", False):
            enabled.append(row)
        else:
            disabled.append(row)
    for extension_id, ext_dir in scan_extension_dirs(vault).items():
        if extension_id not in registered:
            invalid.append({
                "id": extension_id,
                "path": ext_dir.relative_to(vault.resolve()).as_posix() if ext_dir.is_relative_to(vault.resolve()) else "",
                "errors": ["extension folder is not registered in _system/extensions.yaml; install it with install_extension"],
            })
    return {"enabled": enabled, "invalid": invalid, "disabled": disabled}


def ownership_policies(vault: Path) -> list[dict[str, Any]]:
    """Return normalized ownership declarations for enabled extensions."""
    policies: list[dict[str, Any]] = []
    for manifest in enabled_extension_manifests(vault):
        owns = manifest.get("owns")
        if not isinstance(owns, dict):
            continue
        enforcement = str(owns.get("enforcement") or "advisory")
        policies.append(
            {
                "extension_id": manifest.get("_extension_id") or manifest.get("id"),
                "name": manifest.get("name") or manifest.get("_extension_id") or manifest.get("id"),
                "path": manifest.get("_extension_path") or "",
                "capabilities": _owned_capabilities(manifest, owns),
                "workspace_paths": _list(owns.get("workspace_paths")),
                "tags": _list(owns.get("tags")),
                "provider_tools": _list(owns.get("provider_tools")) + provided_tool_patterns(manifest),
                "enforcement": enforcement,
                "entrypoints": manifest.get("entrypoints") if isinstance(manifest.get("entrypoints"), dict) else {},
                "applies_to": manifest.get("applies_to") if isinstance(manifest.get("applies_to"), dict) else {},
            }
        )
    return policies


def _normalize_relpath(path: str) -> str:
    return str(path).replace("\\", "/").lstrip("/")


def _path_matches(pattern: str, relpath: str) -> bool:
    pattern = _normalize_relpath(pattern)
    relpath = _normalize_relpath(relpath)
    return fnmatch(relpath, pattern) or fnmatch(relpath.removesuffix(".md"), pattern.removesuffix(".md"))


def _tag_matches(pattern: str, tag: str) -> bool:
    return fnmatch(str(tag), str(pattern))


def blocking_workspace_owner(
    vault: Path,
    *,
    path: str | None = None,
    tags: list[str] | None = None,
    operation: str = "write",
) -> dict[str, Any] | None:
    """Return the fail-closed owner that blocks a workspace mutation, if any."""
    relpath = _normalize_relpath(path or "")
    tag_list = [str(tag) for tag in (tags or [])]
    for policy in ownership_policies(vault):
        if policy.get("enforcement") != "fail_closed":
            continue
        matched_by = ""
        for pattern in policy.get("workspace_paths", []):
            if relpath and _path_matches(str(pattern), relpath):
                matched_by = f"path:{pattern}"
                break
        if not matched_by:
            for pattern in policy.get("tags", []):
                if any(_tag_matches(str(pattern), tag) for tag in tag_list):
                    matched_by = f"tag:{pattern}"
                    break
        if matched_by:
            return {
                "extension_id": policy.get("extension_id"),
                "name": policy.get("name"),
                "capabilities": policy.get("capabilities", []),
                "enforcement": policy.get("enforcement"),
                "matched_by": matched_by,
                "operation": operation,
                "tool_contract": (policy.get("entrypoints") or {}).get("tool_contract", ""),
            }
    return None


def owned_write_error(owner: dict[str, Any]) -> dict[str, Any]:
    capability = ", ".join(str(c) for c in owner.get("capabilities", []) if c) or "declared capability"
    contract = owner.get("tool_contract") or "the extension instructions"
    return _common.error(
        "workspace write blocked by enabled extension ownership: "
        f"{owner.get('extension_id')} owns {capability} ({owner.get('matched_by')}) "
        "with fail_closed enforcement. Load and follow the extension contract "
        f"before mutating this state; see {contract}.",
        blocked=True,
        extension_id=owner.get("extension_id"),
        capability=capability,
        enforcement=owner.get("enforcement"),
        matched_by=owner.get("matched_by"),
        operation=owner.get("operation"),
        tool_contract=owner.get("tool_contract") or "",
    )
