"""``specgraph`` command line. Human-readable by default, ``--json`` for agents."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path
from typing import Any

from specgraph import __version__, queries, suggest
from specgraph.ingest import ingest
from specgraph.store import DEFAULT_DB, GraphBusy, Store

# ---------- output helpers ----------

def emit(data: Any, as_json: bool, human=None) -> None:
    if as_json or human is None:
        print(json.dumps(data, indent=2, default=str, ensure_ascii=False))
    else:
        human(data)


def table(rows: list[dict], cols: list[str]) -> None:
    if not rows:
        print("  (none)")
        return
    widths = {c: max(len(c), *(len(str(r.get(c, ""))) for r in rows)) for c in cols}
    widths = {c: min(w, 70) for c, w in widths.items()}
    print("  " + "  ".join(c.upper().ljust(widths[c]) for c in cols))
    for r in rows:
        print("  " + "  ".join(str(r.get(c, ""))[: widths[c]].ljust(widths[c]) for c in cols))


def bar(pct: int, width: int = 20) -> str:
    filled = round(width * pct / 100)
    return "█" * filled + "░" * (width - filled)


def use_utf8_output() -> None:
    """Keep exit codes meaningful where the default encoding cannot print ✓ or █ (Windows pipes)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


# ---------- commands ----------

def cmd_ingest(a, store: Store) -> int:
    report = ingest(Path(a.path), store, with_git=not a.no_git, exclude=a.exclude)
    def human(r):
        print(f"✓ Graph built in {store.path}")
        print(f"  features={r['features']} requirements={r['requirements']} tasks={r['tasks']} "
              f"files={r['files']} functions={r['functions']} commits={r['commits']} links={r['links']}")
        for w in r["warnings"][:20]:
            print(f"  ! {w}")
        if len(r["warnings"]) > 20:
            print(f"  ! ... {len(r['warnings']) - 20} more (use --json)")
    emit(report.as_dict(), a.json, human)
    return 0


def cmd_status(a, store: Store) -> int:
    rows = queries.status(store, a.feature)
    def human(rows):
        if not rows:
            print("No requirements found. Run `specgraph ingest` in a Spec Kit project first.")
        for r in rows:
            print(f"\n{r['feature']}")
            print(f"  implemented {bar(r['implemented_pct'])} {r['implemented']}/{r['requirements']}")
            print(f"  verified    {bar(r['verified_pct'])} {r['verified']}/{r['requirements']}")
            print(f"  tasks done  {r['tasks_done']}/{r['tasks']}")
    emit(rows, a.json, human)
    return 0


def cmd_gaps(a, store: Store) -> int:
    data = queries.gaps(store, a.feature)
    def human(d):
        labels = {
            "unimplemented_requirements": "Requirements with no implementing code",
            "implemented_but_untested": "Implemented but no test reaches them",
            "requirements_without_tasks": "Requirements no task implements",
            "done_tasks_with_missing_files": "Tasks marked done whose files do not exist",
            "blocked_tasks": "Open tasks waiting on open tasks",
            "untraced_functions": "Production functions no requirement reaches",
        }
        for key, label in labels.items():
            rows = d[key]
            print(f"\n{label} ({len(rows)})")
            if rows:
                table(rows, list(rows[0].keys()))
    emit(data, a.json, human)
    return 0


def cmd_trace(a, store: Store) -> int:
    data = queries.trace(store, a.requirement)
    def human(d):
        if "error" in d:
            print(f"✗ {d['error']}  ({d['hint']})")
            for c in d.get("candidates", []):
                print(f"    - {c}")
            return
        print(f"{d['requirement']['id']}: {d['requirement']['text']}")
        for key in ("stories", "criteria", "tasks", "code", "tests", "commits"):
            print(f"\n{key}")
            if d[key]:
                table(d[key], list(d[key][0].keys()))
            else:
                print("  (none)")
    emit(data, a.json, human)
    return 1 if "error" in data else 0


def cmd_impact(a, store: Store) -> int:
    data = queries.impact(store, a.target, a.depth)
    def human(d):
        if not d["functions"]:
            print(f"No functions found for '{d['target']}'. Pass a file path, function name or id.")
        print(f"Changing {d['target']} affects:")
        print(f"\n  functions ({len(d['affected_functions'])}):")
        for f in d["affected_functions"]:
            print(f"    - {f}")
        print(f"\n  requirements ({len(d['requirements'])}):")
        for r in d["requirements"]:
            print(f"    - {r['id']}: {r['text']}")
        print(f"\n  user stories ({len(d['stories'])}):")
        for s in d["stories"]:
            print(f"    - {s['id']}: {s['title']}")
        print(f"\n  tests to run ({len(d['tests_to_run'])}):")
        for t in d["tests_to_run"]:
            print(f"    - {t}")
    emit(data, a.json, human)
    return 0


def cmd_find(a, store: Store) -> int:
    rows = queries.find(store, a.text, a.limit)
    emit(rows, a.json, lambda r: table(r, ["kind", "id", "text"]))
    return 0


def cmd_suggest_links(a, store: Store) -> int:
    """Suggest missing Task -> Requirement links. Implements FR-013."""
    res = suggest.suggest_links(
        store,
        feature=a.feature,
        limit=a.limit,
        min_score=a.min_score,
        use_embeddings=a.embeddings,
        model=a.model,
    )

    def human(d):
        if not d.get("ok", True):
            print(f"✗ {d['error']} — {d['hint']}", file=sys.stderr)
            return
        items = d.get("suggestions", [])
        if not items:
            print("No unlinked task suggestions found.")
            return
        print(f"Suggested Task → Requirement links (mode={d['mode']}):")
        for item in items:
            print(f"\n  {item['task']}: {item['task_text']}")
            for c in item["candidates"]:
                print(f"    → {c['requirement']} (score={c['score']}): {c['text']}")

    emit(res, a.json, human)
    return 0 if res.get("ok", True) else 1


def cmd_next(a, store: Store) -> int:
    rows = queries.next_tasks(store, a.feature, a.limit)
    emit(rows, a.json, lambda r: table(r, ["id", "priority", "parallel", "requirements", "text"]))
    return 0


def _agent_name(a) -> str:
    return a.agent or os.environ.get("SPECGRAPH_AGENT") or os.environ.get("USER") or "agent"


def cmd_claim(a, store: Store) -> int:
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    res = queries.claim(store, a.task, _agent_name(a), at)
    emit(res, a.json, lambda r: print(("✓ " if r["ok"] else "✗ ") + (
        f"{r['task']} claimed by {r['agent']}" if r["ok"] else
        r["error"] + "".join(f"\n    - {c}" for c in r.get("candidates", [])))))
    return 0 if res["ok"] else 1


def cmd_release(a, store: Store) -> int:
    """Release a claimed task, or expire claims older than N hours. Implements FR-005."""
    if a.expired_hours is not None:
        res = queries.expire_claims(store, a.expired_hours)
        emit(
            res,
            a.json,
            lambda r: print(
                f"released {r['released']} expired claim(s)"
                if r["ok"]
                else f"✗ {r['error']} — {r['hint']}"
            ),
        )
        return 0 if res["ok"] else 1
    if not a.task:
        msg = {
            "ok": False,
            "error": "missing task id",
            "hint": "pass a task id (e.g. `specgraph release T001`) or `--expired-hours N`",
        }
        emit(msg, a.json, lambda m: print(f"✗ {m['error']} — {m['hint']}", file=sys.stderr))
        return 1
    res = queries.release(store, a.task, a.agent)
    emit(res, a.json, lambda r: print(f"released {r['released']} claim(s)"))
    return 0


def cmd_check(a, store: Store) -> int:
    """CI gate: fail when coverage drops below thresholds. Implements FR-010."""
    rows = queries.status(store, a.feature)
    failed = [
        r for r in rows
        if r["implemented_pct"] < a.min_implemented or r["verified_pct"] < a.min_verified
    ]
    res = {"ok": not failed, "features": rows, "failed": [r["feature"] for r in failed]}
    emit(res, a.json, lambda r: print(
        "✓ coverage thresholds met" if r["ok"] else f"✗ below threshold: {', '.join(r['failed'])}"))
    return 0 if res["ok"] else 1


def cmd_query(a, store: Store) -> int:
    rows = store.run(a.cypher)
    if a.limit:
        rows = rows[: a.limit]
    emit(rows, True)
    return 0


def cmd_viz(a, store: Store) -> int:
    try:
        from relate.viz import render_html, to_visualization_graph
    except ImportError:
        print("Install the viz extra first:  pip install 'specgraph[viz]'", file=sys.stderr)
        return 2
    cypher = a.cypher or (
        "MATCH (n)-[r]->(m) WHERE NOT n:Commit AND NOT m:Commit AND NOT m:Feature RETURN n, r, m"
    )
    try:
        vg = to_visualization_graph(store.conn.execute(cypher))
        html = render_html(vg)
    except ImportError:
        print("Install the viz extra first:  pip install 'specgraph[viz]'", file=sys.stderr)
        return 2
    html_str = html.data if hasattr(html, "data") else str(html)
    Path(a.out).write_text(html_str, encoding="utf-8")
    print(f"✓ wrote {a.out}")
    return 0


def cmd_mcp(a, store: Store | None) -> int:
    """Expose the graph to any MCP client through Relate's own MCP server. Implements FR-008."""
    relate_bin = shutil.which("relate")
    cmd = ["relate", "serve", "--mcp", "stdio", "--database", a.db, "--read-only"]
    if not relate_bin:
        msg = {
            "error": "the `relate` CLI is not installed",
            "hint": "install with `curl -sSfL https://relatedb.ai/install.sh | bash`, then run: "
            + " ".join(cmd),
        }
        emit(
            msg,
            a.json,
            lambda m: print(
                "The `relate` CLI is not installed. Install it with:\n"
                "  curl -sSfL https://relatedb.ai/install.sh | bash\n"
                "then add this MCP server to your agent:\n  " + " ".join(cmd),
                file=sys.stderr,
            ),
        )
        return 2
    os.execvp(relate_bin, cmd)
    return 0  # unreachable


def cmd_init(a, store: Store | None) -> int:
    """Install the SpecGraph skill so coding agents call it on their own. Implements FR-008."""
    skill = resources.files("specgraph").joinpath("skill/SKILL.md").read_text(encoding="utf-8")
    root = Path(a.path)
    written = []
    if a.agent in ("claude-code", "all"):
        target = root / ".claude/skills/specgraph/SKILL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(skill, encoding="utf-8")
        written.append(str(target))
    if a.agent in ("agents-md", "antigravity", "all"):
        target = root / "AGENTS.md"
        marker = "<!-- specgraph -->"
        existing = target.read_text(encoding="utf-8") if target.exists() else ""
        if marker not in existing:
            body = skill.split("---", 2)[-1].strip()
            target.write_text(existing + f"\n\n{marker}\n{body}\n", encoding="utf-8")
            written.append(str(target))
    gi = root / ".gitignore"
    if not gi.exists() or ".specgraph/" not in gi.read_text(encoding="utf-8"):
        with gi.open("a", encoding="utf-8") as fh:
            fh.write("\n.specgraph/\n")
        written.append(str(gi))

    def human(d):
        for w in d["written"]:
            print(f"✓ wrote {w}")
        print("Next: specgraph ingest && specgraph status")

    emit({"ok": True, "written": written}, a.json, human)
    return 0


# ---------- parser ----------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="specgraph",
        description="Traceability graph for Spec Kit projects, stored in Relate.",
    )
    p.add_argument("--version", action="version", version=f"specgraph {__version__}")
    p.add_argument("--db", default=os.environ.get("SPECGRAPH_DB", DEFAULT_DB),
                   help=f"graph file (default {DEFAULT_DB}, env SPECGRAPH_DB)")
    p.add_argument("--json", action="store_true", help="machine-readable output for agents")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="install the agent skill into a repo")
    s.add_argument("path", nargs="?", default=".")
    s.add_argument("--agent", default="all", choices=["claude-code", "antigravity", "agents-md", "all"])
    s.set_defaults(fn=cmd_init, needs_db=False)

    s = sub.add_parser("ingest", help="(re)build the graph from specs, code, tests and git")
    s.add_argument("path", nargs="?", default=".")
    s.add_argument("--no-git", action="store_true")
    s.add_argument("--exclude", action="append", default=[],
                   help="path prefix to skip, repeatable (e.g. --exclude examples)")
    s.set_defaults(fn=cmd_ingest)

    for name, fn, help_ in [("status", cmd_status, "coverage per feature"),
                            ("gaps", cmd_gaps, "what is missing")]:
        s = sub.add_parser(name, help=help_)
        s.add_argument("--feature")
        s.set_defaults(fn=fn, read_only=True)

    s = sub.add_parser("trace", help="everything linked to one requirement")
    s.add_argument("requirement", help="FR-001 or 001-feature/FR-001")
    s.set_defaults(fn=cmd_trace, read_only=True)

    s = sub.add_parser("impact", help="blast radius of changing a file or function")
    s.add_argument("target", help="file path, function name or Function id")
    s.add_argument("--depth", type=int, default=4)
    s.set_defaults(fn=cmd_impact, read_only=True)

    s = sub.add_parser("find", help="keyword search across the spec")
    s.add_argument("text")
    s.add_argument("--limit", type=int, default=10)
    s.set_defaults(fn=cmd_find, read_only=True)

    s = sub.add_parser("suggest-links", help="suggest missing Task -> Requirement links")
    s.add_argument("--feature")
    s.add_argument("--limit", type=int, default=3)
    s.add_argument("--min-score", type=float, default=0.1)
    s.add_argument("--embeddings", action="store_true",
                   help="use embeddings via OPENAI_API_KEY instead of offline full-text")
    s.add_argument("--model", default="text-embedding-3-small")
    s.set_defaults(fn=cmd_suggest_links, read_only=True)

    s = sub.add_parser("next", help="tasks an agent can start now")
    s.add_argument("--feature")
    s.add_argument("--limit", type=int, default=5)
    s.set_defaults(fn=cmd_next, read_only=True)

    s = sub.add_parser("claim", help="atomically claim a task for an agent")
    s.add_argument("task")
    s.add_argument("--agent", help="agent name (env SPECGRAPH_AGENT)")
    s.set_defaults(fn=cmd_claim)

    s = sub.add_parser("release", help="release a claimed task or expire stale claims")
    s.add_argument("task", nargs="?")
    s.add_argument("--agent")
    s.add_argument("--expired-hours", type=float, default=None,
                   help="release all claims older than N hours")
    s.set_defaults(fn=cmd_release)

    s = sub.add_parser("check", help="CI gate on coverage thresholds")
    s.add_argument("--feature")
    s.add_argument("--min-implemented", type=int, default=100)
    s.add_argument("--min-verified", type=int, default=80)
    s.set_defaults(fn=cmd_check, read_only=True)

    s = sub.add_parser("query", help="run raw Cypher, JSON out")
    s.add_argument("cypher")
    s.add_argument("--limit", type=int, default=200)
    s.set_defaults(fn=cmd_query, read_only=True)

    s = sub.add_parser("viz", help="write an interactive HTML view of the graph")
    s.add_argument("--out", default="specgraph.html")
    s.add_argument("--cypher")
    s.set_defaults(fn=cmd_viz, read_only=True)

    s = sub.add_parser("mcp", help="serve the graph over MCP via `relate serve`")
    s.set_defaults(fn=cmd_mcp, needs_db=False)
    return p


def main(argv: list[str] | None = None) -> int:
    use_utf8_output()
    argv = list(sys.argv[1:] if argv is None else argv)
    # Accept --json anywhere on the line (agents tend to append it).
    as_json = "--json" in argv
    argv = [x for x in argv if x != "--json"]
    a = build_parser().parse_args(argv)
    a.json = as_json
    if not getattr(a, "needs_db", True):
        return a.fn(a, None)
    read_only = getattr(a, "read_only", False)
    if read_only and not Path(a.db).exists():
        msg = {"error": f"no graph at {a.db}", "hint": "run `specgraph ingest` first"}
        emit(msg, a.json, lambda m: print(f"✗ {m['error']} — {m['hint']}", file=sys.stderr))
        return 1
    try:
        with Store(a.db, read_only=read_only) as store:
            return a.fn(a, store)
    except GraphBusy as exc:
        msg = {"error": str(exc), "hint": "another agent is writing; run the command again"}
        emit(msg, a.json, lambda m: print(f"✗ {m['error']}", file=sys.stderr))
        return 75  # EX_TEMPFAIL


if __name__ == "__main__":
    sys.exit(main())
