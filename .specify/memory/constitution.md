# SpecGraph Constitution

## Core Principles

### I. The graph is the product
Every feature must answer a question that needs relationships — at least one hop
beyond what a single file or table could answer. If a query works as a flat
lookup, it does not belong in SpecGraph. Relate is used for storage, traversal,
transactions and search; no second database is introduced.

### II. Runs with zero keys and zero servers
The core (`ingest`, `status`, `gaps`, `trace`, `impact`, `find`, `next`, `claim`)
must work offline with only `pip install`. Anything that calls an LLM or a paid
API is optional, off by default, and reads its key from an environment variable
the user sets. Never commit keys.

### III. Agent-first interface
Every command supports `--json`. Errors return `{"error": ..., "hint": ...}` that
tell an agent what to do next. Exit codes are meaningful (0 ok, 1 not found /
gate failed, 2 missing optional dependency, 75 graph busy).

### IV. Parsers never touch the database
Parsers return plain dataclasses; only `store.py` imports `relate`. Ingest is a
full rebuild inside one transaction, so it is idempotent and readers never see a
half-built graph. Agent claims survive re-ingest.

### V. Dogfood and test
SpecGraph tracks its own spec in `specs/`. Every requirement has a test marked
`@pytest.mark.req("FR-xxx")`, and `specgraph check` runs in CI. The demo project
in `examples/todo-api` contains one planted example of every gap type.

## Constraints

- Python ≥ 3.10, single runtime dependency `relate-db`.
- New work only: everything here was started on or after 11 Nov 2026 (hackathon rule).
- No client, employer or production data in examples or tests.

## Governance

Changes to these principles are recorded here with a date and a reason.

**Version**: 1.0.0 | **Ratified**: 2026-11-30
