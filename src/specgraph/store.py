"""The only module that talks to Relate. Everything else passes Cypher + params."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import relate

DEFAULT_DB = ".specgraph/graph.rl"

SCHEMA = [
    "CREATE CONSTRAINT feature_id IF NOT EXISTS FOR (n:Feature) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT story_id IF NOT EXISTS FOR (n:Story) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT req_id IF NOT EXISTS FOR (n:Requirement) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT crit_id IF NOT EXISTS FOR (n:Criterion) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT task_id IF NOT EXISTS FOR (n:Task) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT file_path IF NOT EXISTS FOR (n:File) REQUIRE n.path IS UNIQUE",
    "CREATE CONSTRAINT fn_id IF NOT EXISTS FOR (n:Function) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT commit_sha IF NOT EXISTS FOR (n:Commit) REQUIRE n.sha IS UNIQUE",
    "CREATE CONSTRAINT agent_name IF NOT EXISTS FOR (n:Agent) REQUIRE n.name IS UNIQUE",
    "CREATE INDEX fn_name IF NOT EXISTS FOR (n:Function) ON (n.name)",
    "CREATE INDEX req_key IF NOT EXISTS FOR (n:Requirement) ON (n.key)",
    "CREATE INDEX task_key IF NOT EXISTS FOR (n:Task) ON (n.key)",
    # Keyword search over the spec without any LLM or API key.
    "CREATE FULLTEXT INDEX spec_text IF NOT EXISTS FOR (n:Requirement|Task|Story|Criterion) ON EACH [n.text, n.title]",
]


class GraphBusy(RuntimeError):
    def __init__(self, path: str):
        super().__init__(f"graph {path} is locked by another process; retry in a moment")


class Store:
    def __init__(self, path: str | Path = DEFAULT_DB, read_only: bool = False):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = self._connect_with_retry(read_only)
        if not read_only:
            self.ensure_schema()

    def _connect_with_retry(self, read_only: bool, timeout: float = 10.0):
        """A Relate file has one writer at a time. When several agents run specgraph at
        once, wait for the lock instead of failing, then report a clear error."""
        deadline = time.monotonic() + timeout
        delay = 0.05
        while True:
            try:
                return relate.connect(self.path, read_only=read_only)
            except relate.OperationalError as exc:
                if "locked" not in str(exc) or time.monotonic() > deadline:
                    raise GraphBusy(self.path) from exc
                time.sleep(delay)
                delay = min(delay * 2, 0.5)

    def ensure_schema(self) -> None:
        for stmt in SCHEMA:
            try:
                self.conn.execute(stmt)
            except Exception:
                if "FULLTEXT" not in stmt:
                    raise

    def run(self, cypher: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return [dict(row) for row in self.conn.execute(cypher, params or {})]

    @contextmanager
    def transaction(self) -> Iterator[Store]:
        """All-or-nothing writes. Lets several agents share one graph file safely."""
        self.conn.autocommit = False
        try:
            yield self
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            self.conn.autocommit = True

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
