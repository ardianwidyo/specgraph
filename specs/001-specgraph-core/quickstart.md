# Quickstart (judge path, < 2 minutes)

```bash
git clone https://github.com/ardianwidyo/specgraph && cd specgraph
pip install -e .
cd examples/todo-api
specgraph ingest
specgraph status
specgraph gaps
specgraph impact src/todo/validation.py
specgraph trace 001-todo-api/FR-002
specgraph next && specgraph claim T006 --agent judge
```

Expected: 2 features, FR-004 unimplemented, FR-003/FR-005 untested, T001's
`docs/usage.md` missing, 002-reminders/T002 blocked, `debug_dump` untraced.

Track SpecGraph itself:

```bash
cd ../.. && specgraph ingest . --exclude examples && specgraph status
```
