"""``specgraph check`` is the CI gate: its exit code must follow the thresholds (FR-010)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from specgraph.cli import main

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "todo-api"
# The demo's first feature is 4/5 implemented and 2/5 verified.
FEATURE = "001-todo-api"


@pytest.fixture(scope="module")
def db(tmp_path_factory: pytest.TempPathFactory) -> str:
    path = str(tmp_path_factory.mktemp("check") / "graph.rl")
    assert main(["--db", path, "ingest", str(DEMO), "--no-git"]) == 0
    return path


def _check_args(db: str, implemented: int, verified: int) -> list[str]:
    return ["--db", db, "check", "--feature", FEATURE,
            "--min-implemented", str(implemented), "--min-verified", str(verified)]


@pytest.mark.req("FR-010")
def test_check_passes_when_coverage_equals_the_thresholds(db: str, capsys: pytest.CaptureFixture):
    capsys.readouterr()

    code = main([*_check_args(db, 80, 40), "--json"])

    result = json.loads(capsys.readouterr().out)
    assert code == 0
    assert result["ok"] is True and result["failed"] == []


@pytest.mark.req("FR-010")
@pytest.mark.parametrize(("implemented", "verified"), [(81, 40), (80, 41)])
def test_check_fails_when_either_coverage_is_below_its_threshold(
    db: str, capsys: pytest.CaptureFixture, implemented: int, verified: int
):
    capsys.readouterr()

    code = main([*_check_args(db, implemented, verified), "--json"])

    result = json.loads(capsys.readouterr().out)
    assert code == 1
    assert result["ok"] is False and result["failed"] == [FEATURE]


@pytest.mark.req("FR-010")
@pytest.mark.parametrize(("implemented", "code"), [(80, 0), (81, 1)])
def test_check_exit_code_survives_a_non_utf8_console(db: str, implemented: int, code: int):
    """Windows pipes default to cp1252, which cannot encode the status marks."""
    env = os.environ | {"PYTHONIOENCODING": "cp1252", "PYTHONPATH": str(ROOT / "src")}

    run = subprocess.run(
        [sys.executable, "-m", "specgraph.cli", *_check_args(db, implemented, 40)],
        env=env, capture_output=True,
    )

    assert run.returncode == code
    assert b"Traceback" not in run.stderr
    assert "threshold" in run.stdout.decode("utf-8")
