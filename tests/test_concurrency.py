"""Concurrency and claim-expiry tests for multi-agent coordination (FR-005)."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from specgraph import cli, queries
from specgraph.ingest import ingest
from specgraph.store import Store

DEMO = Path(__file__).resolve().parents[1] / "examples" / "todo-api"


@pytest.mark.req("FR-005")
def test_six_processes_claiming_same_task_exactly_one_wins(tmp_path):
    """SC-003: Under 6 concurrent claims, exactly one succeeds and no process crashes."""
    db_path = tmp_path / "graph.rl"
    with Store(db_path) as store:
        ingest(DEMO, store, with_git=False)

    # Launch 6 OS processes simultaneously competing to claim T008.
    procs = [
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "specgraph.cli",
                "--db",
                str(db_path),
                "claim",
                "T008",
                "--agent",
                f"agent-{i}",
                "--json",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for i in range(6)
    ]

    results = []
    for p in procs:
        stdout, stderr = p.communicate(timeout=30)
        assert p.returncode in (0, 1), f"unexpected crash exit={p.returncode} stderr={stderr}"
        payload = json.loads(stdout)
        results.append((p.returncode, payload))

    winners = [payload for code, payload in results if code == 0 and payload.get("ok")]
    losers = [payload for code, payload in results if code == 1 and not payload.get("ok")]

    assert len(winners) == 1
    assert len(losers) == 5
    for loser in losers:
        assert "error" in loser and "claimed by" in loser["error"]
        assert "hint" in loser

    with Store(db_path, read_only=True) as store:
        holders = store.run(
            "MATCH (t:Task {key:'T008'})-[:CLAIMED_BY]->(a:Agent) RETURN a.name AS name"
        )
        assert [h["name"] for h in holders] == [winners[0]["agent"]]


@pytest.mark.req("FR-005")
def test_expire_claims_releases_only_stale_claims(tmp_path):
    """T020: Claims older than N hours are released; fresh claims stay."""
    db_path = tmp_path / "graph.rl"
    now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
    stale_at = (now - timedelta(hours=5)).isoformat(timespec="seconds")
    fresh_at = (now - timedelta(hours=1)).isoformat(timespec="seconds")

    with Store(db_path) as store:
        ingest(DEMO, store, with_git=False)
        assert queries.claim(store, "T008", "stale-agent", stale_at)["ok"]
        assert queries.claim(store, "T006", "fresh-agent", fresh_at)["ok"]

        res = queries.expire_claims(store, older_than_hours=4, now=now)
        assert res["ok"]
        assert res["released"] == 1
        assert [t["task"] for t in res["tasks"]] == ["001-todo-api/T008"]

        remaining = store.run(
            "MATCH (t:Task)-[:CLAIMED_BY]->(a:Agent) RETURN t.key AS key, a.name AS agent"
        )
        assert remaining == [{"key": "T006", "agent": "fresh-agent"}]


@pytest.mark.req("FR-005")
def test_cli_release_expired_hours_and_validation(tmp_path, capsys):
    db_path = tmp_path / "graph.rl"
    old_at = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat(timespec="seconds")
    with Store(db_path) as store:
        ingest(DEMO, store, with_git=False)
        assert queries.claim(store, "T008", "ghost-agent", old_at)["ok"]

    # Missing both task and --expired-hours returns exit 1 with hint
    code = cli.main(["--db", str(db_path), "release", "--json"])
    assert code == 1
    err = json.loads(capsys.readouterr().out)
    assert err["ok"] is False and "hint" in err

    # Negative hours returns exit 1 with hint
    code = cli.main(["--db", str(db_path), "release", "--expired-hours", "-1", "--json"])
    assert code == 1
    err = json.loads(capsys.readouterr().out)
    assert err["ok"] is False and "hint" in err

    # Valid --expired-hours releases the stale claim
    code = cli.main(["--db", str(db_path), "release", "--expired-hours", "24", "--json"])
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True and out["released"] == 1
