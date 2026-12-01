"""Named traceability questions. Each returns plain JSON-able data, so the CLI,
the agent skill and the tests all share the same answers.

Two rules define coverage throughout:

* a requirement is **implemented** when code points at it directly
  (``Function|File -[:IMPLEMENTS]->``) or a *done* task that implements it
  touched a file that exists;
* a requirement is **verified** when a test points at it (``-[:VERIFIES]->``)
  or a test reaches implementing code through the call graph (up to 3 hops).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from specgraph.store import Store

IMPLEMENTED = (
    "(EXISTS { MATCH (r)<-[:IMPLEMENTS]-(x) WHERE x:Function OR x:File }"
    " OR EXISTS { MATCH (r)<-[:IMPLEMENTS]-(:Task {done:true})-[:TOUCHES]->(:File {exists:true}) })"
)
VERIFIED = (
    "(EXISTS { MATCH (r)<-[:VERIFIES]-(:Function) }"
    " OR EXISTS { MATCH (r)<-[:IMPLEMENTS]-(:Function)<-[:CALLS*1..3]-(t:Function) WHERE t.is_test })"
)


def _feature_filter(feature: str | None) -> tuple[str, dict]:
    if not feature:
        return "", {}
    return " AND r.feature STARTS WITH $feature", {"feature": feature}


def status(store: Store, feature: str | None = None) -> list[dict[str, Any]]:
    where, params = _feature_filter(feature)
    reqs = store.run(
        f"MATCH (r:Requirement) WHERE true{where} "
        f"RETURN r.feature AS feature, count(r) AS requirements, "
        f"sum(CASE WHEN {IMPLEMENTED} THEN 1 ELSE 0 END) AS implemented, "
        f"sum(CASE WHEN {VERIFIED} THEN 1 ELSE 0 END) AS verified "
        f"ORDER BY feature",
        params,
    )
    tasks = {
        row["feature"]: row
        for row in store.run(
            "MATCH (t:Task) RETURN t.feature AS feature, count(t) AS tasks, "
            "sum(CASE WHEN t.done THEN 1 ELSE 0 END) AS done"
        )
    }
    out = []
    for row in reqs:
        t = tasks.get(row["feature"], {"tasks": 0, "done": 0})
        n = row["requirements"] or 1
        out.append(
            row
            | {"tasks": t["tasks"], "tasks_done": t["done"],
               "implemented_pct": round(100 * row["implemented"] / n),
               "verified_pct": round(100 * row["verified"] / n)}
        )
    return out


def gaps(store: Store, feature: str | None = None) -> dict[str, list[dict[str, Any]]]:
    where, params = _feature_filter(feature)
    def q(cy: str) -> list[dict[str, Any]]:
        return store.run(cy, params)

    return {
        "unimplemented_requirements": q(
            f"MATCH (r:Requirement) WHERE NOT {IMPLEMENTED}{where} "
            "RETURN r.id AS id, r.text AS text ORDER BY id"
        ),
        "implemented_but_untested": q(
            f"MATCH (r:Requirement) WHERE {IMPLEMENTED} AND NOT {VERIFIED}{where} "
            "RETURN r.id AS id, r.text AS text ORDER BY id"
        ),
        "requirements_without_tasks": q(
            f"MATCH (r:Requirement) WHERE NOT EXISTS {{ MATCH (r)<-[:IMPLEMENTS]-(:Task) }}{where} "
            "RETURN r.id AS id, r.text AS text ORDER BY id"
        ),
        "done_tasks_with_missing_files": q(
            "MATCH (t:Task {done:true})-[:TOUCHES]->(f:File {exists:false}) "
            + ("WHERE t.feature STARTS WITH $feature " if feature else "")
            + "RETURN t.id AS task, t.text AS text, collect(f.path) AS missing ORDER BY task"
        ),
        "blocked_tasks": q(
            "MATCH (t:Task {done:false})-[:DEPENDS_ON]->(d:Task {done:false}) "
            + ("WHERE t.feature STARTS WITH $feature " if feature else "")
            + "RETURN t.id AS task, collect(d.id) AS waiting_on ORDER BY task"
        ),
        "untraced_functions": q(
            # Production code that no requirement can reach: candidate scope creep or a missing ref.
            "MATCH (fn:Function) WHERE NOT fn.in_test_file AND NOT fn.name STARTS WITH '_' "
            "AND NOT EXISTS { MATCH (impl:Function)-[:CALLS*0..4]->(fn) "
            "WHERE EXISTS { MATCH (impl)-[:IMPLEMENTS]->(:Requirement) } } "
            "AND NOT EXISTS { MATCH (:Task)-[:TOUCHES]->(:File {path: fn.file}) } "
            "RETURN fn.id AS id ORDER BY id LIMIT 50"
        ),
    }


def _target_functions(store: Store, target: str) -> list[str]:
    rows = store.run(
        "MATCH (fn:Function) WHERE fn.file = $t OR fn.id = $t OR fn.name = $t OR fn.qualname = $t "
        "RETURN fn.id AS id",
        {"t": target},
    )
    return [r["id"] for r in rows]


def impact(store: Store, target: str, depth: int = 4) -> dict[str, Any]:
    """What is affected if ``target`` (a file path, function id, or function name) changes?"""
    depth = max(1, min(depth, 8))
    fns = _target_functions(store, target)
    affected = store.run(
        f"MATCH (fn:Function) WHERE fn.id IN $fns "
        f"MATCH (caller:Function)-[:CALLS*0..{depth}]->(fn) WHERE NOT caller.is_test "
        f"RETURN DISTINCT caller.id AS id ORDER BY id",
        {"fns": fns},
    )
    affected_ids = [r["id"] for r in affected]
    reqs = store.run(
        "MATCH (fn:Function)-[:IMPLEMENTS]->(r:Requirement) WHERE fn.id IN $ids "
        "RETURN DISTINCT r.id AS id, r.text AS text "
        "UNION "
        "MATCH (t:Task)-[:TOUCHES]->(f:File)<-[:DEFINED_IN]-(fn:Function) WHERE fn.id IN $fns "
        "MATCH (t)-[:IMPLEMENTS]->(r:Requirement) RETURN DISTINCT r.id AS id, r.text AS text "
        "UNION "
        "MATCH (f:File {path:$t})-[:IMPLEMENTS]->(r:Requirement) RETURN DISTINCT r.id AS id, r.text AS text",
        {"ids": affected_ids, "fns": fns, "t": target},
    )
    req_ids = [r["id"] for r in reqs]
    stories = store.run(
        "MATCH (r:Requirement)-[:PART_OF]->(s:Story) WHERE r.id IN $req RETURN DISTINCT s.id AS id, s.title AS title "
        "UNION "
        "MATCH (r:Requirement)<-[:IMPLEMENTS]-(:Task)-[:FOR_STORY]->(s:Story) WHERE r.id IN $req "
        "RETURN DISTINCT s.id AS id, s.title AS title",
        {"req": req_ids},
    )
    tests = store.run(
        f"MATCH (t:Function)-[:CALLS*1..{depth}]->(fn:Function) WHERE t.is_test AND fn.id IN $fns "
        "RETURN DISTINCT t.id AS id "
        "UNION "
        "MATCH (t:Function)-[:VERIFIES]->(r:Requirement) WHERE r.id IN $req RETURN DISTINCT t.id AS id",
        {"fns": fns, "req": req_ids},
    )
    return {
        "target": target,
        "functions": fns,
        "affected_functions": affected_ids,
        "requirements": reqs,
        "stories": stories,
        "tests_to_run": sorted(r["id"] for r in tests),
    }


def resolve_id(store: Store, label: str, ref: str) -> dict[str, Any]:
    """Resolve ``FR-001`` / ``T006`` / ``001-x/FR-001`` to exactly one node id, or explain why not."""
    rows = store.run(
        f"MATCH (n:{label}) WHERE n.id = $q OR n.key = $q OR n.id ENDS WITH '/' + $q "
        "RETURN n.id AS id, n.text AS text ORDER BY id",
        {"q": ref},
    )
    exact = [r for r in rows if r["id"] == ref]
    if exact:
        return {"ok": True, **exact[0]}
    if len(rows) == 1:
        return {"ok": True, **rows[0]}
    if not rows:
        return {"ok": False, "error": f"{label.lower()} {ref} not found",
                "hint": "run `specgraph gaps` or `specgraph find <words>` to list ids"}
    return {"ok": False, "error": f"{ref} exists in {len(rows)} features",
            "hint": "pass the full id", "candidates": [r["id"] for r in rows]}


def trace(store: Store, req: str) -> dict[str, Any]:
    """Everything connected to one requirement. Accepts ``FR-001`` or ``001-x/FR-001``."""
    hit = resolve_id(store, "Requirement", req)
    if not hit["ok"]:
        return {k: v for k, v in hit.items() if k != "ok"}
    found = [{"id": hit["id"], "text": hit["text"]}]
    rid = hit["id"]
    p = {"id": rid}
    return {
        "requirement": found[0],
        "stories": store.run(
            "MATCH (r:Requirement {id:$id})-[:PART_OF]->(s:Story) RETURN s.id AS id, s.title AS title "
            "UNION MATCH (r:Requirement {id:$id})<-[:IMPLEMENTS]-(:Task)-[:FOR_STORY]->(s:Story) "
            "RETURN s.id AS id, s.title AS title", p),
        "criteria": store.run(
            "MATCH (r:Requirement {id:$id})<-[:MEASURES]-(c:Criterion) RETURN c.id AS id, c.text AS text", p),
        "tasks": store.run(
            "MATCH (r:Requirement {id:$id})<-[:IMPLEMENTS]-(t:Task) "
            "OPTIONAL MATCH (t)-[:CLAIMED_BY]->(a:Agent) "
            "RETURN t.id AS id, t.text AS text, t.done AS done, a.name AS claimed_by ORDER BY id", p),
        "code": store.run(
            "MATCH (r:Requirement {id:$id})<-[:IMPLEMENTS]-(fn:Function) RETURN fn.id AS id, 'direct' AS via "
            "UNION MATCH (r:Requirement {id:$id})<-[:IMPLEMENTS]-(f:File) RETURN f.path AS id, 'direct' AS via "
            "UNION MATCH (r:Requirement {id:$id})<-[:IMPLEMENTS]-(t:Task)-[:TOUCHES]->(f:File) "
            "RETURN f.path AS id, 'task ' + t.key AS via", p),
        "tests": store.run(
            "MATCH (r:Requirement {id:$id})<-[:VERIFIES]-(t:Function) RETURN t.id AS id, 'marker' AS via "
            "UNION MATCH (r:Requirement {id:$id})<-[:IMPLEMENTS]-(:Function)<-[:CALLS*1..3]-(t:Function) "
            "WHERE t.is_test RETURN DISTINCT t.id AS id, 'call graph' AS via", p),
        "commits": store.run(
            "MATCH (r:Requirement {id:$id})<-[:REFERENCES]-(c:Commit) RETURN c.sha AS sha, c.subject AS subject "
            "UNION MATCH (r:Requirement {id:$id})<-[:IMPLEMENTS]-(:Task)<-[:COMPLETES]-(c:Commit) "
            "RETURN c.sha AS sha, c.subject AS subject", p),
    }


def find(store: Store, text: str, limit: int = 10) -> list[dict[str, Any]]:
    """Keyword search over stories, requirements, criteria and tasks (no API key needed)."""
    try:
        return store.run(
            "CALL db.index.fulltext.queryNodes('spec_text', $q) YIELD node, score "
            "RETURN labels(node)[0] AS kind, node.id AS id, coalesce(node.text, node.title) AS text, "
            "score ORDER BY score DESC LIMIT $limit",
            {"q": text, "limit": limit},
        )
    except Exception:  # noqa: BLE001 - fall back when full-text is unavailable
        return store.run(
            "MATCH (n) WHERE (n:Requirement OR n:Task OR n:Story OR n:Criterion) "
            "AND toLower(coalesce(n.text, n.title, '')) CONTAINS toLower($q) "
            "RETURN labels(n)[0] AS kind, n.id AS id, coalesce(n.text, n.title) AS text, 1.0 AS score "
            "LIMIT $limit",
            {"q": text, "limit": limit},
        )


# ---------- multi-agent coordination (writes) ----------

def next_tasks(store: Store, feature: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """Open, unclaimed tasks whose dependencies are all done, highest-priority story first."""
    return store.run(
        "MATCH (t:Task {done:false}) "
        "WHERE ($feature IS NULL OR t.feature STARTS WITH $feature) "
        "AND NOT EXISTS { MATCH (t)-[:CLAIMED_BY]->(:Agent) } "
        "AND NOT EXISTS { MATCH (t)-[:DEPENDS_ON]->(:Task {done:false}) } "
        "OPTIONAL MATCH (t)-[:FOR_STORY]->(s:Story) "
        "OPTIONAL MATCH (t)-[:IMPLEMENTS]->(r:Requirement) "
        "RETURN t.id AS id, t.text AS text, t.parallel AS parallel, s.priority AS priority, "
        "collect(r.key) AS requirements "
        "ORDER BY coalesce(s.priority, 'P9'), id LIMIT $limit",
        {"feature": feature, "limit": limit},
    )


def claim(store: Store, task: str, agent: str, at: str) -> dict[str, Any]:
    """Atomically claim a task for an agent. Fails if another agent holds it."""
    with store.transaction():
        hit = resolve_id(store, "Task", task)
        if not hit["ok"]:
            return hit
        rows = store.run(
            "MATCH (t:Task {id:$id}) OPTIONAL MATCH (t)-[:CLAIMED_BY]->(a:Agent) "
            "RETURN t.id AS id, t.done AS done, a.name AS holder",
            {"id": hit["id"]},
        )
        row = rows[0]
        if row["done"]:
            return {"ok": False, "error": f"{row['id']} is already done"}
        if row["holder"] and row["holder"] != agent:
            return {"ok": False, "error": f"{row['id']} is claimed by {row['holder']}",
                    "hint": "run `specgraph next` to pick another task"}
        store.run(
            "MATCH (t:Task {id:$id}) MERGE (a:Agent {name:$agent}) "
            "MERGE (t)-[c:CLAIMED_BY]->(a) SET c.at = $at",
            {"id": row["id"], "agent": agent, "at": at},
        )
        return {"ok": True, "task": row["id"], "agent": agent}


def release(store: Store, task: str, agent: str | None = None) -> dict[str, Any]:
    with store.transaction():
        n = store.run(
            "MATCH (t:Task)-[c:CLAIMED_BY]->(a:Agent) WHERE (t.id = $task OR t.id ENDS WITH '/' + $task) "
            "AND ($agent IS NULL OR a.name = $agent) DELETE c RETURN count(c) AS n",
            {"task": task, "agent": agent},
        )[0]["n"]
    return {"ok": n > 0, "released": n}


def expire_claims(
    store: Store,
    older_than_hours: float,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Release claims older than ``older_than_hours`` hours. Implements FR-005."""
    if older_than_hours < 0:
        return {
            "ok": False,
            "error": "older_than_hours must be non-negative",
            "hint": "pass a positive number of hours, e.g. --expired-hours 24",
        }
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)
    cutoff = ref_now - timedelta(hours=older_than_hours)

    expired: list[dict[str, str]] = []
    with store.transaction():
        rows = store.run(
            "MATCH (t:Task)-[c:CLAIMED_BY]->(a:Agent) "
            "RETURN t.id AS task, a.name AS agent, c.at AS at"
        )
        for row in rows:
            raw_at = row.get("at")
            if not raw_at:
                continue
            try:
                claimed_at = datetime.fromisoformat(str(raw_at))
            except ValueError:
                continue
            if claimed_at.tzinfo is None:
                claimed_at = claimed_at.replace(tzinfo=timezone.utc)
            if claimed_at <= cutoff:
                store.run(
                    "MATCH (t:Task {id:$task})-[c:CLAIMED_BY]->(a:Agent {name:$agent}) DELETE c",
                    {"task": row["task"], "agent": row["agent"]},
                )
                expired.append({"task": row["task"], "agent": row["agent"], "at": str(raw_at)})
    return {
        "ok": True,
        "released": len(expired),
        "tasks": expired,
        "cutoff": cutoff.isoformat(timespec="seconds"),
    }
