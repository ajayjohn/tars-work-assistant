"""methods — Serve the critique and ideation method catalogs, never the whole file.

Arguments:
  vault:      required.
  action:     ``categories`` | ``list`` | ``get`` | ``draw``.
  catalog:    ``critique`` (critique and elicitation methods) or ``ideation``
              (ideation techniques). Required except for ``get``.
  category:   ``list``: one category. ``draw``: ignored (use ``categories``).
  categories: ``draw``: categories to draw from (two to four give spread).
  tag:        ``list``: keep methods whose good-for tags include this one.
  query:      ``list``: text match on name and description.
  name:       ``get``: the method name (case-insensitive).
  n:          ``draw``: how many methods (default 5, at most 8).
  exclude:    ``draw``: names already offered (reshuffle).
  seed:       ``draw``: optional integer for a repeatable draw.

``list`` needs a category, tag or query and returns at most 15 rows; asking
for the whole catalog is refused, because the point of a catalog is a short,
fitting offer. Shipped catalogs are read-only data; the owner adds favourites
(``thinking.favorite_methods``), their own methods and whole categories
(``thinking.additional_methods``) in settings. Favourites are marked and come
first in a list; a draw includes one when it fits.

Returns rows of {catalog, category, name, description, output, good_for,
source (shipped|settings), favorite}.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path
from typing import Any

from .. import _common, settings

DATA = Path(__file__).resolve().parents[1] / "data"
CATALOGS = {"critique": "critique-methods.tsv", "ideation": "ideation-techniques.tsv"}
LIST_LIMIT = 15
DRAW_MAX = 8


def _shipped(catalog: str) -> list[dict[str, Any]]:
    rows = []
    with (DATA / CATALOGS[catalog]).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader((line for line in fh if not line.startswith("#")), delimiter="\t"):
            rows.append({
                "catalog": catalog,
                "category": row["category"].strip(),
                "name": row["name"].strip(),
                "description": row["description"].strip(),
                "output": row["output"].strip(),
                "good_for": [t.strip() for t in row["good_for"].split(",") if t.strip()],
                "source": "shipped",
            })
    return rows


def _from_settings(vault: Path, catalog: str) -> list[dict[str, Any]]:
    """``thinking.additional_methods`` entries: a map, or "name | category | description"."""
    raw = settings.get(vault, "thinking.additional_methods").get("value") or []
    rows = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, str):
            parts = [p.strip() for p in item.split("|")]
            item = dict(zip(("name", "category", "description", "catalog"), parts))
        if not isinstance(item, dict) or not item.get("name"):
            continue
        if str(item.get("catalog") or "critique").strip().lower() != catalog:
            continue
        tags = item.get("good_for") or []
        rows.append({
            "catalog": catalog,
            "category": str(item.get("category") or "my methods").strip(),
            "name": str(item["name"]).strip(),
            "description": str(item.get("description") or "").strip(),
            "output": str(item.get("output") or "").strip(),
            "good_for": [t.strip() for t in (tags.split(",") if isinstance(tags, str) else tags) if str(t).strip()],
            "source": "settings",
        })
    return rows


def _catalog(vault: Path, catalog: str) -> list[dict[str, Any]]:
    favorites = {str(f).strip().lower() for f in (settings.get(vault, "thinking.favorite_methods").get("value") or [])}
    rows = _shipped(catalog)
    names = {r["name"].lower() for r in rows}
    rows += [r for r in _from_settings(vault, catalog) if r["name"].lower() not in names]
    for r in rows:
        r["favorite"] = r["name"].lower() in favorites
    return rows


def _categories(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: dict[str, int] = {}
    for r in rows:
        out[r["category"]] = out.get(r["category"], 0) + 1
    return [{"category": c, "count": n} for c, n in out.items()]


def _draw(rows: list[dict[str, Any]], kwargs: dict[str, Any]) -> dict:
    n = max(1, min(int(kwargs.get("n") or 5), DRAW_MAX))
    rng = random.Random(kwargs.get("seed"))
    exclude = {str(x).strip().lower() for x in (kwargs.get("exclude") or [])}
    pool = [r for r in rows if r["name"].lower() not in exclude]
    wanted = [str(c).strip().lower() for c in (kwargs.get("categories") or []) if str(c).strip()]
    if wanted:
        known = {r["category"].lower() for r in rows}
        unknown = [c for c in wanted if c not in known]
        if unknown:
            return _common.error(f"unknown categories: {', '.join(unknown)}")
        pool = [r for r in pool if r["category"].lower() in wanted]
    if not pool:
        return _common.error("nothing left to draw; widen the categories or clear 'exclude'")
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for r in pool:
        by_cat.setdefault(r["category"], []).append(r)
    cats = list(by_cat)
    rng.shuffle(cats)
    cats = cats[: max(2, min(4, len(cats)))] if not wanted else cats
    for c in cats:
        rng.shuffle(by_cat[c])
    picked: list[dict[str, Any]] = []
    fav = next((r for c in cats for r in by_cat[c] if r["favorite"]), None)
    if fav:
        picked.append(fav)
    while len(picked) < n and any(by_cat[c] for c in cats):
        for c in cats:
            rest = [r for r in by_cat[c] if r not in picked]
            if rest and len(picked) < n:
                picked.append(rest[0])
            by_cat[c] = [r for r in by_cat[c] if r not in picked]
    return _common.ok(action="draw", methods=picked, categories=sorted({r["category"] for r in picked}))


def methods(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    try:
        vault_p = _common.resolve_vault_path(vault)
    except ValueError as exc:
        return _common.error(str(exc))
    action = str(kwargs.get("action") or "").strip()
    catalog = str(kwargs.get("catalog") or "").strip().lower()
    if action != "get" and catalog not in CATALOGS:
        return _common.error("catalog must be 'critique' or 'ideation'")
    if action == "get":
        name = str(kwargs.get("name") or "").strip().lower()
        if not name:
            return _common.error("missing 'name'")
        for cat in ([catalog] if catalog in CATALOGS else list(CATALOGS)):
            for r in _catalog(vault_p, cat):
                if r["name"].lower() == name:
                    return _common.ok(action="get", method=r)
        return _common.error(f"no method named {kwargs.get('name')!r}")
    rows = _catalog(vault_p, catalog)
    if action == "categories":
        return _common.ok(action="categories", catalog=catalog, categories=_categories(rows))
    if action == "list":
        category = str(kwargs.get("category") or "").strip().lower()
        tag = str(kwargs.get("tag") or "").strip().lower()
        query = str(kwargs.get("query") or "").strip().lower()
        if not (category or tag or query):
            return _common.error("the full catalog is not listed; pass a category, tag or query, or use action='draw'")
        hits = [r for r in rows
                if (not category or r["category"].lower() == category)
                and (not tag or tag in [t.lower() for t in r["good_for"]])
                and (not query or query in (r["name"] + " " + r["description"]).lower())]
        hits.sort(key=lambda r: not r["favorite"])
        return _common.ok(action="list", catalog=catalog, count=len(hits), truncated=len(hits) > LIST_LIMIT,
                          methods=hits[:LIST_LIMIT])
    if action == "draw":
        return _draw(rows, kwargs)
    return _common.error("action must be categories, list, get or draw")
