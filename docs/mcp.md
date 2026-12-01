# Exposing SpecGraph over MCP (`relate serve`)

SpecGraph stores the entire traceability graph in a single Relate file (`.specgraph/graph.rl`).
Instead of maintaining a custom MCP server, `specgraph mcp` delegates directly to Relate's
built-in read-only MCP server:

```bash
relate serve --mcp stdio --database .specgraph/graph.rl --read-only
```

This lets any MCP-capable coding agent (Claude Code, Antigravity, Cursor, Windsurf, etc.)
query requirements, tasks, code, tests, and commits directly over Cypher without mutating
the graph.

## Prerequisites

1. Build the graph in your repository:
   ```bash
   specgraph ingest
   ```
2. Install the `relate` CLI (used by `specgraph mcp`):
   ```bash
   # macOS / Linux
   curl -sSfL https://relatedb.ai/install.sh | bash
   ```
   Verify it is on `PATH`:
   ```bash
   relate --version
   ```

## Claude Code Configuration

### Option A: CLI (`claude mcp add`)

```bash
claude mcp add specgraph -- specgraph --db .specgraph/graph.rl mcp
```

Or invoke `relate` directly:

```bash
claude mcp add specgraph -- relate serve --mcp stdio --database .specgraph/graph.rl --read-only
```

### Option B: Project `.mcp.json`

Add `.mcp.json` at the repository root:

```json
{
  "mcpServers": {
    "specgraph": {
      "command": "relate",
      "args": [
        "serve",
        "--mcp",
        "stdio",
        "--database",
        ".specgraph/graph.rl",
        "--read-only"
      ]
    }
  }
}
```

> Using `specgraph mcp` as the command also works when `specgraph` is on `PATH`:
> `"command": "specgraph", "args": ["--db", ".specgraph/graph.rl", "mcp"]`.

## Antigravity Configuration

Add the server to your Antigravity MCP config (`~/.gemini/antigravity/mcp_config.json`
or workspace MCP settings):

```json
{
  "mcpServers": {
    "specgraph": {
      "command": "relate",
      "args": [
        "serve",
        "--mcp",
        "stdio",
        "--database",
        "/absolute/path/to/repo/.specgraph/graph.rl",
        "--read-only"
      ]
    }
  }
}
```

Combine this with `specgraph init --agent antigravity` (which adds the workflow instructions
to `AGENTS.md`) so the agent automatically checks impact and claims tasks before editing code.

## Verification Steps

1. Confirm the graph file exists:
   ```bash
   specgraph status --json
   ```
2. Start the MCP server manually in a terminal and verify it accepts stdio JSON-RPC:
   ```bash
   specgraph --db .specgraph/graph.rl mcp
   ```
   If `relate` is not installed yet, `specgraph mcp --json` exits with code `2` and returns
   a JSON `{error, hint}` payload with the install command.
3. In **Claude Code**, run `/mcp` and verify `specgraph` appears as connected, then ask:
   > "Query the specgraph MCP server for all requirements that have no tests yet."
4. In **Antigravity**, open the MCP server list, verify `specgraph` is active, and ask the
   same question.

## Useful Read-Only Cypher Queries over MCP

**List all unimplemented requirements:**
```cypher
MATCH (r:Requirement)
WHERE NOT EXISTS { MATCH (r)<-[:IMPLEMENTS]-(x) WHERE x:Function OR x:File }
  AND NOT EXISTS { MATCH (r)<-[:IMPLEMENTS]-(:Task {done:true})-[:TOUCHES]->(:File {exists:true}) }
RETURN r.id AS id, r.text AS text
ORDER BY id
```

**Blast radius of a file (requirements + tests):**
```cypher
MATCH (fn:Function {file: 'src/todo/validation.py'})
MATCH (caller:Function)-[:CALLS*0..4]->(fn)
OPTIONAL MATCH (caller)-[:IMPLEMENTS]->(r:Requirement)
OPTIONAL MATCH (t:Function)-[:CALLS*1..4]->(fn) WHERE t.is_test
RETURN collect(DISTINCT r.id) AS requirements, collect(DISTINCT t.id) AS tests
```

**Startable tasks ordered by priority:**
```cypher
MATCH (t:Task {done:false})
WHERE NOT EXISTS { MATCH (t)-[:CLAIMED_BY]->(:Agent) }
  AND NOT EXISTS { MATCH (t)-[:DEPENDS_ON]->(:Task {done:false}) }
OPTIONAL MATCH (t)-[:FOR_STORY]->(s:Story)
RETURN t.id AS id, s.priority AS priority, t.text AS text
ORDER BY coalesce(s.priority, 'P9'), id
```

> Because `relate serve` runs with `--read-only`, write operations (`ingest`, `claim`,
> `release`) should still go through the `specgraph` CLI so transactions and lock retries
> are enforced.
