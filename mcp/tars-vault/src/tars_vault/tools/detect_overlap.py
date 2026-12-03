"""detect_overlap — Cluster living notes that look like the same subject.

Signals: one note's name or alias equals another's (strong), title similarity,
and body-vocabulary overlap (a stdlib stand-in for semantic similarity).
Clusters are ranked worst first for ``maintain consolidate``.

Arguments:
  vault:     required.
  folder:    optional prefix under memory/ (e.g. ``memory/products``).
  threshold: optional 0..1 (default 0.6).
  limit:     optional number of clusters (default 10).
Returns {status: ok, clusters: [{notes, score, reasons}], scanned}.
"""
from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher
from typing import Any

from .. import _common, knowledge

_WORD = re.compile(r"[a-z][a-z0-9]{2,}")
_STOP = set("the and for with that this from are was were have has had not but you your our their its into about over under more most less such than then them they what when where which while who will would could should can may might also only other some any each all very just been being".split())


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _vocab(body: str) -> set[str]:
    words = [w for w in _WORD.findall(body.lower()) if w not in _STOP]
    return {w for w, _ in Counter(words).most_common(60)}


def detect_overlap(**kwargs: Any) -> dict:
    vault = kwargs.get("vault")
    if not vault:
        return _common.error("missing 'vault'")
    vault_p = _common.resolve_vault_path(vault)
    folder = str(kwargs.get("folder") or "memory/").rstrip("/") + "/"
    threshold = float(kwargs.get("threshold") or 0.6)
    limit = int(kwargs.get("limit") or 10)
    notes = []
    for rel, path in knowledge.iter_notes(vault_p):
        if not rel.startswith(folder):
            continue
        fm, body = knowledge.read_fm(path)
        if knowledge.nature(rel, fm) != knowledge.LIVING or knowledge.is_superseded(fm):
            continue
        names = {_norm(n) for n in knowledge.note_names(rel, fm) if "/" not in n}
        notes.append({"rel": rel, "names": names, "title": _norm(path.stem), "vocab": _vocab(body),
                      "type": rel.split("/")[1] if rel.count("/") >= 2 else ""})
    parent = list(range(len(notes)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    pairs: dict[tuple[int, int], tuple[float, list[str]]] = {}
    for i in range(len(notes)):
        for j in range(i + 1, len(notes)):
            a, b = notes[i], notes[j]
            reasons = []
            score = 0.0
            if a["names"] & b["names"]:
                score = 1.0
                reasons.append("shared name or alias: " + ", ".join(sorted(a["names"] & b["names"]))[:80])
            title = SequenceMatcher(None, a["title"], b["title"]).ratio()
            union = a["vocab"] | b["vocab"]
            body = len(a["vocab"] & b["vocab"]) / len(union) if union else 0.0
            blended = 0.6 * title + 0.4 * body
            if a["type"] != b["type"]:
                blended *= 0.8
            if blended > score:
                score = blended
            if title >= 0.75:
                reasons.append(f"similar titles ({title:.2f})")
            if body >= 0.35:
                reasons.append(f"overlapping content ({body:.2f})")
            if score >= threshold:
                pairs[(i, j)] = (score, reasons or [f"combined similarity {score:.2f}"])
                parent[find(i)] = find(j)
    clusters: dict[int, dict[str, Any]] = {}
    for (i, j), (score, reasons) in pairs.items():
        root = find(i)
        c = clusters.setdefault(root, {"notes": set(), "score": 0.0, "reasons": []})
        c["notes"].update({notes[i]["rel"], notes[j]["rel"]})
        c["score"] = max(c["score"], score)
        c["reasons"].extend(r for r in reasons if r not in c["reasons"])
    ranked = sorted(clusters.values(), key=lambda c: (-c["score"], -len(c["notes"])))
    out = [{"notes": sorted(c["notes"]), "score": round(c["score"], 3), "reasons": c["reasons"][:5]} for c in ranked[:limit]]
    return _common.ok(clusters=out, scanned=len(notes), threshold=threshold)
