"""Read commit history with plain ``git log`` (no extra dependency)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from specgraph.refs import REQ_RE, TASK_RE, find_refs

SEP = "\x1f"
REC = "\x1e"


@dataclass
class Commit:
    sha: str
    author: str
    date: str
    message: str
    files: list[str] = field(default_factory=list)
    task_refs: list[tuple[str | None, str]] = field(default_factory=list)
    req_refs: list[tuple[str | None, str]] = field(default_factory=list)


def read_commits(root: Path, limit: int = 500) -> list[Commit]:
    """Return the last ``limit`` commits, or ``[]`` when ``root`` is not a git repo."""
    fmt = f"{REC}%H{SEP}%an{SEP}%aI{SEP}%B{SEP}"
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "log", f"-n{limit}", f"--pretty=format:{fmt}", "--name-only"],
            capture_output=True, text=True, check=True,
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    commits: list[Commit] = []
    for rec in out.split(REC):
        if not rec.strip():
            continue
        sha, author, date, message, files = (rec.split(SEP) + [""] * 5)[:5]
        commits.append(
            Commit(
                sha=sha.strip(),
                author=author,
                date=date,
                message=message.strip(),
                files=[f.strip() for f in files.splitlines() if f.strip()],
                task_refs=find_refs(message, TASK_RE),
                req_refs=find_refs(message, REQ_RE),
            )
        )
    return commits
