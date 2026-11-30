"""End-to-end: ingest the demo project into an in-memory Relate graph and ask questions."""

from pathlib import Path

import pytest

from specgraph import queries
from specgraph.ingest import ingest
from specgraph.store import Store

DEMO = Path(__file__).resolve().parents[1] / "examples" / "todo-api"


@pytest.fixture(scope="module")
def store():
    s = Store(":memory:")
    report = ingest(DEMO, s, with_git=False)
    assert report.features == 2 and report.requirements == 7
    yield s
    s.close()


@pytest.mark.req("FR-003")
def test_status_counts_coverage(store):
    todo = next(r for r in queries.status(store) if r["feature"] == "001-todo-api")
    assert (todo["requirements"], todo["implemented"], todo["verified"]) == (5, 4, 2)
    assert (todo["tasks"], todo["tasks_done"]) == (8, 6)


@pytest.mark.req("FR-003")
def test_gaps_find_each_planted_problem(store):
    g = queries.gaps(store)

    def ids(key):
        return {r.get("id") or r.get("task") for r in g[key]}

    assert "001-todo-api/FR-004" in ids("unimplemented_requirements")
    assert ids("implemented_but_untested") == {"001-todo-api/FR-003", "001-todo-api/FR-005"}
    assert ids("done_tasks_with_missing_files") == {"001-todo-api/T001"}
    assert ids("blocked_tasks") == {"002-reminders/T002"}
    assert ids("untraced_functions") == {"src/todo/util.py::debug_dump"}


@pytest.mark.req("FR-004")
def test_impact_follows_the_call_graph_to_requirements_and_tests(store):
    d = queries.impact(store, "src/todo/validation.py")
    assert "src/todo/store.py::TodoStore.create_todo" in d["affected_functions"]
    assert {r["id"] for r in d["requirements"]} == {"001-todo-api/FR-001", "001-todo-api/FR-002"}
    assert len(d["tests_to_run"]) == 2


@pytest.mark.req("FR-004")
def test_trace_resolves_short_ids_and_reports_ambiguity(store):
    assert "candidates" in queries.trace(store, "FR-001")
    d = queries.trace(store, "001-todo-api/FR-002")
    assert d["tests"] and d["code"]


@pytest.mark.req("FR-005")
def test_claim_is_exclusive_and_survives_reingest(store):
    assert queries.claim(store, "T006", "agent-a", "now")["ok"]
    assert not queries.claim(store, "001-todo-api/T006", "agent-b", "now")["ok"]
    assert "001-todo-api/T006" not in {t["id"] for t in queries.next_tasks(store)}
    ingest(DEMO, store, with_git=False)
    assert queries.trace(store, "001-todo-api/FR-004")["tasks"][0]["claimed_by"] == "agent-a"
    assert queries.release(store, "T006", "agent-a")["ok"]


@pytest.mark.req("FR-006")
def test_find_uses_keyword_search(store):
    assert any(r["id"] == "001-todo-api/FR-005" for r in queries.find(store, "csv"))
