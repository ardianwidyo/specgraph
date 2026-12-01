"""Suggest missing Task -> Requirement links using full-text similarity or optional embeddings.

Offline full-text similarity runs with zero API keys (Constitution II).
Optional embeddings mode (``--embeddings``) reads ``OPENAI_API_KEY`` from the environment.
Implements FR-013.
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from typing import Any

from specgraph.store import Store

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "into",
    "is", "it", "must", "of", "on", "or", "should", "system", "that", "the", "to",
    "user", "users", "with",
}
_WORD_RE = re.compile(r"[a-zA-Z0-9]{2,}")


def _tokens(text: str) -> set[str]:
    return {w.lower() for w in _WORD_RE.findall(text) if w.lower() not in _STOPWORDS}


def _token_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    if inter == 0:
        return 0.0
    return inter / math.sqrt(len(ta) * len(tb))


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _fetch_embeddings(texts: list[str], api_key: str, model: str) -> list[list[float]]:
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    req = urllib.request.Request(
        f"{base}/embeddings",
        data=json.dumps({"model": model, "input": texts}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    rows = sorted(payload["data"], key=lambda item: item["index"])
    return [row["embedding"] for row in rows]


def _fulltext_candidates(
    store: Store, task_text: str, feature: str, limit: int
) -> list[dict[str, Any]]:
    terms = sorted(_tokens(task_text))
    if not terms:
        return []
    query = " ".join(terms[:12])
    try:
        rows = store.run(
            "CALL db.index.fulltext.queryNodes('spec_text', $q) YIELD node, score "
            "WHERE node:Requirement AND node.feature = $feature "
            "RETURN node.id AS requirement, node.text AS text, score "
            "ORDER BY score DESC LIMIT $limit",
            {"q": query, "feature": feature, "limit": limit},
        )
        if rows:
            return [
                {
                    "requirement": r["requirement"],
                    "text": r["text"],
                    "score": round(float(r["score"]), 3),
                }
                for r in rows
            ]
    except Exception:  # noqa: BLE001 - fall back to token overlap if full-text fails
        pass
    return []


def suggest_links(
    store: Store,
    feature: str | None = None,
    limit: int = 3,
    min_score: float = 0.1,
    use_embeddings: bool = False,
    model: str = "text-embedding-3-small",
) -> dict[str, Any]:
    """Suggest missing Task -> Requirement links. Implements FR-013."""
    params: dict[str, Any] = {"feature": feature}
    unlinked_tasks = store.run(
        "MATCH (t:Task) "
        "WHERE ($feature IS NULL OR t.feature STARTS WITH $feature) "
        "AND NOT EXISTS { MATCH (t)-[:IMPLEMENTS]->(:Requirement) } "
        "RETURN t.id AS id, t.text AS text, t.feature AS feature ORDER BY id",
        params,
    )
    reqs = store.run(
        "MATCH (r:Requirement) "
        "WHERE ($feature IS NULL OR r.feature STARTS WITH $feature) "
        "RETURN r.id AS id, r.text AS text, r.feature AS feature ORDER BY id",
        params,
    )

    if use_embeddings:
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            return {
                "ok": False,
                "error": "OPENAI_API_KEY environment variable is not set",
                "hint": "export OPENAI_API_KEY=... or omit --embeddings to use offline full-text similarity",
            }
        if not unlinked_tasks or not reqs:
            return {"ok": True, "mode": "embeddings", "model": model, "suggestions": []}
        try:
            texts = [t["text"] for t in unlinked_tasks] + [r["text"] for r in reqs]
            vectors = _fetch_embeddings(texts, api_key, model)
        except (urllib.error.URLError, KeyError, ValueError) as exc:
            return {
                "ok": False,
                "error": f"embedding request failed: {exc}",
                "hint": "check OPENAI_API_KEY/network or omit --embeddings for offline full-text mode",
            }
        task_vecs = vectors[: len(unlinked_tasks)]
        req_vecs = vectors[len(unlinked_tasks) :]
        suggestions = []
        for task, tvec in zip(unlinked_tasks, task_vecs, strict=True):
            scored = []
            for req, rvec in zip(reqs, req_vecs, strict=True):
                if req["feature"] != task["feature"]:
                    continue
                score = _cosine(tvec, rvec)
                if score >= min_score:
                    scored.append(
                        {"requirement": req["id"], "text": req["text"], "score": round(score, 3)}
                    )
            scored.sort(key=lambda c: c["score"], reverse=True)
            if scored:
                suggestions.append(
                    {
                        "task": task["id"],
                        "task_text": task["text"],
                        "candidates": scored[:limit],
                    }
                )
        return {"ok": True, "mode": "embeddings", "model": model, "suggestions": suggestions}

    # Offline full-text similarity (default)
    reqs_by_feature: dict[str, list[dict[str, Any]]] = {}
    for r in reqs:
        reqs_by_feature.setdefault(r["feature"], []).append(r)

    suggestions = []
    for task in unlinked_tasks:
        cands = _fulltext_candidates(store, task["text"], task["feature"], limit)
        if not cands:
            scored = []
            for req in reqs_by_feature.get(task["feature"], []):
                score = _token_similarity(task["text"], req["text"])
                if score >= min_score:
                    scored.append(
                        {"requirement": req["id"], "text": req["text"], "score": round(score, 3)}
                    )
            scored.sort(key=lambda c: c["score"], reverse=True)
            cands = scored[:limit]
        else:
            cands = [c for c in cands if c["score"] >= min_score][:limit]
        if cands:
            suggestions.append(
                {
                    "task": task["id"],
                    "task_text": task["text"],
                    "candidates": cands,
                }
            )
    return {"ok": True, "mode": "fulltext", "suggestions": suggestions}
