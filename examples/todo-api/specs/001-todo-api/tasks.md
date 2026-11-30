# Tasks: Todo API

**Input**: Design documents from `/specs/001-todo-api/`

## Phase 1: Setup

- [x] T001 Create package skeleton in src/todo/__init__.py and usage notes in docs/usage.md

## Phase 2: User Story 1 - Capture a todo (Priority: P1) 🎯 MVP

- [x] T002 [US1] Todo model and in-memory store in src/todo/store.py (FR-001)
- [x] T003 [US1] Title validation in src/todo/validation.py (FR-002)
- [x] T004 [P] [US1] Tests for create and validation in tests/test_create.py (FR-001, FR-002)

## Phase 3: User Story 2 - Finish and review todos (Priority: P2)

- [x] T005 [US2] Mark done in src/todo/store.py (FR-003)
- [ ] T006 [US2] Filter open todos in src/todo/store.py (FR-004), depends on T005

## Phase 4: User Story 3 - Export the list (Priority: P3)

- [x] T007 [US3] CSV export in src/todo/export.py (FR-005)
- [ ] T008 [P] [US3] Tests for CSV export in tests/test_export.py (FR-005), depends on T007
