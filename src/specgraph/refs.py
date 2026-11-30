"""Regexes for the IDs Spec Kit uses, shared by every parser.

Spec Kit numbers things per feature: every feature has its own FR-001, so the
graph stores requirements as ``<feature>/FR-001`` (for example
``001-todo-api/FR-001``). Code and tests usually write the short form
``FR-001``; :func:`specgraph.ingest` resolves short refs to the feature that
owns them.
"""

import re

# FR-001, SC-002, US1, T003 — optionally prefixed by a feature id: 001-todo-api/FR-001
FEATURE_PREFIX = r"(?:(?P<feature>\d{3}[-\w]*)/)?"
REQ_RE = re.compile(FEATURE_PREFIX + r"\b(?P<id>FR-\d{3})\b")
CRIT_RE = re.compile(FEATURE_PREFIX + r"\b(?P<id>SC-\d{3})\b")
TASK_RE = re.compile(FEATURE_PREFIX + r"\b(?P<id>T\d{3})\b")
STORY_RE = re.compile(r"\[(?P<id>US\d+)\]")

# Paths mentioned in task descriptions: src/foo/bar.py, tests/test_x.py, app/main.ts ...
PATH_RE = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)+[\w.-]+\.(?:py|ts|tsx|js|jsx|go|rs|java|kt|sql|md))")


def find_refs(text: str, pattern: re.Pattern) -> list[tuple[str | None, str]]:
    """Return ``(feature_or_None, id)`` pairs found in ``text``, de-duplicated, in order."""
    seen: list[tuple[str | None, str]] = []
    for m in pattern.finditer(text or ""):
        pair = (m.group("feature"), m.group("id"))
        if pair not in seen:
            seen.append(pair)
    return seen
