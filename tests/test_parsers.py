from pathlib import Path

import pytest

from specgraph.parsers.code import scan_code
from specgraph.parsers.speckit import Feature, parse_spec, parse_tasks

DEMO = Path(__file__).resolve().parents[1] / "examples" / "todo-api"


@pytest.mark.req("FR-001")
def test_parse_spec_reads_stories_requirements_and_criteria():
    f = Feature(id="001-x", title="", path="")
    parse_spec(
        "# Feature Specification: Demo\n"
        "### User Story 1 - Capture a todo (Priority: P1)\n"
        "- **FR-001**: System MUST create todos [US1]\n"
        "- **SC-001**: Users add a todo in 10s (FR-001)\n",
        f,
    )
    assert f.title == "Demo"
    assert [(s.id, s.priority) for s in f.stories] == [("US1", "P1")]
    assert f.requirements[0].id == "FR-001" and f.requirements[0].stories == ["US1"]
    assert f.criteria[0].requirements == ["FR-001"]


@pytest.mark.req("FR-001")
def test_parse_tasks_reads_flags_paths_refs_and_dependencies():
    f = Feature(id="001-x", title="", path="")
    parse_tasks(
        "## Phase 2: User Story 1\n"
        "- [x] T002 [P] [US1] Model in src/app/models.py (FR-001)\n"
        "- [ ] T003 [US1] Service in src/app/service.py, depends on T002\n",
        f,
    )
    t2, t3 = f.tasks
    assert (t2.done, t2.parallel, t2.story) == (True, True, "US1")
    assert t2.paths == ["src/app/models.py"] and t2.requirements == ["FR-001"]
    assert t3.depends_on == ["T002"] and t3.phase.startswith("Phase 2")


@pytest.mark.req("FR-002")
def test_scan_code_finds_functions_calls_markers_and_refs():
    files = {f.path: f for f in scan_code(DEMO)}
    store = files["src/todo/store.py"]
    create = next(fn for fn in store.functions if fn.name == "create_todo")
    assert ("001-todo-api", "FR-001") in create.req_refs
    assert "validate_title" in create.calls
    test_fn = next(fn for fn in files["tests/test_create.py"].functions if fn.name.startswith("test_create"))
    assert test_fn.is_test and (None, "FR-001") in test_fn.req_refs
    assert "specs/001-todo-api/spec.md" not in files  # specs are not code
