# Feature Specification: SpecGraph Core

**Feature Branch**: `001-specgraph-core`
**Created**: 2026-11-30
**Status**: In progress

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what is missing (Priority: P1)

A developer building with Spec Kit and a coding agent runs one command and sees,
per feature, which requirements have no code, which have code but no test, and
which tasks are ticked but never produced their files.

**Independent Test**: run `specgraph ingest examples/todo-api && specgraph gaps`
and see every planted gap reported.

**Acceptance Scenarios**:

1. **Given** a repo with `specs/<feature>/spec.md` and `tasks.md`, **When** the user runs `specgraph ingest`, **Then** a single `.specgraph/graph.rl` file is created with requirements, tasks, files, functions, tests and commits linked.
2. **Given** that graph, **When** the user runs `specgraph gaps`, **Then** unimplemented, untested, task-less requirements, missing files, blocked tasks and untraced code are listed.

### User Story 2 - Know the blast radius before a change (Priority: P1)

Before an agent edits a file or function, it asks which requirements and user
stories depend on it and which tests to run afterwards.

**Acceptance Scenarios**:

1. **Given** `validate_title` is called by `create_todo`, **When** the agent runs `specgraph impact src/todo/validation.py`, **Then** both FR-001 and FR-002 and both tests are returned.

### User Story 3 - Several agents share one plan (Priority: P2)

Two or more coding agents work on the same repo. Each asks for the next task it
can start, claims it atomically, and never picks a task another agent holds.

**Acceptance Scenarios**:

1. **Given** six agents claim T008 at the same moment, **When** the claims finish, **Then** exactly one succeeds and five receive an error with a hint, none crash.

### User Story 4 - Agents use it without being told (Priority: P2)

`specgraph init` installs a skill so Claude Code, Antigravity and other agents
that read `AGENTS.md` call SpecGraph at the right moments of their workflow.

### User Story 5 - Explore the graph visually (Priority: P3)

A reviewer opens an interactive view of the graph in a browser, with nothing to
install, and follows a requirement to its code and tests.

### Edge Cases

- The same short id (`FR-001`) exists in several features → resolve by the file's planning feature, warn otherwise, and ask for the full id in `trace`/`claim`.
- A task names a file that does not exist yet → keep a `File {exists:false}` node.
- The repo is not a git repo → ingest without commits.
- Another process holds the graph file → retry, then exit 75 with a hint.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST parse Spec Kit `spec.md` (user stories, FR-, SC- items) and `tasks.md` (status, [P], [USn], file paths, FR refs, dependencies) for every feature under `specs/` [US1]
- **FR-002**: System MUST extract files, functions, call edges and requirement refs from source code and tests (docstrings, comments, `@pytest.mark.req`) [US1]
- **FR-003**: System MUST report coverage per feature and list gaps by type [US1]
- **FR-004**: System MUST answer impact (file/function → requirements, stories, tests) and trace (requirement → everything) through multi-hop traversal [US2]
- **FR-005**: System MUST let agents list startable tasks and claim/release them atomically, with claims kept across re-ingest [US3]
- **FR-006**: System MUST offer keyword search over the spec without any API key [US1]
- **FR-007**: Every command MUST support `--json` with `error` and `hint` fields on failure [US4]
- **FR-008**: System MUST install an agent skill (`.claude/skills`, `AGENTS.md`) and expose the graph over MCP via `relate serve` [US4]
- **FR-009**: System MUST link git commits to tasks, requirements and changed files from commit messages [US1]
- **FR-010**: System MUST provide a CI gate that fails below coverage thresholds, and a GitHub Action that comments the gaps and impact on a pull request [US1]
- **FR-011**: System MUST render an interactive HTML view of the graph [US5]
- **FR-012**: System MUST provide a zero-install browser explorer built on Relate's WebAssembly build that loads a `graph.rl` or the demo [US5]
- **FR-013**: System SHOULD suggest missing Task→Requirement links using full-text similarity, and optionally embeddings with a user-supplied key [US1]

### Key Entities

- **Feature, Story, Requirement, Criterion, Task**: parsed from Spec Kit artefacts.
- **File, Function**: parsed from code; tests are Functions with `is_test`.
- **Commit**: from `git log`.
- **Agent**: a coding agent holding claims.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A judge goes from `git clone` to seeing gaps on the demo in under 2 minutes with 3 commands (FR-001, FR-003)
- **SC-002**: `impact` on the demo returns exactly the expected requirements and tests (FR-004)
- **SC-003**: Under 6 concurrent claims, exactly one succeeds and no process crashes (FR-005)
- **SC-004**: SpecGraph's own repo reports 100% of P1 requirements implemented and verified by submission day (FR-003)
