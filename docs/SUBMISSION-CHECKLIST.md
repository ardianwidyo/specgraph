# Devpost submission checklist (Relate by Neo4j Hackathon)

Deadline: **Fri 11 Dec 2026, 18:00 PST** (Sat 12 Dec 09:00 WIB).

- [ ] Public GitHub repo, open-source license (MIT ✓)
- [x] GitHub topic `relate` (required) and `relate-neo4j-hackathon` (recommended), kept until 17 Dec
- [ ] All work started on/after 11 Nov 2026; any reused code disclosed
- [ ] Title + description: what it does, why it is useful, who benefits
- [ ] Setup instructions a judge can follow (README "Try it in 2 minutes")
- [ ] Demo: video ≤ 2 min, public, no login (and/or GitHub Pages link)
- [ ] Statement of Relate capabilities, third-party tools and AI tools used (README "Hackathon disclosure")
- [ ] If any LLM feature exists: provider, model and the env var where judges put their key; feature shown in the video
- [ ] No real keys or access codes committed
- [ ] Relate logo/mascot not modified; no implied Neo4j endorsement
- [ ] Fresh-clone test on a clean machine: `pip install -e . && cd examples/todo-api && specgraph ingest && specgraph gaps`

## Judging map

| Criterion | Points | Evidence in this repo |
|---|---|---|
| Relate & connected context | 30 | multi-hop impact/trace, transactions for claims, full-text, MCP, single-file graph, WASM explorer |
| Functionality | 25 | `pytest`, demo with every gap type, `specgraph check` in CI |
| Usefulness | 20 | Spec Kit + coding-agent users; PR comment action |
| Documentation | 15 | README, quickstart, CLI contract, data model |
| Creativity | 10 | the tool tracks its own development; agents coordinate through the graph |
