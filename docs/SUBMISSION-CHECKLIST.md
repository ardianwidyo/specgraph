# Devpost submission checklist (Relate by Neo4j Hackathon)

Deadline: **Fri 11 Dec 2026, 18:00 PST** (Sat 12 Dec 09:00 WIB).

## Repository & Technical Readiness

- [x] Public GitHub repo, open-source license (MIT ✓)
- [x] GitHub topic `relate` (required) and `relate-neo4j-hackathon` (recommended), kept until 17 Dec
- [x] All work started on/after 11 Nov 2026; any reused code disclosed (`README.md` Hackathon disclosure)
- [x] Title + description prepared below: what it does, why it is useful, who benefits
- [x] Setup instructions a judge can follow (`README.md` "Try it in 2 minutes")
- [x] Statement of Relate capabilities, third-party tools and AI tools used (`README.md` "Hackathon disclosure")
- [x] Optional LLM/embedding feature disclosed: `specgraph suggest-links --embeddings` (OpenAI `text-embedding-3-small`, off by default, reads `OPENAI_API_KEY` from env; offline full-text is the default)
- [x] No real keys or access codes committed
- [x] Relate logo/mascot not modified; no implied Neo4j endorsement
- [x] Fresh-clone test verified: `pip install -e . && cd examples/todo-api && specgraph ingest && specgraph gaps`
- [x] GitHub Pages workflow ready (`.github/workflows/pages.yml` → `https://ardianwidyo.github.io/specgraph/`)

## Final Manual Steps (Before Clicking Submit on Devpost)

- [ ] Enable GitHub Pages in repo Settings → Pages → Source: **GitHub Actions**
- [ ] Record & upload ≤ 2 min demo video (public, no login) following [`docs/DEMO-SCRIPT.md`](DEMO-SCRIPT.md)
- [ ] Paste the copy below into the Devpost submission form and attach video + GitHub Pages URL

## Ready-to-Paste Devpost Copy

**Project Name:** SpecGraph

**Tagline:** A traceability graph for agentic development — requirement → task → code → test → commit — stored in one Relate file.

**Short Description:**
Coding agents write code fast, but lose track of *why* just as fast. SpecGraph turns any GitHub Spec Kit repository (`spec.md`, `tasks.md`, Python/TS/JS code, tests, and git commits) into a single embedded Relate graph file (`.specgraph/graph.rl`) with zero servers and zero API keys. Humans and coding agents run multi-hop Cypher queries for coverage (`status`), missing links (`gaps`), call-graph blast radius (`impact`), end-to-end traceability (`trace`), atomic multi-agent task claiming (`next`/`claim`/`release`), link suggestions (`suggest-links`), CI gates (`check`), PR impact comments, MCP (`relate serve`), and a zero-install Relate WASM browser explorer.

## Judging Map

| Criterion | Points | Evidence in this repo |
|---|---|---|
| Relate & connected context | 30 | multi-hop `impact`/`trace`, transactions for atomic `claim` (6-process concurrency test), full-text index (`find`, `suggest-links`), MCP (`docs/mcp.md`), single-file graph, Relate WASM browser explorer (`web/index.html`) |
| Functionality | 25 | full `pytest` suite (`@pytest.mark.req`), demo with every gap type (`examples/todo-api`), `specgraph check` in CI, tree-sitter TS/JS parser |
| Usefulness | 20 | Spec Kit + coding-agent users; PR comment action (`.github/workflows/pr-comment.yml`); agent skill (`specgraph init`) |
| Documentation | 15 | `README.md` with Mermaid diagram & SVG preview, `docs/mcp.md`, `docs/DEMO-SCRIPT.md`, `contracts/cli.md`, `data-model.md` |
| Creativity | 10 | SpecGraph dogfoods and tracks its own spec/tasks/tests; multiple agents coordinate atomically through the graph |
