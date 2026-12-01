"""Tests for suggest-links full-text similarity and optional embeddings (FR-013)."""

from __future__ import annotations

import json

import pytest

from specgraph import cli, suggest
from specgraph.ingest import ingest
from specgraph.store import Store


def _make_sample_repo(tmp_path):
    spec_dir = tmp_path / "specs" / "001-notes"
    spec_dir.mkdir(parents=True)
    (spec_dir / "spec.md").write_text(
        "# Feature Specification: Notes\n"
        "### User Story 1 - Manage notes (Priority: P1)\n"
        "- **FR-001**: System MUST export notes as CSV with a header row [US1]\n"
        "- **FR-002**: System MUST archive completed notes [US1]\n",
        encoding="utf-8",
    )
    (spec_dir / "tasks.md").write_text(
        "## Phase 1\n"
        "- [ ] T001 Export notes to CSV header format in src/export.py\n"
        "- [x] T002 Archive completed notes in src/archive.py (FR-002)\n",
        encoding="utf-8",
    )
    return tmp_path


@pytest.mark.req("FR-013")
def test_suggest_links_offline_fulltext_ranks_matching_requirement(tmp_path):
    repo = _make_sample_repo(tmp_path)
    with Store(tmp_path / "graph.rl") as store:
        ingest(repo, store, with_git=False)
        res = suggest.suggest_links(store)

    assert res["ok"] is True
    assert res["mode"] == "fulltext"
    # T002 is already linked to FR-002, so only T001 should appear.
    assert [s["task"] for s in res["suggestions"]] == ["001-notes/T001"]
    top = res["suggestions"][0]["candidates"][0]
    assert top["requirement"] == "001-notes/FR-001"
    assert top["score"] > 0


@pytest.mark.req("FR-013")
def test_suggest_links_embeddings_requires_api_key(tmp_path, monkeypatch, capsys):
    repo = _make_sample_repo(tmp_path)
    db = tmp_path / "graph.rl"
    with Store(db) as store:
        ingest(repo, store, with_git=False)

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    code = cli.main(["--db", str(db), "suggest-links", "--embeddings", "--json"])
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert "OPENAI_API_KEY" in payload["error"]
    assert "hint" in payload


@pytest.mark.req("FR-013")
def test_suggest_links_embeddings_uses_cosine_similarity(tmp_path, monkeypatch):
    repo = _make_sample_repo(tmp_path)
    with Store(tmp_path / "graph.rl") as store:
        ingest(repo, store, with_git=False)
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        # Vectors for [T001, FR-001, FR-002]
        monkeypatch.setattr(
            suggest,
            "_fetch_embeddings",
            lambda texts, api_key, model: [
                [1.0, 0.0],  # T001
                [0.98, 0.2],  # FR-001 (closest)
                [0.0, 1.0],  # FR-002
            ],
        )
        res = suggest.suggest_links(store, use_embeddings=True)

    assert res["ok"] is True
    assert res["mode"] == "embeddings"
    assert res["suggestions"][0]["candidates"][0]["requirement"] == "001-notes/FR-001"
