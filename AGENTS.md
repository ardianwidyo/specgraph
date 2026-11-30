# Agent instructions for this repository

This repo is SpecGraph, built with GitHub Spec Kit. The plan is in
`specs/001-specgraph-core/` (spec.md, plan.md, data-model.md, contracts/cli.md, tasks.md)
and the rules are in `.specify/memory/constitution.md`. Read both before changing code.

## Setup

macOS / Linux:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev,viz]'
pytest && ruff check src tests
```

Windows (PowerShell, including 5.1, which has no `&&`):

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e '.[dev,viz]'
pytest; if ($?) { ruff check src tests }
```

## Working loop (use SpecGraph on itself)

1. `specgraph ingest . --exclude examples --json` then `specgraph next --json`.
2. Claim the task: `specgraph claim T013 --agent <your-name> --json`.
3. Before editing a module: `specgraph impact src/specgraph/<file>.py --json`; run the tests it lists.
4. Implement. Put the requirement id in the docstring (`Implements FR-009.`), mark tests with
   `@pytest.mark.req("FR-009")`.
5. Tick the task in `specs/001-specgraph-core/tasks.md`, re-ingest, run
   `specgraph trace FR-009 --json` and `pytest`.
6. Commit as `T013: <summary> (FR-009)`.

## Rules

- Only `src/specgraph/store.py` imports `relate`. Parsers return dataclasses.
- Every new command needs `--json`, an `error`/`hint` on failure, and a row in `contracts/cli.md`.
- Core features must not need an API key. Optional LLM features read keys from env vars only.
- Never commit secrets, `.specgraph/`, or any client/employer data.
- Keep `examples/todo-api` gaps intact: tests in `tests/test_graph.py` depend on them.
