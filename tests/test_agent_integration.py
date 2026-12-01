"""Tests for agent skill installation and MCP server invocation (FR-008)."""

from __future__ import annotations

import json
import os
import shutil

import pytest

from specgraph import cli


@pytest.mark.req("FR-008")
def test_init_installs_claude_skill_agents_md_and_gitignore(tmp_path, capsys):
    code = cli.main(["init", str(tmp_path), "--agent", "all", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True

    skill = tmp_path / ".claude" / "skills" / "specgraph" / "SKILL.md"
    agents = tmp_path / "AGENTS.md"
    gitignore = tmp_path / ".gitignore"
    assert skill.exists() and "specgraph" in skill.read_text(encoding="utf-8")
    assert agents.exists() and "<!-- specgraph -->" in agents.read_text(encoding="utf-8")
    assert ".specgraph/" in gitignore.read_text(encoding="utf-8")

    # Running init a second time does not duplicate AGENTS.md or .gitignore entries.
    code2 = cli.main(["init", str(tmp_path), "--agent", "antigravity", "--json"])
    assert code2 == 0
    assert agents.read_text(encoding="utf-8").count("<!-- specgraph -->") == 1
    assert gitignore.read_text(encoding="utf-8").count(".specgraph/") == 1


@pytest.mark.req("FR-008")
def test_mcp_returns_exit_2_with_hint_when_relate_cli_missing(monkeypatch, capsys):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    code = cli.main(["--db", ".specgraph/graph.rl", "mcp", "--json"])
    assert code == 2
    payload = json.loads(capsys.readouterr().out)
    assert "error" in payload and "hint" in payload
    assert "relate serve --mcp stdio" in payload["hint"]


@pytest.mark.req("FR-008")
def test_mcp_execs_relate_serve_read_only(monkeypatch):
    called: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/local/bin/relate")
    monkeypatch.setattr(os, "execvp", lambda prog, args: called.append((prog, args)))

    code = cli.main(["--db", "custom.rl", "mcp"])
    assert code == 0
    assert called == [
        (
            "/usr/local/bin/relate",
            ["relate", "serve", "--mcp", "stdio", "--database", "custom.rl", "--read-only"],
        )
    ]
