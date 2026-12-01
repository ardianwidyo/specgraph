"""Tests for the zero-install Relate WASM browser explorer and Pages deploy (FR-012)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from specgraph import web_export
from specgraph.ingest import ingest
from specgraph.store import Store

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "todo-api"


@pytest.mark.req("FR-012")
def test_web_export_produces_nodes_edges_status_and_gaps(tmp_path):
    db_path = tmp_path / "demo.rl"
    out_path = tmp_path / "demo-graph.json"
    with Store(db_path) as store:
        ingest(DEMO, store, with_git=False)

    code = web_export.main(["--db", str(db_path), "--out", str(out_path)])
    assert code == 0
    bundle = json.loads(out_path.read_text(encoding="utf-8"))
    assert len(bundle["nodes"]) >= 30
    assert len(bundle["edges"]) >= 50
    assert len(bundle["status"]) == 2
    assert bundle["gaps"]["unimplemented_requirements"]


@pytest.mark.req("FR-012")
def test_browser_explorer_and_pages_workflow_are_present():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert "@relate/relate-wasm" in html
    assert "graph.rl" in html
    assert "demo-graph.json" in html

    demo_json = json.loads((ROOT / "web" / "demo-graph.json").read_text(encoding="utf-8"))
    assert demo_json["nodes"] and demo_json["edges"]

    workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert "deploy-pages" in workflow
    assert "web_export" in workflow
