# Demo video script (≤ 2:00)

| Time | Screen | Voice-over |
|---|---|---|
| 0:00–0:15 | Agent writing code fast in a Spec Kit repo | "Coding agents ship code fast. But which requirement is this code for, and is it tested? Nobody knows." |
| 0:15–0:30 | `specgraph ingest` → `status` bars | "SpecGraph turns your Spec Kit plan, code, tests and commits into one Relate graph file. No server, no key." |
| 0:30–0:50 | `specgraph gaps` | "One command: requirements with no code, code with no test, tasks ticked but never built, untraced code." |
| 0:50–1:10 | `specgraph impact src/todo/validation.py` | "Before an agent edits a file, it asks the graph. Relate walks the call graph up to the requirements, stories and tests it must re-run." |
| 1:10–1:30 | Two terminals: two agents run `next` + `claim T006` | "Two agents, one plan. Claims are Relate transactions: one wins, the other gets a hint and picks the next task." |
| 1:30–1:45 | Agent session (Claude Code / Antigravity) calling the skill on its own | "`specgraph init` installs a skill, so agents do this on their own, and MCP exposes the same graph." |
| 1:45–2:00 | Browser explorer / viz, repo URL | "SpecGraph tracks its own development. Try it in two minutes: link below." |

Record with OBS at 1080p. Use music you have rights to, or no music.

---

## Recorded Agent Session (`next` → `claim` → `impact` → `trace`)

Captured against `examples/todo-api` so the demo video can replay these exact commands.

### 1. Ingest the repository

```bash
specgraph ingest examples/todo-api --no-git --json
```

```json
{
  "features": 2,
  "requirements": 7,
  "tasks": 10,
  "files": 7,
  "functions": 10,
  "commits": 0,
  "links": 87,
  "warnings": []
}
```

### 2. Ask for startable tasks (`next`)

```bash
specgraph next --json
```

```json
[
  {
    "id": "002-reminders/T001",
    "text": "Add due_date to Todo in src/todo/store.py (FR-001)",
    "parallel": false,
    "priority": "P1",
    "requirements": ["FR-001"]
  },
  {
    "id": "001-todo-api/T006",
    "text": "Filter open todos in src/todo/store.py (FR-004), depends on T005",
    "parallel": false,
    "priority": "P2",
    "requirements": ["FR-004"]
  },
  {
    "id": "001-todo-api/T008",
    "text": "Tests for CSV export in tests/test_export.py (FR-005), depends on T007",
    "parallel": true,
    "priority": "P3",
    "requirements": ["FR-005"]
  }
]
```

### 3. Two agents race to claim `T006` (`claim`)

Agent 1 (`claude-code`) claims `T006`:

```bash
specgraph claim T006 --agent claude-code --json
```

```json
{
  "ok": true,
  "task": "001-todo-api/T006",
  "agent": "claude-code"
}
```

Agent 2 (`antigravity`) tries to claim the same task and receives an actionable hint:

```bash
specgraph claim T006 --agent antigravity --json
```

```json
{
  "ok": false,
  "error": "001-todo-api/T006 is claimed by claude-code",
  "hint": "run `specgraph next` to pick another task"
}
```

### 4. Check blast radius before editing (`impact`)

```bash
specgraph impact src/todo/validation.py --json
```

```json
{
  "target": "src/todo/validation.py",
  "functions": [
    "src/todo/validation.py::validate_title"
  ],
  "affected_functions": [
    "src/todo/store.py::TodoStore.create_todo",
    "src/todo/validation.py::validate_title"
  ],
  "requirements": [
    {
      "id": "001-todo-api/FR-001",
      "text": "System MUST let a user create a todo with a title of 1–200 characters [US1]"
    },
    {
      "id": "001-todo-api/FR-002",
      "text": "System MUST reject an empty or whitespace-only title with a clear error [US1]"
    }
  ],
  "stories": [
    {
      "id": "001-todo-api/US1",
      "title": "Capture a todo"
    }
  ],
  "tests_to_run": [
    "tests/test_create.py::test_blank_title_is_rejected",
    "tests/test_create.py::test_create_todo_appears_in_list"
  ]
}
```

### 5. Trace a requirement end-to-end (`trace`)

When a short id exists in multiple features, SpecGraph asks for the full id:

```bash
specgraph trace FR-001 --json
```

```json
{
  "error": "FR-001 exists in 2 features",
  "hint": "pass the full id",
  "candidates": [
    "001-todo-api/FR-001",
    "002-reminders/FR-001"
  ]
}
```

Passing the full id returns stories, criteria, tasks, code, tests, and commits:

```bash
specgraph trace 001-todo-api/FR-001 --json
```
