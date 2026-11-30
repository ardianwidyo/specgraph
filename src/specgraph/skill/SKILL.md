---
name: specgraph
description: Use in any Spec Kit project (a repo with specs/<feature>/spec.md and tasks.md) before picking a task, before changing code, and before marking a task done. SpecGraph answers which requirement a change affects, which tests to run, and what is still missing, from a Relate graph of requirements, tasks, code, tests and commits.
---

# SpecGraph

SpecGraph keeps a traceability graph of this repo in `.specgraph/graph.rl`
(a single Relate file): `Requirement → Task → File → Function → Test → Commit`.
Always pass `--json`; every command returns JSON with an `error` and a `hint` when something is wrong.

## Workflow

1. **Refresh the graph** at the start of a session and after editing specs or code:
   `specgraph --json ingest`
2. **Pick work** without colliding with other agents:
   `specgraph --json next` → choose a task → `specgraph --json claim T012 --agent <your-name>`.
   If the claim fails, another agent holds the task: pick another one from `next`.
3. **Before editing** a file or function, check the blast radius:
   `specgraph --json impact src/path/file.py` (or a function name).
   Read the `requirements` it returns and run every test in `tests_to_run` after your change.
4. **Leave links** so the graph stays connected:
   - put the requirement id in the docstring of the function that implements it: `"""Create a todo. Implements FR-001."""`
   - mark tests: `@pytest.mark.req("FR-001")`
   - name the task in the commit message: `T012: add create endpoint (FR-001)`
   - add `(FR-001)` to task lines in `tasks.md` when you create tasks.
5. **Before saying a task is done**: tick it in `tasks.md`, run `specgraph --json ingest`, then
   `specgraph --json trace FR-001` and confirm `code` and `tests` are not empty.
   Run `specgraph --json gaps` and report anything in `unimplemented_requirements` or
   `implemented_but_untested` that your task should have covered.
6. Release a task you will not finish: `specgraph --json release T012`.

## Other questions

- Keyword search over the spec: `specgraph --json find "due date"`
- Coverage per feature: `specgraph --json status`
- Anything else: `specgraph --json query "MATCH (r:Requirement)<-[:VERIFIES]-(t) RETURN r.id, count(t)"`

Graph labels: Feature, Story, Requirement, Criterion, Task, File, Function, Commit, Agent.
Relationships: IN_FEATURE, PART_OF, MEASURES, FOR_STORY, IMPLEMENTS, TOUCHES, DEPENDS_ON,
DEFINED_IN, CALLS, VERIFIES, CHANGED, COMPLETES, REFERENCES, CLAIMED_BY.
Requirement and task ids are `<feature>/<key>`, e.g. `001-todo-api/FR-001`; commands accept the short key.
