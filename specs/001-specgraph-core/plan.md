# Implementation Plan: SpecGraph Core

**Branch**: `001-specgraph-core` | **Date**: 2026-11-30 | **Spec**: [spec.md](./spec.md)

## Summary

A Python CLI that turns a Spec Kit repository into a Relate graph file and
answers traceability questions over it for humans (`specgraph gaps`) and coding
agents (`specgraph --json impact ...`, skill + MCP).

## Technical Context

**Language/Version**: Python 3.10+
**Primary Dependencies**: `relate-db` (embedded graph, Cypher, transactions, full-text, vector); optional `neo4j-viz` for HTML views
**Storage**: one Relate file, `.specgraph/graph.rl` (gitignored, always rebuildable)
**Testing**: pytest; tests carry `@pytest.mark.req("FR-xxx")` so SpecGraph traces itself
**Target Platform**: macOS / Linux / Windows; browser (Relate WASM) for the explorer
**Project Type**: single project (CLI + library) plus `web/` for the WASM explorer
**Performance Goals**: ingest a 50k-line repo in < 10 s; every query < 200 ms
**Constraints**: core works offline, no keys (Constitution II)

## Constitution Check

| Principle | How this plan complies |
|---|---|
| I. Graph is the product | impact/trace/gaps are 2–5 hop traversals; `CALLS*` variable-length paths |
| II. Zero keys | full-text search instead of embeddings in the core; FR-013 embeddings optional |
| III. Agent-first | `--json` everywhere, `error`+`hint`, exit codes, skill file |
| IV. Parsers isolated | `parsers/*` return dataclasses; only `store.py` imports `relate` |
| V. Dogfood | `specs/001-specgraph-core` + `specgraph check` in CI |

## Project Structure

```text
src/specgraph/
├── cli.py            # argparse commands, human + JSON output
├── store.py          # Relate connection, schema, transactions, lock retry
├── ingest.py         # full rebuild in one transaction; short-id resolver
├── queries.py        # status, gaps, impact, trace, find, next, claim, release
├── refs.py           # FR-/SC-/T/US id regexes
├── parsers/
│   ├── speckit.py    # spec.md, tasks.md
│   ├── code.py       # Python AST; other languages as File + refs
│   └── git.py        # git log
└── skill/SKILL.md    # installed by `specgraph init`
web/                  # (FR-012) WASM explorer — to build
.github/workflows/    # CI + PR comment action (FR-010)
examples/todo-api/    # demo with one planted gap of every type
tests/
```

## Key Design Decisions

1. **Full rebuild per ingest**, inside a single transaction: idempotent, no diff logic, readers never see partial state. Claims (`Task-[:CLAIMED_BY]->Agent`) are read before and restored after.
2. **Ids are `<feature>/<key>`**, because Spec Kit restarts FR-001 in every feature. Short refs resolve by (a) explicit prefix, (b) the feature whose tasks planned that file, (c) features of tasks named in the same commit, (d) latest feature + warning.
3. **Coverage rules are Cypher fragments** (`IMPLEMENTED`, `VERIFIED` in `queries.py`), so the CLI, tests and agents share one definition.
4. **Call graph by short name**, restricted to functions defined in the repo. Cheap and good enough for impact; a precise resolver is out of scope.
5. **Concurrency**: Relate allows one writer per file. `Store` retries the lock with backoff for 10 s, then exits 75. Claim checks and writes happen in one transaction.

## Complexity Tracking

None — single runtime dependency, no server.
