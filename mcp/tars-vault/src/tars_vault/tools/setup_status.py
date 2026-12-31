"""setup_status — How far setup is, worked out from what the workspace shows.

``/welcome``, ``/help``, ``/doctor`` and the board all ask here, so they agree.
Nothing is ticked by hand: a step is done when its evidence is there (settings,
enabled extensions, the last test or read of each connection, people and
focus-area notes, a connected board, registered jobs), and open again when the
evidence goes away. Reading never writes a file.

Actions:
  status   (default) -> steps, each ``done``, ``skipped`` or ``open`` with its
           evidence, the phrase to say and what is lost without it; ``next``,
           the first open step; ``finished``. The ``tools`` step lists every
           connection as ``working``, ``connected`` (set up before tests were
           kept), ``needs_you``, ``broken``, ``missing`` or ``not_used``.
  skip     {step} -> not now. ``tools.<capability>`` marks one tool as not used.
  dismiss  {step} -> the same, and do not offer it again.
  reset    {step?} -> forget the skip; without a step, every skip.
           Skips and dismissals are all this tool keeps in
           ``_system/maturity.yaml``, and evidence wins over them.
  tested   {capability, result: passed|failed} -> when a ready-made connection was
           last tried and how it went, never what was read. A connection served by
           an extension keeps its test with ``validate_extension`` instead.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from .. import _common, integrations, settings, state
from . import extension_common as ext

MATURITY_REL = "_system/maturity.yaml"
TESTS_REL = "_system/connections.json"

# step -> (label, phrase to say, what is lost without it)
STEPS: dict[str, tuple[str, str, str]] = {
    "basics": ("Basics", "set up TARS", "TARS has no workspace to keep anything in"),
    "tools": ("Your tools", "add a connection", "TARS only knows what you paste or tell it"),
    "people": ("People", "set up my people", "TARS cannot tell whose messages matter most, and 1:1s are not prepared"),
    "areas": ("Focus areas", "set up my focus areas", "TARS cannot tell which work matters most to you"),
    "unseen": ("What TARS cannot see", "tell TARS what it can't see",
               "TARS uses its usual questions and time to ask about calls and talks that leave no trace"),
    "board": ("Board", "set up my board", "there is no page with your day; you ask in Claude instead"),
    "schedule": ("Schedule", "set up my schedules", "nothing is prepared before you ask"),
}
# capability -> what the owner calls it
TOOLS = {"calendar": "calendar", "email": "mail", "messages": "chats", "tasks": "tasks",
         "meeting-recording": "meeting recordings", "documents": "documents"}
NEEDED = ("calendar", "email")  # the others add to a day, these two make one
USABLE = ("working", "connected")
GOOD_READ = ("ok", "partial")
SOURCE_NAMES = {"mail": "email", "chat": "messages", "chats": "messages", "recordings": "meeting-recording"}
MANY_PEOPLE = 3  # notes that count as "people are set up" when no setting names anyone


def _count(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def _when(value: Any) -> datetime:
    try:
        return datetime.fromisoformat(str(value)).astimezone()
    except ValueError:
        return datetime.fromtimestamp(0).astimezone()


def _notes(vault: Path, folder: str) -> int:
    root = vault / "memory" / folder
    return sum(1 for p in root.rglob("*.md") if not p.name.startswith(("_", "."))) if root.is_dir() else 0


def _choices(vault: Path) -> tuple[set[str], set[str]]:
    """(skipped, dismissed). A workspace that turned the old reminders off keeps them off."""
    data = ext.load_yaml_file(vault / MATURITY_REL)
    kept = data.get("setup")
    if isinstance(kept, dict):
        return set(ext._list(kept.get("skipped") or None)), set(ext._list(kept.get("dismissed") or None))
    old = data.get("deferred_setup")
    return set(), set(STEPS) if isinstance(old, dict) and old.get("dismissed") is True else set()


# --- connections -------------------------------------------------------------------

def _tries(vault: Path) -> dict[str, list[tuple[datetime, bool, str]]]:
    """capability -> every known try as (time, worked, last time it worked)."""
    out: dict[str, list[tuple[datetime, bool, str]]] = {}
    health = state.load(vault / "_system" / "sweep-state.json").get("health")
    for source, row in (health.items() if isinstance(health, dict) else []):
        if isinstance(row, dict) and row.get("at"):
            good = str(row.get("status") or "").lower() in GOOD_READ
            name = str(source).lower()
            out.setdefault(integrations.canonical_capability(SOURCE_NAMES.get(name, name)), []).append(
                (_when(row["at"]), good, str(row["at"] if good else row.get("last_ok") or "")))
    for cap, row in state.load(vault / TESTS_REL).items():
        if isinstance(row, dict) and row.get("at"):
            out.setdefault(cap, []).append((_when(row["at"]), row.get("result") == "passed", str(row.get("last_ok") or "")))
    return out


def _tool_row(vault: Path, cap: str, inventory: dict[str, list[dict[str, Any]]], tries: list[tuple[datetime, bool, str]],
              unused: bool) -> dict[str, Any]:
    label = TOOLS[cap]
    entries = ext.registry_entries(vault)
    mine = {kind: [e for e in rows if cap in (e.get("capabilities") or []) and e["id"] in entries]
            for kind, rows in inventory.items()}
    tries = list(tries)
    for row in mine["enabled"]:
        entry = entries[row["id"]]
        if entry.get("last_test") and entry.get("last_test_at"):
            good = entry["last_test"] == "passed"
            tries.append((_when(entry["last_test_at"]), good, str(entry["last_test_at"] if good else "")))
    found = integrations.resolve(vault, cap)
    chosen = bool(mine["enabled"]) or str(found.get("source")).startswith("preference:")
    reachable = found.get("resolution") in (integrations.RESOLVED, integrations.AMBIGUOUS)
    broken_ext = [e["id"] for e in mine["invalid"] if entries[e["id"]].get("enabled")]
    last = max(tries, key=lambda t: t[0], default=None)
    good_times = [t[2] for t in tries if t[2]]
    last_ok = max(good_times, key=_when, default="")
    day = last_ok[:10]
    if broken_ext and not mine["enabled"]:
        status, why = "broken", f"the extension {broken_ext[0]} no longer passes its check"
    elif last and last[1]:
        status, why = "working", f"last read {last[0].date().isoformat()}"
    elif last and (last_ok or chosen):
        status = "broken"
        why = f"worked until {day}, " if day else ""
        why += f"the last try on {last[0].date().isoformat()} failed"
    elif last and reachable:
        status, why = "needs_you", f"Claude reaches it, but the test on {last[0].date().isoformat()} failed"
    elif chosen:
        status, why = "connected", "set up; no test on record"
    elif mine["disabled"]:
        entry = entries[mine["disabled"][0]["id"]]
        status = "needs_you"
        why = "an extension is written but not turned on" + (": its test failed" if entry.get("last_test") == "failed"
                                                               else "" if entry.get("last_test") else ": not tested yet")
    elif reachable:
        status, why = "needs_you", "Claude reaches it; no test read yet"
    else:
        status, why = "missing", "not connected"
    if unused and status not in USABLE:
        status, why = "not_used", "you said you do not use it with TARS"
    if cap == "messages" and status in USABLE:
        scope = ext.message_scope(vault)
        why += f"; {_count(len(scope), 'chat')} chosen" if scope else "; no chats chosen, so none are read"
    say = {"broken": f"TARS can't see my {label}", "needs_you": f"connect my {label} to TARS",
           "missing": f"connect my {label} to TARS"}.get(status, "")
    return {"capability": cap, "label": label, "status": status, "evidence": why, "last_ok": last_ok, "say": say,
            "extension": next((e["id"] for kind in ("enabled", "invalid", "disabled") for e in mine[kind]), "")}


def connections(vault: Path) -> list[dict[str, Any]]:
    skipped, dismissed = _choices(vault)
    inventory, tries = ext.extension_inventory(vault), _tries(vault)
    return [_tool_row(vault, cap, inventory, tries.get(cap, []), f"tools.{cap}" in skipped | dismissed) for cap in TOOLS]


# --- steps -------------------------------------------------------------------------

def _basics(vault: Path, value: Any) -> tuple[bool, str]:
    if not all((vault / "_system" / name).is_file() for name in ("config.md", "install.yaml")):
        return False, "no TARS workspace here yet"
    text = _common.read_note_text(vault / "_system" / "config.md")
    named = value("user.name") or (_common.note_payload(text).get("frontmatter") or {}).get("tars-user-name")
    return (True, "the workspace is set up and knows your name") if named else (False, "the workspace exists but has no name for you")


def _tools(rows: list[dict[str, Any]]) -> tuple[str, str, str]:
    """(status, evidence, phrase)."""
    said = {"working": "working", "connected": "connected", "broken": "stopped working", "needs_you": "not tested or turned on",
            "missing": "not connected", "not_used": "not used"}
    parts = [f"{', '.join(r['label'] for r in rows if r['status'] == kind)}: {words}" for kind, words in said.items()
             if any(r["status"] == kind for r in rows)]
    broken = [r for r in rows if r["status"] == "broken"]
    needed = [r for r in rows if r["capability"] in NEEDED and r["status"] not in (*USABLE, "not_used")]
    say = (broken or needed or [{"say": STEPS["tools"][1]}])[0]["say"]
    if broken or needed:
        status = "open"
    else:
        status = "done" if any(r["status"] in USABLE for r in rows) else "skipped"
    return status, "; ".join(parts), say


def _people(vault: Path, value: Any) -> tuple[bool, str]:
    direct, one = value("people.direct_reports") or [], value("people.one_on_one") or []
    notes = _notes(vault, "people")
    parts = [p for p, there in (("your manager", value("org.manager")), (_count(len(direct), "direct report"), direct),
                                (_count(len(one), "1:1 entry", "1:1 entries"), one),
                                (_count(notes, "people note"), notes)) if there]
    named = bool(value("org.manager") or direct or one)
    text = "known: " + ", ".join(parts) if parts else "nobody is named yet"
    if parts and not value("org.internal_domains"):
        text += "; your organization's mail domains are not set"
    return named or notes >= MANY_PEOPLE, text


def _areas(vault: Path) -> tuple[bool, str]:
    notes = _notes(vault, "focus-areas")
    if notes:
        return True, _count(notes, "focus area")
    found = integrations.resolve(vault, "focus-areas")
    if str(found.get("source")).startswith(("extension", "preference:")):
        return True, "kept in a connected tool"
    return False, "no focus areas yet"


def _unseen(sources: dict[str, Any], running: bool) -> tuple[bool, str]:
    if any(sources.get(k) not in (None, "default") for k in ("questions.outside", "questions.ask_at")):
        return True, "you chose what TARS asks about, or when"
    if running:
        return True, "the usual questions and time are in use"
    return False, "not asked yet; the usual questions and time apply"


def progress(vault: Path) -> dict[str, Any]:
    """{"steps": [...], "next": {...} | None}. Reads the workspace only: no network, no writes."""
    vault = Path(vault).resolve()
    everything = settings.get(vault)
    values, sources = everything["value"], everything["sources"]
    skipped, dismissed = _choices(vault)
    page = state.load(vault / "_system" / "board.json").get("page")
    board = bool(isinstance(page, dict) and page.get("slug"))
    jobs = state.load(vault / "_system" / "schedule-state.json").get("jobs") or {}
    planned = values.get("schedule") or {}
    tools = connections(vault)
    status, evidence, say = _tools(tools)
    found: dict[str, tuple[str, str, str]] = {"tools": (status, evidence, say)}
    checks = {
        "basics": _basics(vault, values.get),
        "people": _people(vault, values.get),
        "areas": _areas(vault),
        "unseen": _unseen(sources, board and bool(jobs)),
        "board": (board, "your page is connected" if board else "no page yet"),
        "schedule": (bool(jobs), f"runs by itself: {', '.join(sorted(jobs))}" if jobs else
                     "times are chosen but nothing is registered" if planned else "nothing runs by itself"),
    }
    for name, (done, text) in checks.items():
        found[name] = ("done" if done else "open", text, STEPS[name][1])
    steps = []
    for name, (label, _phrase, without) in STEPS.items():
        status, evidence, say = found[name]
        if status == "open" and name in skipped | dismissed:
            status = "skipped"
        row = {"step": name, "label": label, "status": status, "evidence": evidence, "say": say, "without": without}
        if status == "skipped" and name in dismissed:
            row["dismissed"] = True
        if name == "tools":
            row["connections"] = tools
        steps.append(row)
    first = next((s for s in steps if s["status"] == "open"), None)
    return {"steps": steps,
            "next": {k: first[k] for k in ("step", "label", "say", "evidence", "without")} if first else None}


# --- actions -----------------------------------------------------------------------

def _choose(vault: Path, action: str, step: str) -> dict[str, Any] | None:
    allowed = [s for s in STEPS if s != "basics"] + [f"tools.{c}" for c in TOOLS]
    if step not in allowed and not (action == "reset" and not step):
        return _common.error("the basics cannot be skipped: TARS needs a workspace" if step == "basics"
                             else f"step must be one of: {', '.join(allowed)}")
    skipped, dismissed = _choices(vault)
    if action == "reset":
        skipped, dismissed = ((skipped - {step}, dismissed - {step}) if step else (set(), set()))
    else:
        skipped.discard(step)
        dismissed.discard(step)
        (skipped if action == "skip" else dismissed).add(step)
    path = vault / MATURITY_REL
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    for key, chosen in (("skipped", skipped), ("dismissed", dismissed)):
        text = settings.set_in_text(text, f"setup.{key}", sorted(chosen))
    path.parent.mkdir(parents=True, exist_ok=True)
    _common.write_note_text(path, text.rstrip("\n") + "\n", backup=False)
    return None


def _tested(vault: Path, kwargs: dict[str, Any]) -> dict[str, Any] | None:
    cap = integrations.canonical_capability(str(kwargs.get("capability") or ""))
    result = str(kwargs.get("result") or "")
    if cap not in integrations.CORE_CAPABILITIES:
        return _common.error(f"capability must be one of: {', '.join(integrations.CORE_CAPABILITIES)}")
    if result not in ("passed", "failed"):
        return _common.error("result must be passed or failed")
    owner = next((m["_extension_id"] for m in ext.enabled_extension_manifests(vault)
                  if cap in ext.provided_capabilities(m)), "")
    if owner:
        return _common.error(f"{cap} is served by the extension {owner}: record its test with "
                             f"validate_extension(extension_id={owner}, test_result={result})")
    data, now = state.load(vault / TESTS_REL), state.now_iso()
    before = data.get(cap) if isinstance(data.get(cap), dict) else {}
    data[cap] = {"result": result, "at": now, "last_ok": now if result == "passed" else str(before.get("last_ok") or "")}
    state.save(vault / TESTS_REL, data)
    return None


def setup_status(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    action, step = str(kwargs.get("action") or "status"), str(kwargs.get("step") or "").strip()
    if action in ("skip", "dismiss", "reset"):
        problem = _choose(vault_p, action, step)
    elif action == "tested":
        problem = _tested(vault_p, kwargs)
    elif action == "status":
        problem = None
    else:
        problem = _common.error("action must be status, skip, dismiss, reset or tested")
    if problem:
        return problem
    out = progress(vault_p)
    return _common.ok(**out, finished=out["next"] is None)
