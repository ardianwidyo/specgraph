"""The pull request report lists the gaps and the impact of changed files (FR-010)."""

from __future__ import annotations

from pathlib import Path

import pytest

from specgraph.ingest import ingest
from specgraph.pr_comment import MARKER, MAX_BODY, build_report, main
from specgraph.store import Store

DEMO = Path(__file__).resolve().parents[1] / "examples" / "todo-api"
CHANGED = "src/todo/validation.py"


@pytest.fixture(scope="module")
def store():
    s = Store(":memory:")
    ingest(DEMO, s, with_git=False)
    yield s
    s.close()


def _write_repo(root: Path, requirement: str) -> None:
    spec = root / "specs" / "001-x"
    spec.mkdir(parents=True)
    (spec / "spec.md").write_text(
        f"# Feature Specification: X\n- **FR-001**: {requirement}\n", encoding="utf-8"
    )
    (root / "app.py").write_text('def run():\n    """Implements FR-001."""\n', encoding="utf-8")


@pytest.mark.req("FR-010")
def test_report_shows_what_a_changed_file_affects(store: Store):
    body = build_report(store, [CHANGED])

    impact = body.split("### Impact")[1].split("### Coverage")[0]
    assert "001-todo-api/FR-001" in impact and "001-todo-api/FR-002" in impact
    assert "Capture a todo" in impact
    assert "tests/test_create.py::test_blank_title_is_rejected" in impact
    assert "001-todo-api/FR-004" not in impact


@pytest.mark.req("FR-010")
def test_report_shows_coverage_and_every_gap(store: Store):
    body = build_report(store, [CHANGED])

    assert "| `001-todo-api` | 4/5 (80%) | 2/5 (40%) | 6/8 |" in body
    gaps = body.split("### Gaps")[1]
    for expected in (
        "001-todo-api/FR-004", "001-todo-api/FR-003", "001-todo-api/T001",
        "002-reminders/T002", "src/todo/util.py::debug_dump",
    ):
        assert expected in gaps


@pytest.mark.req("FR-010")
def test_report_names_changed_files_that_have_no_functions_in_the_graph(store: Store):
    body = build_report(store, [CHANGED, "docs/removed.md"])

    assert "docs/removed.md" in body.split("No functions in the graph")[1]


@pytest.mark.req("FR-010")
def test_report_handles_a_pull_request_with_no_changed_files(store: Store):
    body = build_report(store, [])

    assert body.startswith(MARKER)
    assert "No changed files" in body


@pytest.mark.req("FR-010")
def test_report_neutralises_mentions_html_and_links_from_the_pull_request(tmp_path: Path):
    _write_repo(tmp_path, "System MUST ping @octocat <img src=x> [click](https://example.com)")
    with Store(":memory:") as s:
        ingest(tmp_path, s, with_git=False)
        body = build_report(s, ["app.py", "a`@octocat`|b.md"])

    assert "@octocat <" not in body and "<img" not in body
    assert "[click](" not in body
    assert "a'@octocat'\\|b.md" in body  # stays inside one code span


@pytest.mark.req("FR-010")
def test_report_stays_within_the_github_comment_limit(store: Store):
    body = build_report(store, [f"docs/{i:05d}-{'x' * 200}.md" for i in range(2000)])

    assert len(body) <= MAX_BODY < 65536
    assert "and 1950 more" in body


@pytest.mark.req("FR-010")
def test_main_reads_a_nul_separated_file_list_and_writes_the_report(tmp_path: Path):
    db = tmp_path / "graph.rl"
    with Store(db) as s:
        ingest(DEMO, s, with_git=False)
    changed = tmp_path / "changed.txt"
    changed.write_bytes(f"{CHANGED}\0docs/catatan é.md\0".encode())
    out = tmp_path / "report.md"

    code = main(["--db", str(db), "--changed", str(changed), "--out", str(out)])

    body = out.read_text(encoding="utf-8")
    assert code == 0
    assert "001-todo-api/FR-002" in body and "docs/catatan é.md" in body


@pytest.mark.req("FR-010")
def test_main_explains_a_missing_graph(tmp_path: Path, capsys: pytest.CaptureFixture):
    changed = tmp_path / "changed.txt"
    changed.write_bytes(b"")

    code = main(["--db", str(tmp_path / "none.rl"), "--changed", str(changed),
                 "--out", str(tmp_path / "report.md")])

    assert code == 1
    assert "specgraph ingest" in capsys.readouterr().err
