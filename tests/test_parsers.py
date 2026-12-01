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


@pytest.mark.req("FR-002")
def test_scan_code_parses_typescript_and_javascript_with_tree_sitter(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "validate.ts").write_text(
        "/** Implements FR-002. */\n"
        "export function validateTitle(title: string): boolean {\n"
        "  return title.trim().length > 0;\n"
        "}\n"
        "\n"
        "// FR-003\n"
        "export const formatTitle = (title: string): string => {\n"
        "  validateTitle(title);\n"
        "  return title.trim();\n"
        "};\n"
        "\n"
        "export class TodoService {\n"
        "  /** Implements FR-001. */\n"
        "  createTodo(title: string): string {\n"
        "    return formatTitle(title);\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "src" / "helper.js").write_text(
        "function helper() {\n"
        "  return validateTitle('ok');\n"
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "src" / "todo.test.ts").write_text(
        "test('creates a todo (FR-001)', () => {\n"
        "  const svc = new TodoService();\n"
        "  svc.createTodo('buy milk');\n"
        "});\n",
        encoding="utf-8",
    )

    files = {f.path: f for f in scan_code(tmp_path)}
    ts_fns = {fn.qualname: fn for fn in files["src/validate.ts"].functions}
    assert "validateTitle" in ts_fns
    assert (None, "FR-002") in ts_fns["validateTitle"].req_refs
    assert "formatTitle" in ts_fns
    assert "validateTitle" in ts_fns["formatTitle"].calls
    assert (None, "FR-003") in ts_fns["formatTitle"].req_refs
    assert "TodoService.createTodo" in ts_fns
    assert "formatTitle" in ts_fns["TodoService.createTodo"].calls
    assert (None, "FR-001") in ts_fns["TodoService.createTodo"].req_refs

    js_fns = {fn.qualname: fn for fn in files["src/helper.js"].functions}
    assert "helper" in js_fns
    assert "validateTitle" in js_fns["helper"].calls

    test_file = files["src/todo.test.ts"]
    assert test_file.is_test
    assert len(test_file.functions) == 1
    tfn = test_file.functions[0]
    assert tfn.is_test
    assert (None, "FR-001") in tfn.req_refs
    assert "createTodo" in tfn.calls


@pytest.mark.req("FR-002")
def test_scan_code_falls_back_gracefully_without_tree_sitter(tmp_path, monkeypatch):
    from specgraph.parsers import code as code_mod

    (tmp_path / "app.ts").write_text("// FR-002\nexport function run() {}\n", encoding="utf-8")
    monkeypatch.setattr(code_mod, "_ts_language", lambda suffix: None)
    files = {f.path: f for f in scan_code(tmp_path)}
    assert files["app.ts"].functions == []
    assert (None, "FR-002") in files["app.ts"].req_refs
