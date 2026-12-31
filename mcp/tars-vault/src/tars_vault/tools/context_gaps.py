"""context_gaps — Time-aware drift and low-input gap detector.

Also returns ``capture_start``: the date before which no calendar or capture
gap counts (the ``capture.start_date`` setting, else the install record's
``created`` date), so a new workspace does not report months of "missing"
meetings from before TARS existed.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from .. import _common, settings
from ..activity_ledger import build_activity_ledger, write_activity_ledger


def capture_start(vault) -> str:
    """ISO date before which gaps do not count."""
    value = str(settings.get(vault, "capture.start_date").get("value") or "").strip()
    if value:
        return value[:10]
    path = vault / "_system" / "install.yaml"
    if path.is_file():
        data = _common.parse_simple_yaml(path.read_text(encoding="utf-8")) or {}
        if isinstance(data, dict) and data.get("created"):
            # Stored in UTC; an evening set-up must not count as the next day.
            try:
                return datetime.fromisoformat(str(data["created"])).astimezone().date().isoformat()
            except ValueError:
                return str(data["created"])[:10]
    return ""


def context_gaps(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        stale_days = max(1, int(kwargs.get("stale_days", 30)))
    except (TypeError, ValueError):
        stale_days = 30
    try:
        transcript_gap_days = max(1, int(kwargs.get("days_without_transcript", 30)))
    except (TypeError, ValueError):
        transcript_gap_days = 30

    vault_p = _common.resolve_vault_path(vault)
    ledger = build_activity_ledger(
        vault_p,
        stale_days=stale_days,
        transcript_gap_days=transcript_gap_days,
    )
    write_activity_ledger(vault_p, ledger)
    return _common.ok(
        generated_at=ledger.get("generated_at"),
        last=ledger.get("last"),
        gaps=ledger.get("context_gaps"),
        overdue_tasks=ledger.get("tasks", {}).get("overdue", []),
        inbox=ledger.get("inbox"),
        capture_start=capture_start(vault_p),
    )
