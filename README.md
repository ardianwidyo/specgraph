# SpecGraph

**A traceability graph for agentic development: requirement → task → code → test → commit, stored in one [Relate](https://relatedb.ai) file.**

Coding agents write code fast, and they lose track of *why* just as fast. With
[Spec Kit](https://github.com/github/spec-kit) your plan lives in `spec.md` and
`tasks.md`, but nothing connects those files to the code and tests the agents
produce. So questions like these go unanswered:

- Which requirements still have **no code**? Which have code but **no test**?
- Which tasks are ticked ✅ but never produced the file they promised?
- If an agent changes `validation.py`, **which requirements and user stories break**, and which tests must run?
- Two agents work in parallel: **who is doing which task**, and how do they avoid colliding?

SpecGraph answers each one with a multi-hop graph query. It runs inside your repo
with no server and no API key, and it ships a skill so your coding agent calls it
on its own.

![SpecGraph terminal output and Relate traceability graph](docs/assets/specgraph-overview.svg)

```mermaid
flowchart LR
  subgraph Inputs["Repository Artefacts"]
    SK["specs/*/spec.md & tasks.md"]
    Code["Python AST & TS/JS Tree-sitter"]
    Git["git log"]
  end
  subgraph Core["SpecGraph (Single Relate File)"]
    Parsers["Parsers (dataclasses)"]
    Ingest["Single-Tx Ingest"]
    DB[(".specgraph/graph.rl")]
  end
  subgraph Consumers["Humans, Agents & CI"]
    CLI["CLI (--json) & suggest-links"]
    Skill["Agent Skill & MCP (relate serve)"]
    CI["CI Gate & PR Comment Action"]
    WASM["Browser Explorer (Relate WASM)"]
  end
  SK & Code & Git --> Parsers --> Ingest --> DB
  DB --> CLI & Skill & CI & WASM
```

## Try it in 2 minutes

```bash
git clone https://github.com/ardianwidyo/specgraph && cd specgraph
pip install -e .                 # Python 3.10+, installs relate-db
cd examples/todo-api             # a tiny Spec Kit project with one planted gap of each kind
specgraph ingest                 # builds .specgraph/graph.rl
specgraph status
specgraph gaps
specgraph impact src/todo/validation.py
specgraph trace 001-todo-api/FR-002
```

No LLM, API key or Neo4j server is needed for any of this.

<details><summary>Sample output</summary>

```text
001-todo-api
  implemented ████████████████░░░░ 4/5
  verified    ████████░░░░░░░░░░░░ 2/5
  tasks done  6/8

Requirements with no implementing code (3)
  001-todo-api/FR-004   Users MUST be able to list only open todos [US2]
Implemented but no test reaches them (2)
  001-todo-api/FR-003   Users MUST be able to mark a todo as done [US2]
  001-todo-api/FR-005   System MUST export all todos as CSV with a header row [US3]
Tasks marked done whose files do not exist (1)
  001-todo-api/T001     ...  ['docs/usage.md']
Open tasks waiting on open tasks (1)
  002-reminders/T002    ['002-reminders/T001']
Production functions no requirement reaches (1)
  src/todo/util.py::debug_dump

$ specgraph impact src/todo/validation.py
  functions:     validate_title, TodoStore.create_todo        ← found through the CALLS graph
  requirements:  001-todo-api/FR-001, 001-todo-api/FR-002
  user stories:  001-todo-api/US1 Capture a todo
  tests to run:  test_blank_title_is_rejected, test_create_todo_appears_in_list
```
</details>

## Use it with your coding agent

```bash
specgraph init                   # writes .claude/skills/specgraph/SKILL.md and an AGENTS.md section
relate skill install --agent antigravity   # optional: teach the agent Relate itself
```

The skill tells the agent to run, with `--json`:

| Moment | Command |
|---|---|
| start of session | `specgraph ingest` |
| pick work | `specgraph next` → `specgraph claim T006 --agent <name>` (atomic; fails if another agent holds it) |
| before editing | `specgraph impact <file or function>` → read `requirements`, run `tests_to_run` |
| before saying "done" | `specgraph trace FR-004` → `code` and `tests` must not be empty; `specgraph gaps` |

Every command accepts `--json` and returns `{"error": ..., "hint": ...}` when
something is wrong, so the agent knows what to do next.

**MCP:** any MCP client can query the graph directly through Relate's own server (see [`docs/mcp.md`](docs/mcp.md)):

```bash
relate serve --mcp stdio --database .specgraph/graph.rl --read-only   # or: specgraph mcp
```

## Browser Explorer (Relate WASM)

Explore the demo graph or drop your own `.specgraph/graph.rl` directly in the browser with nothing to install:

- **Live Demo (GitHub Pages):** `https://ardianwidyo.github.io/specgraph/`
- **Local preview:** open [`web/index.html`](web/index.html) via any static server (`python -m http.server -d web 8080`).

### Linking conventions

SpecGraph reads links that agents and humans already write:

| Where | Write | Creates |
|---|---|---|
| `tasks.md` | `- [ ] T006 [US2] Filter open todos in src/todo/store.py (FR-004), depends on T005` | Task→Story, Task→File, Task→Requirement, Task→Task |
| docstring/comment | `"""Create a todo. Implements FR-001."""` | Function→Requirement |
| test | `@pytest.mark.req("FR-001")` | Test→Requirement (calls are followed too) |
| commit message | `T006: filter open todos (FR-004)` | Commit→Task, Commit→Requirement, Commit→File |

Spec Kit restarts FR-001 in every feature, so ids are stored as
`001-todo-api/FR-001`. Short refs resolve to the feature whose tasks planned
that file; ambiguous ones get a warning, and `trace`/`claim` list the candidates.

## How SpecGraph uses Relate

| Relate capability | Where |
|---|---|
| **Embedded, single file** | the whole graph is `.specgraph/graph.rl`: gitignored, rebuildable, nothing to deploy |
| **Cypher traversal in process** | `impact` follows `CALLS*0..4` up the call graph, then joins to requirements, stories and tests; `untraced_functions` is a negated variable-length pattern |
| **Transactions** | ingest is one transaction (agents never read a half-built graph); `claim` checks and writes atomically. In our test, 6 processes claim one task at once: exactly 1 wins and 5 get an error with a hint |
| **Full-text index** | `specgraph find "csv"` searches the spec with no embedding key |
| **Agent-ready results** | `--json` everywhere, with errors that explain the fix |
| **MCP** | `relate serve --mcp` exposes the same graph to any agent |
| **Viz & WASM** | `specgraph viz` renders an interactive HTML graph via `relate.viz` (`pip install 'specgraph[viz]'`), and `web/index.html` runs `@relate/relate-wasm` in the browser |

## Commands

`init`, `ingest`, `status`, `gaps`, `trace`, `impact`, `find`, `suggest-links`, `next`, `claim`,
`release`, `check` (CI gate), `query` (raw Cypher), `viz`, `mcp`. See
[`specs/001-specgraph-core/contracts/cli.md`](specs/001-specgraph-core/contracts/cli.md).

```bash
specgraph check --min-implemented 100 --min-verified 80   # non-zero exit when coverage drops
specgraph suggest-links                                   # offline full-text Task -> Requirement suggestions
specgraph release --expired-hours 24                      # expire stale agent claims
specgraph query "MATCH (r:Requirement)<-[:VERIFIES]-(t) RETURN r.id AS req, count(t) AS tests"
```

## SpecGraph tracks itself

This repo is a Spec Kit project. Its own spec lives in
[`specs/001-specgraph-core`](specs/001-specgraph-core), and its tests are marked
with the requirements they verify:

```bash
specgraph ingest . --exclude examples && specgraph status && specgraph next
```

## Development

```bash
pip install -e '.[dev,viz]'
pytest
ruff check src tests
```

Architecture: parsers (`src/specgraph/parsers/`) return plain dataclasses;
`ingest.py` writes them in one transaction; `queries.py` holds every question as
Cypher; only `store.py` imports `relate`. See
[`specs/001-specgraph-core/plan.md`](specs/001-specgraph-core/plan.md).

## Hackathon disclosure

Built for the **Relate by Neo4j Hackathon** (started on or after 11 Nov 2026).
Relate capabilities used: embedded Python library (`relate-db`), Cypher, transactions,
full-text index, `relate.viz`, MCP server (`relate serve`), `@relate/relate-wasm`,
and agent skill install. Third-party tools: Python standard library, optional
`neo4j-viz` (`[viz]`), optional `tree-sitter` (`[ts]`), and optional OpenAI
embeddings (`specgraph suggest-links --embeddings`, off by default, reads
`OPENAI_API_KEY` from the environment). AI tools: the project was developed with
AI coding assistants (Claude, Google Antigravity) driven by the Spec Kit spec in
this repo; all code was reviewed and tested by the author.

## License

MIT
