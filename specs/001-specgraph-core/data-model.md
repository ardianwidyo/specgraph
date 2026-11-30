# Data Model: SpecGraph Core

```mermaid
graph LR
  Story -->|IN_FEATURE| Feature
  Requirement -->|IN_FEATURE| Feature
  Task -->|IN_FEATURE| Feature
  Requirement -->|PART_OF| Story
  Criterion -->|MEASURES| Requirement
  Task -->|FOR_STORY| Story
  Task -->|IMPLEMENTS| Requirement
  Task -->|TOUCHES| File
  Task -->|DEPENDS_ON| Task
  Task -->|CLAIMED_BY| Agent
  Function -->|DEFINED_IN| File
  Function -->|CALLS| Function
  Function -->|IMPLEMENTS| Requirement
  File -->|IMPLEMENTS| Requirement
  TestFunction["Function (is_test)"] -->|VERIFIES| Requirement
  TestFunction -->|CALLS| Function
  Commit -->|CHANGED| File
  Commit -->|COMPLETES| Task
  Commit -->|REFERENCES| Requirement
```

## Nodes

| Label | Key | Properties |
|---|---|---|
| Feature | `id` (dir name) | title, path |
| Story | `id` = `<feature>/US1` | key, title, priority, feature |
| Requirement | `id` = `<feature>/FR-001` | key, text, feature |
| Criterion | `id` = `<feature>/SC-001` | key, text, feature |
| Task | `id` = `<feature>/T001` | key, text, done, parallel, phase, story, feature |
| File | `path` | language, is_test, exists |
| Function | `id` = `<path>::<qualname>` | name, qualname, file, line, end_line, is_test, in_test_file |
| Commit | `sha` | author, date, subject |
| Agent | `name` | — |

## Derived rules

- **implemented** = `(r)<-[:IMPLEMENTS]-(Function|File)` OR `(r)<-[:IMPLEMENTS]-(Task {done})-[:TOUCHES]->(File {exists})`
- **verified** = `(r)<-[:VERIFIES]-(test)` OR `(r)<-[:IMPLEMENTS]-(fn)<-[:CALLS*1..3]-(test)`
- **startable task** = not done, unclaimed, every `DEPENDS_ON` target done

## Indexes

Unique constraints on every key above; indexes on `Function.name`,
`Requirement.key`, `Task.key`; full-text index `spec_text` over
Requirement/Task/Story/Criterion text and title.
