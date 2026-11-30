"""Commits link to tasks, requirements and changed files (FR-009).

Each test builds a throwaway git repo, so the result does not depend on this
repository's own history.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from specgraph import queries
from specgraph.ingest import ingest
from specgraph.parsers.git import read_commits
from specgraph.store import Store

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

# Isolate the throwaway repo from the user's global git config (signing, hooks, identity).
GIT_ISOLATION = (
    "-c", "user.name=Test Agent",
    "-c", "user.email=agent@example.com",
    "-c", "commit.gpgsign=false",
    "-c", "core.hooksPath=/dev/null",
)

SPEC = (
    "# Feature Specification: {title}\n"
    "### User Story 1 - {title} (Priority: P1)\n"
    "- **FR-001**: System MUST do {title} [US1]\n"
)
TASKS = "## Phase 1\n- [ ] T001 [US1] Build {title} in src/app/{module}.py (FR-001)\n"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *GIT_ISOLATION, "-C", str(repo), *args], check=True, capture_output=True)


def _write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit(repo: Path, message: str, *paths: str) -> None:
    _git(repo, "add", *paths)
    _git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Two features that both define FR-001 and T001, each planning its own module."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    root = tmp_path / "proj"
    for feature, title, module in (("001-alpha", "alpha", "alpha"), ("002-beta", "beta", "beta")):
        _write(root, f"specs/{feature}/spec.md", SPEC.format(title=title))
        _write(root, f"specs/{feature}/tasks.md", TASKS.format(title=title, module=module))
    _git(root, "init", "-q", "-b", "main")
    _commit(root, "chore: add specs", "specs")
    _write(root, "src/app/alpha.py", "def alpha():\n    return 1\n")
    _commit(root, "T001: build alpha (FR-001)", "src/app/alpha.py")
    _write(root, "src/app/beta.py", "def beta():\n    return 2\n")
    _commit(root, "T001: build beta\n\nRefs FR-001.", "src/app/beta.py")
    return root


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


def _edges(store: Store, rel: str, target: str, key: str) -> dict[str, set[str]]:
    rows = store.run(
        f"MATCH (c:Commit)-[:{rel}]->(n:{target}) RETURN c.subject AS subject, n.{key} AS id"
    )
    out: dict[str, set[str]] = {}
    for row in rows:
        out.setdefault(row["subject"], set()).add(row["id"])
    return out


@pytest.mark.req("FR-009")
def test_read_commits_parses_refs_files_and_multiline_messages(repo: Path):
    newest, middle, oldest = read_commits(repo)

    assert newest.message == "T001: build beta\n\nRefs FR-001."
    assert newest.files == ["src/app/beta.py"]
    assert newest.task_refs == [(None, "T001")] and newest.req_refs == [(None, "FR-001")]
    assert len(newest.sha) == 40 and newest.author == "Test Agent"
    assert middle.files == ["src/app/alpha.py"]
    assert oldest.task_refs == [] and oldest.req_refs == []
    assert sorted(oldest.files) == [
        "specs/001-alpha/spec.md", "specs/001-alpha/tasks.md",
        "specs/002-beta/spec.md", "specs/002-beta/tasks.md",
    ]


@pytest.mark.req("FR-009")
def test_read_commits_respects_limit(repo: Path):
    assert [c.message for c in read_commits(repo, limit=1)] == ["T001: build beta\n\nRefs FR-001."]


@pytest.mark.req("FR-009")
def test_read_commits_returns_empty_outside_a_git_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert read_commits(tmp_path) == []


@pytest.mark.req("FR-009")
def test_ingest_links_commits_to_the_feature_that_planned_the_changed_file(repo: Path, store: Store):
    report = ingest(repo, store)

    assert report.commits == 3
    assert not [w for w in report.warnings if "ambiguous" in w]
    assert _edges(store, "COMPLETES", "Task", "id") == {
        "T001: build alpha (FR-001)": {"001-alpha/T001"},
        "T001: build beta": {"002-beta/T001"},
    }
    assert _edges(store, "REFERENCES", "Requirement", "id") == {
        "T001: build alpha (FR-001)": {"001-alpha/FR-001"},
        "T001: build beta": {"002-beta/FR-001"},
    }
    assert _edges(store, "CHANGED", "File", "path") == {
        "T001: build alpha (FR-001)": {"src/app/alpha.py"},
        "T001: build beta": {"src/app/beta.py"},
    }


@pytest.mark.req("FR-009")
def test_trace_lists_the_commits_of_a_requirement(repo: Path, store: Store):
    ingest(repo, store)

    commits = queries.trace(store, "002-beta/FR-001")["commits"]

    assert [c["subject"] for c in commits] == ["T001: build beta"]


@pytest.mark.req("FR-009")
def test_ingest_without_git_skips_commits(repo: Path, store: Store):
    report = ingest(repo, store, with_git=False)

    assert report.commits == 0
    assert store.run("MATCH (c:Commit) RETURN count(c) AS n")[0]["n"] == 0
