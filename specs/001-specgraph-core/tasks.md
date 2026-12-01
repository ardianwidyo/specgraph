# Tasks: SpecGraph Core

**Input**: `/specs/001-specgraph-core/` (spec.md, plan.md, data-model.md, contracts/cli.md)
**Deadline**: Devpost submission, 11 Dec 2026 18:00 PST

## Phase 1: Setup

- [x] T001 Package skeleton and entry point in pyproject.toml and src/specgraph/__init__.py
- [x] T002 [P] Id regexes in src/specgraph/refs.py (FR-001, FR-002)
- [x] T003 [P] Relate store with schema, transactions and lock retry in src/specgraph/store.py (FR-005)

## Phase 2: User Story 1 - See what is missing (Priority: P1) 🎯 MVP

- [x] T004 [US1] Spec Kit parser in src/specgraph/parsers/speckit.py (FR-001)
- [x] T005 [P] [US1] Code and test parser in src/specgraph/parsers/code.py (FR-002)
- [x] T006 [P] [US1] Git log parser in src/specgraph/parsers/git.py (FR-009)
- [x] T007 [US1] Ingest with short-id resolver in src/specgraph/ingest.py (FR-001, FR-002, FR-009), depends on T004
- [x] T008 [US1] status and gaps queries in src/specgraph/queries.py (FR-003), depends on T007
- [x] T009 [US1] Keyword search with full-text index in src/specgraph/queries.py (FR-006)
- [x] T010 [US1] CLI with --json everywhere in src/specgraph/cli.py (FR-007)
- [x] T011 [P] [US1] Demo project with planted gaps in examples/todo-api/specs/001-todo-api/spec.md
- [x] T012 [US1] Parser and graph tests in tests/test_parsers.py and tests/test_graph.py (FR-001, FR-002, FR-003)
- [x] T013 [US1] Test for git commit linking in tests/test_git.py (FR-009)
- [x] T014 [US1] CI workflow running pytest and specgraph check in .github/workflows/ci.yml (FR-010)

## Phase 3: User Story 2 - Know the blast radius (Priority: P1)

- [x] T015 [US2] impact and trace queries in src/specgraph/queries.py (FR-004)
- [x] T016 [US2] GitHub Action that comments gaps and impact of changed files on a PR in .github/workflows/pr-comment.yml (FR-010), depends on T014
- [x] T017 [P] [US2] Tree-sitter parsing for TypeScript/JavaScript functions and calls in src/specgraph/parsers/code.py (FR-002)

## Phase 4: User Story 3 - Several agents share one plan (Priority: P2)

- [x] T018 [US3] next, claim, release in src/specgraph/queries.py (FR-005)
- [x] T019 [US3] Concurrency test with 6 processes claiming one task in tests/test_concurrency.py (FR-005)
- [x] T020 [US3] Claim expiry: release claims older than N hours in src/specgraph/queries.py (FR-005)

## Phase 5: User Story 4 - Agents use it without being told (Priority: P2)

- [x] T021 [US4] Agent skill and init command in src/specgraph/skill/SKILL.md (FR-008)
- [ ] T022 [US4] Verify MCP with `relate serve` from Claude Code and Antigravity; document config in docs/mcp.md (FR-008)
- [ ] T023 [US4] Record an agent session using next → claim → impact → trace for the demo video in docs/DEMO-SCRIPT.md (FR-008)

## Phase 6: User Story 5 - Explore the graph visually (Priority: P3)

- [x] T024 [US5] HTML view via relate.viz in src/specgraph/cli.py (FR-011)
- [ ] T025 [US5] Browser explorer on Relate WASM that loads graph.rl or the demo in web/index.html (FR-012)
- [ ] T026 [US5] Deploy web/ to GitHub Pages as the judge demo link in .github/workflows/pages.yml (FR-012), depends on T025

## Phase 7: Polish & Submission

- [ ] T027 [P] suggest-links command using full-text similarity, optional embeddings with user key in src/specgraph/suggest.py (FR-013)
- [ ] T028 README screenshots, GIF and architecture diagram in README.md
- [ ] T029 Demo video ≤ 2 min, Devpost form, repo topics `relate` and `relate-neo4j-hackathon` in docs/SUBMISSION-CHECKLIST.md
