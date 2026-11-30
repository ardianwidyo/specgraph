# Feature Specification: Todo API

**Feature Branch**: `001-todo-api`
**Status**: Draft

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Capture a todo (Priority: P1)

A user writes down something they need to do and sees it in their list.

**Acceptance Scenarios**:

1. **Given** an empty list, **When** the user adds "buy milk", **Then** the list shows one open todo.

### User Story 2 - Finish and review todos (Priority: P2)

A user marks todos done and filters the list to what is still open.

### User Story 3 - Export the list (Priority: P3)

A user downloads their todos as CSV to share them.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST let a user create a todo with a title of 1–200 characters [US1]
- **FR-002**: System MUST reject an empty or whitespace-only title with a clear error [US1]
- **FR-003**: Users MUST be able to mark a todo as done [US2]
- **FR-004**: Users MUST be able to list only open todos [US2]
- **FR-005**: System MUST export all todos as CSV with a header row [US3]

### Key Entities

- **Todo**: id, title, done, created_at

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A new user can add their first todo in under 10 seconds (FR-001)
- **SC-002**: 100% of invalid titles are rejected with a message naming the rule (FR-002)
