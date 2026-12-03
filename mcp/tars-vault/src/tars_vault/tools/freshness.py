"""freshness — Compute freshness from last activity; never entered by hand.

Bands come from settings: ``staleness.fresh_days`` (fresh), ``aging_days``
(aging), ``stale_days`` (stale); beyond that is expired. Ranking fades with age
(weight 1.0 when fresh, falling toward 0.1), so old items sink instead of
rising. Stale and expired items never appear in the daily list; they go to the
weekly "still relevant?" batch. Nothing is closed automatically.

Arguments:
  items:  [{id, title?, last_activity}] from any source (tasks provider, mail...).
  paths:  workspace notes; last activity is the newest of tars-modified,
          tars-last-confirmed, tars-date and the note's changelog entries.
  scope:  ``focus-areas`` (open focus-area notes), ``tasks`` (open task notes in
          ``tasks/``) or ``workspace`` (both). With no items, paths or scope,
          ``workspace`` is used.
  mode:   ``daily`` (default) or ``weekly``.
  today:  optional ISO date (tests).

Returns {daily: [...fresh and aging, by weight], still_relevant: [...stale and
expired] (weekly only; daily returns only ``held_for_weekly`` count), bands}.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from .. import _common, knowledge, settings

DATE_KEYS = ("tars-modified", "tars-last-confirmed", "tars-date", "tars-created")
CHANGELOG_LINE = re.compile(r"`([^`]+)`")


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def _thresholds(vault: Path) -> tuple[int, int, int]:
    get = lambda k, d: int(settings.get(vault, k).get("value") or d)  # noqa: E731
    return get("staleness.fresh_days", 30), get("staleness.aging_days", 60), get("staleness.stale_days", 90)


def band(days: int, fresh: int, aging: int, stale: int) -> tuple[str, float]:
    if days <= fresh:
        return "fresh", 1.0
    if days <= aging:
        return "aging", round(1.0 - 0.5 * (days - fresh) / max(1, aging - fresh), 3)
    if days <= stale:
        return "stale", 0.25
    return "expired", 0.1


def _changelog_days(vault: Path) -> dict[str, date]:
    latest: dict[str, date] = {}
    folder = vault / "_system" / "changelog"
    if not folder.is_dir():
        return latest
    for path in folder.glob("*.md"):
        day = _day(path.stem)
        if not day:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for rel in CHANGELOG_LINE.findall(text):
            if rel not in latest or day > latest[rel]:
                latest[rel] = day
    return latest


def note_activity(vault: Path, rel: str, fm: dict[str, Any], log: dict[str, date]) -> date | None:
    days = [d for d in (_day(fm.get(k)) for k in DATE_KEYS) if d]
    if rel in log:
        days.append(log[rel])
    return max(days) if days else None


def _focus_area_paths(vault: Path) -> list[str]:
    root = vault / "memory" / "focus-areas"
    out = []
    if root.is_dir():
        for path in sorted(root.rglob("*.md")):
            fm, _ = knowledge.read_fm(path)
            if str(fm.get("tars-status") or "active") == "active":
                out.append(path.relative_to(vault).as_posix())
    return out


def _task_paths(vault: Path) -> list[str]:
    root = vault / "tasks"
    out = []
    if root.is_dir():
        for path in sorted(root.rglob("*.md")):
            fm, _ = knowledge.read_fm(path)
            if str(fm.get("tars-status") or "open") in ("open", "in-progress"):
                out.append(path.relative_to(vault).as_posix())
    return out


SCOPES = {"focus-areas": (_focus_area_paths,), "tasks": (_task_paths,), "workspace": (_focus_area_paths, _task_paths)}


def freshness(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    mode = str(kwargs.get("mode") or "daily")
    if mode not in ("daily", "weekly"):
        return _common.error("mode must be daily or weekly")
    today = _day(kwargs.get("today")) or date.today()
    fresh, aging, stale = _thresholds(vault_p)
    rows: list[dict[str, Any]] = []
    for raw in kwargs.get("items") or []:
        if isinstance(raw, dict):
            rows.append({"id": raw.get("id"), "title": raw.get("title") or raw.get("id"),
                         "source": raw.get("source") or "provider", "last_activity": _day(raw.get("last_activity"))})
    paths = [str(p) for p in (kwargs.get("paths") or [])]
    scope = kwargs.get("scope") or ("workspace" if not rows and not paths else None)
    if scope:
        if scope not in SCOPES:
            return _common.error("scope must be focus-areas, tasks or workspace")
        for finder in SCOPES[scope]:
            paths.extend(p for p in finder(vault_p) if p not in paths)
    if paths:
        log = _changelog_days(vault_p)
        for rel in paths:
            try:
                note = _common.resolve_note_path(vault_p, rel)
            except ValueError:
                continue
            if not note.is_file():
                continue
            fm, _ = knowledge.read_fm(note)
            rel_n = note.relative_to(vault_p).as_posix()
            rows.append({"id": rel_n, "title": fm.get("title") or note.stem, "source": "workspace",
                         "last_activity": note_activity(vault_p, rel_n, fm, log)})
    daily, held = [], []
    for row in rows:
        last = row.pop("last_activity")
        days = (today - last).days if last else stale + 1
        name, weight = band(days, fresh, aging, stale)
        row.update({"last_activity": last.isoformat() if last else None, "days_idle": days,
                    "band": name, "weight": weight})
        (daily if name in ("fresh", "aging") else held).append(row)
    daily.sort(key=lambda r: (-r["weight"], r["days_idle"]))
    held.sort(key=lambda r: -r["days_idle"])
    out = {"mode": mode, "bands": {"fresh": fresh, "aging": aging, "stale": stale}, "daily": daily}
    if mode == "weekly":
        out["still_relevant"] = held
        out["note"] = "Ask once per item: still relevant? Show any evidence of completion. Close nothing automatically."
    else:
        out["held_for_weekly"] = len(held)
    return _common.ok(**out)
