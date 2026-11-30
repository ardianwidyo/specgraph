"""Markdown report for a pull request: impact of the changed files, coverage and gaps.

Used by ``.github/workflows/pr-comment.yml``::

    python -m specgraph.pr_comment --changed changed.txt --out report.md

Everything printed here comes from the pull request itself (spec text, file and
function names), so it is escaped before it reaches a comment.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from specgraph import queries
from specgraph.store import DEFAULT_DB, Store

MARKER = "<!-- specgraph-report -->"
MAX_BODY = 60_000  # GitHub rejects comments above 65,536 characters
MAX_ITEMS = 50
MAX_IDS_PER_CELL = 8
TRUNCATED = "\n\n_Report truncated. Run `specgraph gaps` and `specgraph impact` locally._\n"

MARKDOWN_CHARS = re.compile(r"([\\`*_\[\]()#|!~])")

GAP_LABELS = {
    "unimplemented_requirements": "Requirements with no implementing code",
    "implemented_but_untested": "Implemented but no test reaches them",
    "requirements_without_tasks": "Requirements no task implements",
    "done_tasks_with_missing_files": "Tasks marked done whose files do not exist",
    "blocked_tasks": "Open tasks waiting on open tasks",
    "untraced_functions": "Production functions no requirement reaches",
}


def _text(value: str) -> str:
    """Escape prose so it cannot mention people, open HTML tags or create links."""
    flat = " ".join(str(value).split()).replace("&", "&amp;").replace("<", "&lt;")
    return MARKDOWN_CHARS.sub(r"\\\1", flat).replace("@", "@​").replace("://", ":​//")


def _code(value: str) -> str:
    """Wrap an id or path in a code span it cannot break out of, also inside tables."""
    flat = " ".join(str(value).split()).replace("`", "'").replace("|", "\\|")
    return f"`{flat}`"


def _bullets(items: list[str]) -> list[str]:
    if not items:
        return ["_None._"]
    lines = [f"- {item}" for item in items[:MAX_ITEMS]]
    if len(items) > MAX_ITEMS:
        lines.append(f"- … and {len(items) - MAX_ITEMS} more")
    return lines


def _id_cell(ids: list[str]) -> str:
    cell = ", ".join(_code(i) for i in ids[:MAX_IDS_PER_CELL])
    if len(ids) > MAX_IDS_PER_CELL:
        cell += f" +{len(ids) - MAX_IDS_PER_CELL}"
    return cell or "—"


def _merged(results: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    rows = {row["id"]: row for result in results for row in result[key]}
    return [rows[i] for i in sorted(rows)]


def _impact_section(store: Store, changed: list[str]) -> list[str]:
    if not changed:
        return ["### Impact of changed files", "", "_No changed files._"]
    results = [queries.impact(store, path) for path in changed]
    hit = [r for r in results if r["functions"] or r["requirements"]]
    missed = [r["target"] for r in results if r not in hit]
    lines = ["### Impact of changed files", ""]
    if hit:
        lines += ["| File | Functions affected | Requirements |", "|---|---|---|"]
        for r in hit[:MAX_ITEMS]:
            ids = sorted(q["id"] for q in r["requirements"])
            lines.append(f"| {_code(r['target'])} | {len(r['affected_functions'])} | {_id_cell(ids)} |")
        if len(hit) > MAX_ITEMS:
            lines.append(f"\n… and {len(hit) - MAX_ITEMS} more files")
        reqs = [f"{_code(r['id'])} {_text(r['text'])}" for r in _merged(hit, "requirements")]
        stories = [f"{_code(s['id'])} {_text(s['title'])}" for s in _merged(hit, "stories")]
        tests = [_code(t) for t in sorted({t for r in hit for t in r["tests_to_run"]})]
        lines += ["", "**Requirements**", "", *_bullets(reqs)]
        lines += ["", "**User stories**", "", *_bullets(stories)]
        lines += ["", "**Tests to run**", "", *_bullets(tests)]
    if missed:
        lines += ["", "**No functions in the graph** (docs, config, deleted or excluded files)", ""]
        lines += _bullets([_code(p) for p in missed])
    return lines


def _coverage_section(store: Store) -> list[str]:
    lines = ["### Coverage", "", "| Feature | Implemented | Verified | Tasks done |", "|---|---|---|---|"]
    for r in queries.status(store):
        lines.append(
            f"| {_code(r['feature'])} "
            f"| {r['implemented']}/{r['requirements']} ({r['implemented_pct']}%) "
            f"| {r['verified']}/{r['requirements']} ({r['verified_pct']}%) "
            f"| {r['tasks_done']}/{r['tasks']} |"
        )
    return lines


def _gap_item(row: dict[str, Any]) -> str:
    item = _code(row.get("id") or row["task"])
    if row.get("missing"):
        item += " missing " + ", ".join(_code(p) for p in row["missing"])
    if row.get("waiting_on"):
        item += " waits on " + ", ".join(_code(t) for t in row["waiting_on"])
    if row.get("text"):
        item += f" {_text(row['text'])}"
    return item


def _gaps_section(store: Store) -> list[str]:
    lines = ["### Gaps"]
    found = queries.gaps(store)
    for key, label in GAP_LABELS.items():
        rows = found[key]
        if rows:
            lines += ["", f"<details><summary>{label} ({len(rows)})</summary>", ""]
            lines += [*_bullets([_gap_item(r) for r in rows]), "", "</details>"]
    if len(lines) == 1:
        lines += ["", "_No gaps found._"]
    return lines


def build_report(store: Store, changed: list[str]) -> str:
    """Return the comment body for a pull request that changes ``changed``. Implements FR-010."""
    sections = [
        [MARKER, "## SpecGraph report"],
        _impact_section(store, changed),
        _coverage_section(store),
        _gaps_section(store),
    ]
    body = "\n\n".join("\n".join(s) for s in sections) + "\n"
    if len(body) <= MAX_BODY:
        return body
    return body[: MAX_BODY - len(TRUNCATED)].rsplit("\n", 1)[0] + TRUNCATED


def main(argv: list[str] | None = None) -> int:
    """Write the report for the NUL-separated file list. Implements FR-010."""
    p = argparse.ArgumentParser(prog="python -m specgraph.pr_comment", description=__doc__)
    p.add_argument("--db", default=DEFAULT_DB, help="graph built by `specgraph ingest`")
    p.add_argument("--changed", required=True, help="output of `git diff --name-only -z`")
    p.add_argument("--out", required=True, help="markdown file to write")
    a = p.parse_args(argv)
    if not Path(a.db).exists():
        print(f"error: no graph at {a.db}; run `specgraph ingest` first", file=sys.stderr)
        return 1
    raw = Path(a.changed).read_bytes().decode("utf-8", errors="replace")
    changed = [path for path in raw.split("\0") if path]
    with Store(a.db, read_only=True) as store:
        report = build_report(store, changed)
    Path(a.out).write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
