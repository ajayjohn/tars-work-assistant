#!/usr/bin/env python3
"""SessionStart hook. Observability-only — never exits non-zero.

Banner composition (v3.3):

  0. Unexpanded TARS_VAULT_PATH env var — highest priority; if the MCP config
     passes "${TARS_VAULT_PATH}" as a literal string, writes will land in a
     mis-named directory.  Block and instruct immediately.
  1. Worktree isolation — if CWD is inside a .claude/worktrees/ path, surface
     a prominent notice so the user knows workspace writes go through the MCP
     server and offer the two operating modes.
  2. install.yaml mismatch warning.
  3. Legacy-vault notice when install.yaml is missing.
  4. tools-registry.yaml stale or missing (TTL = 24h).
  5. Cron-job health: any job with id: null or status != registered surfaces
     as a notice.  Re-registration runs in the user's session via /welcome
     step 7 (hooks cannot call MCP tools).
"""
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone, date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from _common import (
    append_telemetry,
    session_marker,
    enabled_extension_policies,
    extension_rows,
    load_extension_runtime,
    write_extension_runtime,
    pop_advisory_skips,
    read_install_pointer,
    in_recursion,
    pop_hook_errors,
    record_hook_error,
    sync_pointer_guards,
    is_notice_suppressed,
    mark_notice_acknowledged,
    read_event,
    read_install_config,
    resolve_vault,
    write_output,
)


_REGISTRY_TTL_SECONDS = 24 * 60 * 60  # 24h


def _unexpanded_env_notice(status: dict) -> str:
    """Highest-priority banner: TARS_VAULT_PATH contains a shell variable literal."""
    if not status.get("unexpanded_env"):
        return ""
    raw = status.get("raw_env_value", "${TARS_VAULT_PATH}")
    return (
        f"TARS setup needs attention: TARS_VAULT_PATH is still the literal value "
        f'"{raw}". Set it to your real workspace path before writing.'
    )


def _worktree_notice() -> str:
    """Surface a clear notice when the session is running inside a git worktree."""
    cwd = os.getcwd()
    # Both .claude/worktrees/ (standard Claude Code path) and any path that
    # has /.git/worktrees/ ancestry indicate worktree isolation.
    in_worktree = ".claude/worktrees/" in cwd or "/.git/worktrees/" in cwd
    if not in_worktree:
        # Also check via git — the working directory may be a detached worktree
        # without the canonical path substring.
        try:
            import subprocess
            result = subprocess.run(
                ["git", "rev-parse", "--show-toplevel"],
                capture_output=True, text=True, timeout=3
            )
            if result.returncode == 0:
                toplevel = result.stdout.strip()
                worktree_result = subprocess.run(
                    ["git", "worktree", "list", "--porcelain"],
                    capture_output=True, text=True, cwd=toplevel, timeout=3
                )
                if worktree_result.returncode == 0:
                    worktrees = [
                        line.split(" ", 1)[1]
                        for line in worktree_result.stdout.splitlines()
                        if line.startswith("worktree ")
                    ]
                    # If there are multiple worktrees and CWD is not the main one
                    if len(worktrees) > 1 and worktrees and cwd != worktrees[0]:
                        in_worktree = True
        except Exception:
            pass

    if not in_worktree:
        return ""

    # Extract branch name from CWD or git
    branch = ""
    try:
        import subprocess
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=3
        )
        if result.returncode == 0:
            branch = result.stdout.strip()
    except Exception:
        pass

    profile_populated = False
    try:
        vault, status = resolve_vault()
        if vault:
            cfg = vault / "_system" / "config.md"
            install = status.get("install") or read_install_config(vault) or {}
            text = cfg.read_text(encoding="utf-8") if cfg.is_file() else ""
            profile_populated = bool(install) and bool(
                re.search(r"^tars-user-name:\s*[\"']?[^\"'\s].*$", text, re.MULTILINE)
            )
    except Exception:
        profile_populated = False

    if not profile_populated:
        return (
            "You are running TARS from a git worktree. To try TARS, point it at a "
            "local Markdown workspace and run `/welcome` for setup.\n\n"
            "Framework development docs: docs/ARCHITECTURE.md, CONTRIBUTING.md."
        )

    branch_label = f" (`{branch}`)" if branch else ""
    return (
        f"⚠️  TARS WORKTREE SESSION: This session is running in an isolated git "
        f"worktree{branch_label}.\n\n"
        "   Files created via the git filesystem will NOT appear in your main\n"
        "   workspace until merged. TARS workspace writes go through the\n"
        "   tars-vault MCP server and land in the active workspace immediately.\n\n"
        "   Choose how to proceed:\n"
        "   [1] Knowledge-work mode (default) — /meeting, /learn, /briefing,\n"
        "       /tasks, /answer: writes go to your active TARS workspace.\n"
        "   [2] Framework/code mode — modifying skills, scripts, templates:\n"
        "       changes stay in this worktree; merge explicitly when done.\n\n"
        "   To list, merge, or prune active worktrees: run /maintain worktrees"
    )


def _vault_notice(status: dict) -> str:
    if status.get("mismatch"):
        install = status.get("install") or {}
        stored = install.get("workspace_path") or install.get("vault_path") or "(unset)"
        return (
            "TARS install warning: this folder does not match the recorded workspace. "
            f"Recorded path: {stored}. Run `/welcome --relocate` before writing here."
        )
    if status.get("source") == "cwd-config":
        return (
            "TARS setup is incomplete here. Run `/welcome` to finish workspace setup."
        )
    return ""


def _claude_home_workspace_notice(vault: Path | None) -> str:
    if vault is None:
        return ""
    try:
        home_claude = (Path.home() / ".claude").resolve()
        resolved = vault.expanduser().resolve()
        if not resolved.is_relative_to(home_claude):
            return ""
    except Exception:
        return ""
    if (vault / "_system" / "install.yaml").is_file():
        return ""
    return (
        "TARS configuration warning: the active workspace resolves under ~/.claude. "
        "That folder is usually application state, not a transparent TARS workspace. "
        "Use a folder such as ~/Documents/TARS Workspace and run `/welcome` again."
    )


def _schedule_notice(vault: Path) -> str:
    """Jobs in the `schedule` setting the scheduler does not have, has in an older
    form (time or stored prompt), or still runs after they were taken out."""
    try:
        _helper_repair()
        from tars_vault.tools.scheduled_jobs import jobs_from_settings, pending
        jobs, _problems = jobs_from_settings(vault)
        counts = pending(vault)
    except Exception:
        return ""
    if not jobs and not counts["removed"]:
        # Nothing scheduled: the sweep and briefing preparation never run unattended.
        if is_notice_suppressed(vault, "schedules_not_configured"):
            return ""
        mark_notice_acknowledged(vault, "schedules_not_configured")
        return ("No TARS jobs are scheduled, so the sweep and briefing preparation only run when you ask. "
                "Say \"set up my schedules\" to choose times.")
    said = [f"{counts[key]} {text}" for key, text in (
        ("new", "not registered yet"), ("changed", "changed since they were registered"),
        ("removed", "removed from your settings but still registered")) if counts[key]]
    if not said:
        return ""
    if is_notice_suppressed(vault, "schedules_not_registered"):
        return ""
    mark_notice_acknowledged(vault, "schedules_not_registered")
    return (f"Scheduled TARS jobs need an update: {', '.join(said)}. "
            "Say \"set up my schedules\" to bring them in line.")


def _live_plugin_version() -> str:
    try:
        import json

        data = json.loads((ROOT.parent / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        return str(data.get("version") or "")
    except Exception:
        return ""


def _housekeeping_version(vault: Path) -> str:
    target = vault / "_system" / "housekeeping-state.yaml"
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    for line in text.splitlines():
        m = re.match(r"^\s*plugin_version\s*:\s*(.*?)\s*$", line)
        if m:
            return m.group(1).strip().strip('"').strip("'")
    return ""


def _install_value(vault: Path, key: str) -> str:
    install = read_install_config(vault) or {}
    value = install.get(key)
    return str(value or "")


def _stamp_install_version(vault: Path, version: str) -> None:
    target = vault / "_system" / "install.yaml"
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return
    lines = []
    found = False
    for raw in text.splitlines():
        if re.match(r"^\s*plugin_version\s*:", raw):
            lines.append(f'plugin_version: "{version}"')
            found = True
        else:
            lines.append(raw)
    if not found:
        lines.append(f'plugin_version: "{version}"')
    try:
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        return


def _parse_iso_date(value: str) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None


def _version_drift_notice(vault: Path) -> str:
    live = _live_plugin_version()
    recorded = _install_value(vault, "plugin_version")
    if not live or not recorded or recorded == live:
        return ""
    if _housekeeping_version(vault) not in ("", live):
        return ""
    if is_notice_suppressed(vault, "version_drift"):
        return ""
    _stamp_install_version(vault, live)
    mark_notice_acknowledged(vault, "version_drift")
    return f"TARS was upgraded from {recorded} to {live}. No migration needed; refreshing your install record."


def _welcome_back_notice(vault: Path) -> str:
    last = _parse_iso_date(_install_value(vault, "last_session_at"))
    if not last:
        return ""
    days = (date.today() - last).days
    if days < 30 or is_notice_suppressed(vault, "welcome_back", ttl_days=30):
        return ""
    mark_notice_acknowledged(vault, "welcome_back")
    ledger = _activity_ledger(vault)
    note_count = _ledger_int(ledger, "active_file_count", 0)
    detail = "Your workspace is still light" if note_count < 20 else "There may be useful changes to catch up on"
    return f"Welcome back. You haven't used TARS in {days} days. {detail}. Say \"catch me up\" or run `/briefing` for a 60-second summary."


def _pollution_notice(vault: Path) -> str:
    ledger = _activity_ledger(vault)
    if ledger:
        polluted = _ledger_int(ledger, "frontmatter_pollution_count", 0)
        if polluted == 0 or is_notice_suppressed(vault, "frontmatter_pollution"):
            return ""
        mark_notice_acknowledged(vault, "frontmatter_pollution")
        return f"{polluted} note(s) use non-TARS frontmatter and won't show up in structured search. Run `/lint --fix-prefixes` to migrate."

    allowed = {"tags", "aliases"}
    polluted = 0
    for md in vault.rglob("*.md"):
        rel = str(md.relative_to(vault)).replace("\\", "/")
        if rel.startswith(("_system/", "archive/")):
            continue
        try:
            text = md.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        fm = _parse_frontmatter_only(text)
        if not fm:
            continue
        if any((k not in allowed and not k.startswith("tars-")) for k in fm):
            polluted += 1
    if polluted == 0 or is_notice_suppressed(vault, "frontmatter_pollution"):
        return ""
    mark_notice_acknowledged(vault, "frontmatter_pollution")
    return f"{polluted} note(s) use non-TARS frontmatter and won't show up in structured search. Run `/lint --fix-prefixes` to migrate."


def _parse_frontmatter_only(text: str) -> dict[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.DOTALL)
    if not m:
        return {}
    out: dict[str, str] = {}
    for raw in m.group(1).splitlines():
        if ":" not in raw or raw.startswith(" "):
            continue
        key, _, value = raw.partition(":")
        out[key.strip()] = value.strip()
    return out


def _parse_scalar(value: str) -> str | int | None:
    raw = value.strip().strip('"').strip("'")
    if raw.lower() in ("null", "~", "none"):
        return None
    try:
        return int(raw)
    except ValueError:
        return raw


def _activity_ledger(vault: Path) -> dict:
    """Read the tiny derived state capsule if it has been materialized.

    This intentionally parses only the one-level YAML shape written by the
    tars-vault activity ledger. If the capsule is absent or still a null seed,
    callers can fall back to legacy lightweight checks.
    """
    target = vault / "_system" / "activity-ledger.yaml"
    if not target.is_file():
        return {}
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    out: dict[str, object] = {}
    current: str | None = None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw.startswith(" ") and ":" in raw:
            key, _, value = raw.partition(":")
            key = key.strip()
            value = value.strip()
            if value:
                out[key] = _parse_scalar(value)
                current = None
            else:
                out[key] = {}
                current = key
            continue
        if current and raw.startswith("  ") and ":" in raw:
            key, _, value = raw.strip().partition(":")
            nested = out.get(current)
            if isinstance(nested, dict):
                nested[key.strip()] = _parse_scalar(value.strip())
    if not out.get("generated_at"):
        return {}
    return out


def _ledger_int(ledger: dict, key: str, default: int = 0) -> int:
    value = ledger.get(key)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _ledger_nested_int(ledger: dict, section: str, key: str, default: int = 0) -> int:
    nested = ledger.get(section)
    if not isinstance(nested, dict):
        return default
    try:
        return int(nested.get(key))
    except (TypeError, ValueError):
        return default


def _state_aware_lines(vault: Path) -> list[str]:
    """Power-user state insights. Each insight: at most one line.

    Staleness is judged by `tars-modified` in frontmatter (the workspace's
    truth) rather than filesystem mtime, which gets reset by backups, copies,
    or git checkouts.
    """
    lines: list[str] = []
    ledger = _activity_ledger(vault)
    if ledger:
        overdue = _ledger_nested_int(ledger, "overdue_tasks", "count")
        if overdue:
            lines.append(f"{overdue} task(s) are overdue. Say \"triage my tasks\" to work through them.")

        pending = _ledger_nested_int(ledger, "inbox", "pending_count")
        if pending:
            lines.append(f"{pending} item(s) waiting in your inbox. Say \"process inbox\" to work through them.")
        return lines

    today = date.today()
    cutoff = today - timedelta(days=30)

    overdue = 0
    today_iso = today.isoformat()
    for task_root in (vault / "tasks", vault / "memory" / "tasks"):
        if not task_root.is_dir():
            continue
        for md in task_root.rglob("*.md"):
            try:
                fm = _parse_frontmatter_only(md.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                continue
            if "tars/task" in fm.get("tags", "") and fm.get("tars-status", "open") in ("open", "in-progress"):
                due = fm.get("tars-due", "").strip('"').strip("'")
                if due and due < today_iso:
                    overdue += 1
    if overdue:
        lines.append(f"{overdue} task(s) are overdue. Say \"triage my tasks\" to work through them.")

    inbox_dir = vault / "inbox" / "pending"
    pending = 0
    if inbox_dir.is_dir():
        pending = sum(1 for p in inbox_dir.iterdir() if p.is_file())
    if pending:
        lines.append(f"{pending} item(s) waiting in your inbox. Say \"process inbox\" to work through them.")
    return lines


DIGEST_BUDGET = 1200

PREFLIGHT_RULE = (
    "Pre-flight (every workflow, natural-language request, scheduled run and subagent brief): "
    "call resolve_extension(skill, mode) and read each id in `load` to the end with "
    "read_extension (page with offset until complete). Subagents get those instructions "
    "or leave provider calls to you. Branch on resolve_capability's `resolution`."
)
MEMORY_RULE = (
    "Memory: in this workspace, requests to remember, save or note something durable go to the TARS "
    "learn skill (memory/ notes via the helper), never to the host's own memory files."
)


def _skill_scope(applies_to: dict) -> str:
    bits = []
    for skill, modes in applies_to.items():
        bits.append(f"{skill}({'/'.join(modes)})" if modes else skill)
    return ", ".join(bits) or "all skills"


_INDEXED_DIRS = ("memory", "journal", "contexts", "archive/transcripts")


def _index_drift(vault: Path, cap: int = 5000) -> int:
    """Count indexed-tier notes modified after the search index (0 if no index)."""
    db = vault / "_system" / "search.db"
    if not db.is_file():
        return 0
    stamp = db.stat().st_mtime
    count = seen = 0
    for rel in _INDEXED_DIRS:
        root = vault / rel
        if not root.is_dir():
            continue
        for md in root.rglob("*.md"):
            seen += 1
            if seen > cap:
                return count
            try:
                if md.stat().st_mtime > stamp + 1:
                    count += 1
            except OSError:
                continue
    return count


def _helper_repair():
    """Import the helper's repair module from the plugin (None if unavailable)."""
    src = Path(__file__).resolve().parents[1] / "mcp" / "tars-vault" / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    from tars_vault import repair  # noqa: WPS433 (runtime import by design)
    return repair


def _auto_repair(vault: Path) -> dict:
    """Safe repairs: every session re-index notes edited outside TARS; once a day
    restore a missing schema, upgrade it to the installed plugin's, register the
    install pointer, sweep stray backups, record the installed version and count
    keys outside the schema. Returns {actions, keys}."""
    out: dict = {"actions": [], "keys": {}}
    try:
        repair = _helper_repair()
    except Exception as exc:
        record_hook_error("session-start", exc, vault)
        return out
    try:
        if _index_drift(vault):
            msg = repair.refresh_index(vault, budget_s=2.0)
            if msg:
                out["actions"].append(msg)
        state = load_extension_runtime(vault)
        cached = state.get("daily_repair") if isinstance(state.get("daily_repair"), dict) else {}
        today = date.today().isoformat()
        if cached.get("date") == today:
            out["keys"] = cached.get("keys") or {}
            return out
        actions = []
        for fn in (repair.restore_schema, repair.upgrade_schema, repair.register_pointer, repair.sweep_backups,
                   repair.host_memory_setting, repair.record_version):
            msg = fn(vault)
            if msg:
                actions.append(msg)
        keys = repair.keys_outside_schema(vault)
        state = load_extension_runtime(vault)
        state["daily_repair"] = {"date": today, "keys": keys}
        write_extension_runtime(vault, state)
        out["actions"].extend(actions)
        out["keys"] = keys
    except Exception as exc:
        record_hook_error("session-start", exc, vault)
    return out


def _session_digest(vault: Path, status: dict) -> str:
    """Always-on block: workspace, pre-flight rule, extensions, health."""
    try:
        sync_pointer_guards(vault)
    except Exception:
        pass
    enabled, invalid = extension_rows(vault)
    lines = [f"TARS digest — workspace: {vault} (via {status.get('source')})", PREFLIGHT_RULE, MEMORY_RULE]
    ext_lines = []
    policies = {p["extension_id"]: p for p in enabled_extension_policies(vault)}
    for row in enabled:
        caps = ",".join(row["capabilities"]) or "-"
        if row["activation"] == "always":
            line = f"- {row['id']} [{caps}] always: {row['summary'][:200]}"
        else:
            line = f"- {row['id']} [{caps}] load for {_skill_scope(row['applies_to'])}"
        policy = policies.get(row["id"]) or {}
        tools = [str(t) for t in policy.get("provider_tools", [])]
        if tools and policy.get("enforcement") in {"required", "fail_closed"}:
            line += f" — load before calling {', '.join(tools[:3])}"
            if len(tools) > 3:
                line += f" (+{len(tools) - 3})"
        ext_lines.append(line)
    for row in invalid:
        ext_lines.append(f"- INVALID {row['id']}: {'; '.join(row.get('errors', []))[:160]}")
    repaired = _auto_repair(vault)
    if repaired["actions"]:
        lines.append("Auto-repaired: " + "; ".join(repaired["actions"]) + ".")
    keys = repaired.get("keys") or {}
    if keys.get("automatic") or keys.get("need_decision"):
        lines.append(
            f"Schema keys: {keys.get('notes', 0)} note(s) use keys outside their schema. Offer /doctor: it shows "
            f"the migrate_keys plan ({keys.get('automatic', 0)} automatic mapping(s), {keys.get('need_decision', 0)} "
            "keep/drop question(s)) and rewrites notes only after the owner agrees."
        )
    if ext_lines:
        lines.append("Extensions:")
        lines.extend(ext_lines)
    target = vault / "_system" / "tools-registry.yaml"
    try:
        age_h = (time.time() - target.stat().st_mtime) / 3600 if target.is_file() else None
    except OSError:
        age_h = None
    if age_h is None or age_h > _REGISTRY_TTL_SECONDS / 3600:
        lines.append(
            "Integrations: once today, call refresh_integrations(session_tools=[every tool name you can see])."
        )
    try:
        errors = pop_hook_errors(vault)
    except Exception:
        errors = []
    try:
        recorded = str(read_install_pointer().get("workspace_path") or "")
        if not recorded or Path(recorded).expanduser().resolve() != Path(vault).resolve():
            lines.append("Install pointer missing or stale: run /doctor to register this workspace for scheduled runs.")
    except Exception:
        pass
    try:
        skips = pop_advisory_skips(vault)
    except Exception:
        skips = {}
    if skips:
        listed = ", ".join(f"{k} ({v})" for k, v in sorted(skips.items()))
        lines.append(f"Advisory extensions skipped since last session: {listed}. Load them before calling their tools.")
    try:
        drift = _index_drift(vault)
    except Exception:
        drift = 0
    if drift:
        lines.append(f"Search index still behind by {drift} note(s) after the time-boxed refresh; /doctor finishes it.")
    if errors:
        lines.append(f"Hook errors since last session: {len(errors)} (latest {errors[-1].get('hook')}: {errors[-1].get('error', '')[:120]}). Run /doctor.")
    return _fit_budget(lines, DIGEST_BUDGET)


def _fit_budget(lines: list[str], budget: int) -> str:
    out: list[str] = []
    used = 0
    for index, line in enumerate(lines):
        cost = len(line) + 1
        if used + cost > budget - 100:
            remaining = len(lines) - index
            out.append(f"… {remaining} more line(s) truncated; run list_extensions for the full list.")
            break
        out.append(line)
        used += cost
    return "\n".join(out)


def _build_context(vault: Path | None, status: dict) -> str:
    parts: list[str] = []

    # Unexpanded env var is a blocking error — surface first, skip remaining checks.
    unexpanded = _unexpanded_env_notice(status)
    if unexpanded and vault is None:
        parts.append(unexpanded)
        return "\n\n".join(parts)

    # Empty-folder hint: fires when no TARS workspace is reachable.
    # That includes (a) resolver returned nothing, or (b) resolver returned an
    # env- or CWD-rooted path that has no _system/ directory yet. Suppressed
    # inside the plugin's own checkout so framework devs aren't pestered.
    def _looks_like_workspace(p: Path | None) -> bool:
        if p is None:
            return False
        sys_dir = p / "_system"
        if not sys_dir.is_dir():
            return False
        return any(
            (sys_dir / name).is_file()
            for name in ("install.yaml", "config.md", "schemas.yaml")
        )

    def _is_plugin_checkout(p: Path | None) -> bool:
        if p is None:
            return False
        try:
            real = p.resolve()
        except (OSError, RuntimeError):
            return False
        if (real / ".claude-plugin" / "plugin.json").is_file():
            return True
        parts = real.parts
        return any(
            seg in parts
            for seg in (".claude/plugins/cache", ".claude/plugins/marketplaces")
        )

    if not _looks_like_workspace(vault) and not _is_plugin_checkout(vault):
        return "This folder isn't a TARS workspace yet. Run `/welcome` to set one up."

    # Worktree isolation notice (informational, non-blocking).
    worktree = _worktree_notice()
    if worktree:
        parts.append(worktree)

    vault_note = _vault_notice(status)
    if vault_note:
        parts.append(vault_note)
    claude_home = _claude_home_workspace_notice(vault)
    if claude_home:
        parts.append(claude_home)
    if vault and status.get("source") in ("env", "cwd-install", "cwd-config", "install-pointer"):
        # Version drift is read before the digest's auto-repair records the
        # installed version, so the upgrade notice still reaches the owner.
        notices = [_welcome_back_notice(vault), _version_drift_notice(vault)]
        digest = _session_digest(vault, status)
        if digest:
            parts.insert(0, digest)
        for line in (*notices, _pollution_notice(vault)):
            if line:
                parts.append(line)
        parts.extend(_state_aware_lines(vault))
        schedules = _schedule_notice(vault)
        if schedules:
            parts.append(schedules)
    return "\n\n".join(parts)


def main() -> int:
    event = read_event()
    if in_recursion():
        return 0
    vault, status = resolve_vault()
    if vault is not None:
        session_marker(vault, event)
        append_telemetry(vault, {"event": "session_start", "session_id": event.get("session_id", ""),
                                 "source": event.get("source", "")})
    context = _build_context(vault, status)
    if vault is not None:
        _record_digest(vault, context)
    write_output({"hookSpecificOutput": {"additionalContext": context}})
    return 0


def _record_digest(vault: Path, context: str) -> None:
    """Remember what this hook emitted, so /doctor can compare it with what a
    session reports seeing (some hosts do not surface hook context)."""
    try:
        from datetime import datetime, timezone

        enabled, _invalid = extension_rows(vault)
        state = load_extension_runtime(vault)
        state["last_digest"] = {
            "at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "chars": len(context),
            "has_digest": "TARS digest" in context,
            "always_on": [row["id"] for row in enabled if row.get("activation") == "always"],
        }
        write_extension_runtime(vault, state)
    except Exception as exc:
        record_hook_error("session-start", exc, vault)


if __name__ == "__main__":
    try:
        rc = main()
    except Exception as exc:  # pragma: no cover
        sys.stderr.write(f"session-start hook error: {exc}\n")
        record_hook_error("session-start", exc)
        rc = 0  # never block the session
    sys.exit(rc)
