"""rerank — deterministic score-based rerank of merged hybrid results.

A model-backed rerank is optional. Running it from inside the MCP server means calling the
Anthropic API with a key provisioned on the user's machine; until that wiring
lands we ship a deterministic score-based rerank with recency and tier boosts.
The orchestrating skill (`/answer`, `/meeting`) can still layer an LLM rerank
on top by spawning a sub-agent — that path is unaffected.

Arguments:
  candidates:   required list of result dicts (from fts_search / semantic_search)
                each with at least: {path, score | hybrid_score, source_type, date}.
  query:        optional string — reserved for a future LLM path; unused in
                the deterministic reranker beyond echoing in telemetry.
  top_k:        optional. Default 10. Hard-capped to 50.
  today:        optional "YYYY-MM-DD" for deterministic recency in tests.

Base score: ``hybrid_score`` when present; otherwise a keyword ``score`` from
fts_search, which is SQLite bm25 (lower is better) and is negated so better
matches rank higher.

Boosts (multiplicative; living notes above records by default):
  * x1.30  living note (current truth)
  * records only: x1.15 same day, x1.10 within 7 days, x1.05 within 30 days
Superseded records are dropped unless ``include_superseded`` is true.

Returns:
  {"status": "ok", "results": [...ranked...], "count": N, "mode": "deterministic"}
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any


MAX_K = 50


def rerank(**kwargs: Any) -> dict:
    candidates = kwargs.get("candidates")
    if not isinstance(candidates, (list, tuple)):
        return {
            "status": "error",
            "results": [],
            "reason": "candidates must be a list of result dicts",
        }
    top_k = kwargs.get("top_k", 10)
    try:
        top_k = max(1, min(int(top_k), MAX_K))
    except (TypeError, ValueError):
        top_k = 10

    today_str = kwargs.get("today")
    today = _parse_date(today_str) if today_str else date.today()

    include_superseded = bool(kwargs.get("include_superseded"))
    enriched: list[dict] = []
    for row in candidates:
        if not isinstance(row, dict):
            continue
        if row.get("superseded") and not include_superseded:
            continue
        base = _base_score(row)
        living = _is_living(row)
        boost = LIVING_BOOST if living else _recency_boost(row.get("date") or row.get("as_of"), today)
        final = base * boost
        entry = dict(row)
        entry["rerank_score"] = final
        entry["rerank_boost"] = boost
        entry["rerank_base"] = base
        enriched.append(entry)

    enriched.sort(key=lambda r: r["rerank_score"], reverse=True)
    return {
        "status": "ok",
        "results": enriched[:top_k],
        "count": min(len(enriched), top_k),
        "mode": "deterministic",
    }


LIVING_BOOST = 1.30


def _is_living(row: dict) -> bool:
    nature = row.get("nature")
    if nature in ("living", "record"):
        return nature == "living"
    path = str(row.get("path") or "")
    return path.startswith("memory/") and not path.startswith("memory/decisions/")


def _base_score(row: dict) -> float:
    value = row.get("hybrid_score")
    if isinstance(value, (int, float)):
        return float(value)
    value = row.get("score")
    if isinstance(value, (int, float)):
        # fts_search returns bm25, where lower (more negative) is better.
        return -float(value)
    distance = row.get("distance")
    if isinstance(distance, (int, float)):
        return 1.0 - float(distance)
    return 0.0


def _parse_date(value: str) -> date:
    year, month, day = value.split("-")
    return date(int(year), int(month), int(day))


def _recency_boost(date_str: str | None, today: date) -> float:
    if not date_str:
        return 1.0
    try:
        record_date = _parse_date(date_str)
    except (ValueError, AttributeError):
        return 1.0
    delta = today - record_date
    if delta < timedelta(days=0):
        return 1.0
    if delta <= timedelta(days=0):
        return 1.15
    if delta <= timedelta(days=7):
        return 1.10
    if delta <= timedelta(days=30):
        return 1.05
    return 1.0



