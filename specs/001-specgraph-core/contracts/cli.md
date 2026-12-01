# CLI Contract

Global: `specgraph [--db PATH] [--json] <command> ...` (`--json` may appear anywhere).
Env: `SPECGRAPH_DB`, `SPECGRAPH_AGENT`.

| Command | Purpose | JSON shape | Exit |
|---|---|---|---|
| `init [path] [--agent claude-code\|antigravity\|agents-md\|all]` | install skill, gitignore | text | 0 |
| `ingest [path] [--no-git] [--exclude PREFIX]...` | rebuild graph | `{features, requirements, tasks, files, functions, commits, links, warnings[]}` | 0 |
| `status [--feature F]` | coverage | `[{feature, requirements, implemented, verified, implemented_pct, verified_pct, tasks, tasks_done}]` | 0 |
| `gaps [--feature F]` | missing links | `{unimplemented_requirements[], implemented_but_untested[], requirements_without_tasks[], done_tasks_with_missing_files[], blocked_tasks[], untraced_functions[]}` | 0 |
| `trace REQ` | one requirement | `{requirement, stories[], criteria[], tasks[], code[], tests[], commits[]}` or `{error, hint, candidates?}` | 0 / 1 |
| `impact TARGET [--depth N]` | blast radius | `{target, functions[], affected_functions[], requirements[], stories[], tests_to_run[]}` | 0 |
| `find TEXT [--limit N]` | keyword search | `[{kind, id, text, score}]` | 0 |
| `suggest-links [--feature F] [--limit N] [--min-score F] [--embeddings]` | suggest missing Task→Req links | `{ok, mode, suggestions[{task, task_text, candidates[]}]}` or `{ok:false, error, hint}` | 0 / 1 |
| `next [--feature F] [--limit N]` | startable tasks | `[{id, text, parallel, priority, requirements[]}]` | 0 |
| `claim TASK [--agent NAME]` | atomic claim | `{ok, task, agent}` or `{ok:false, error, hint?, candidates?}` | 0 / 1 |
| `release [TASK] [--agent NAME] [--expired-hours N]` | drop claim or expire stale claims | `{ok, released, tasks?, cutoff?}` | 0 / 1 |
| `check [--min-implemented N] [--min-verified N]` | CI gate | `{ok, features[], failed[]}` | 0 / 1 |
| `query CYPHER` | raw Cypher | rows | 0 |
| `viz [--out FILE] [--cypher Q]` | HTML view | text | 0 / 2 |
| `mcp` | exec `relate serve --mcp stdio --database DB --read-only` | — | 2 if CLI missing |

Errors: `{"error": str, "hint": str}`. Exit 75 = graph locked by another process.
