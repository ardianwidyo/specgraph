"""Parse GitHub Spec Kit artefacts: ``specs/<feature>/spec.md`` and ``tasks.md``.

Only the conventions of the Spec Kit templates are relied on:

* user stories:   ``### User Story 1 - Title (Priority: P1)``
* requirements:   ``- **FR-001**: System MUST ...``
* criteria:       ``- **SC-001**: ...``
* tasks:          ``- [ ] T012 [P] [US1] Create model in src/models/user.py``

Anything else in the files is ignored, so hand-edited specs still parse.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from specgraph.refs import CRIT_RE, PATH_RE, REQ_RE, STORY_RE, TASK_RE, find_refs

STORY_HEADING = re.compile(
    r"^#{2,4}\s+User Story\s+(?P<num>\d+)\s*[-–:]\s*(?P<title>.+?)(?:\s*\(Priority:\s*(?P<prio>P\d)\))?\s*$",
    re.IGNORECASE,
)
ITEM_LINE = re.compile(r"^\s*[-*]\s+\*\*(?P<id>(?:FR|SC)-\d{3})\*\*\s*:?\s*(?P<text>.+)$")
TASK_LINE = re.compile(r"^\s*[-*]\s+\[(?P<done>[ xX])\]\s+(?P<id>T\d{3})\b(?P<rest>.*)$")
PHASE_HEADING = re.compile(r"^#{2,3}\s+(?P<title>Phase\s+\d+.*)$", re.IGNORECASE)


@dataclass
class Story:
    id: str  # US1
    title: str
    priority: str | None


@dataclass
class Requirement:
    id: str  # FR-001
    text: str
    stories: list[str] = field(default_factory=list)  # explicit [US1] refs, if any


@dataclass
class Criterion:
    id: str  # SC-001
    text: str
    requirements: list[str] = field(default_factory=list)


@dataclass
class Task:
    id: str  # T012
    text: str
    done: bool
    parallel: bool
    story: str | None
    phase: str | None
    paths: list[str] = field(default_factory=list)
    requirements: list[str] = field(default_factory=list)  # FR refs in the description
    depends_on: list[str] = field(default_factory=list)  # "depends on T003" / "after T003"


@dataclass
class Feature:
    id: str  # directory name, e.g. 001-todo-api
    title: str
    path: str
    stories: list[Story] = field(default_factory=list)
    requirements: list[Requirement] = field(default_factory=list)
    criteria: list[Criterion] = field(default_factory=list)
    tasks: list[Task] = field(default_factory=list)


def parse_spec(text: str, feature: Feature) -> None:
    for line in text.splitlines():
        if m := STORY_HEADING.match(line):
            feature.stories.append(
                Story(id=f"US{m['num']}", title=m["title"].strip(), priority=m["prio"])
            )
            continue
        if m := ITEM_LINE.match(line):
            item_id, body = m["id"], m["text"].strip()
            if item_id.startswith("FR"):
                stories = [s.group("id") for s in STORY_RE.finditer(body)]
                feature.requirements.append(Requirement(id=item_id, text=body, stories=stories))
            else:
                reqs = [i for _, i in find_refs(body, REQ_RE)]
                feature.criteria.append(Criterion(id=item_id, text=body, requirements=reqs))
        elif line.lstrip().startswith("# Feature Specification:"):
            feature.title = line.split(":", 1)[1].strip()


DEPENDS_RE = re.compile(r"(?:depends on|after|requires)\s+((?:T\d{3}(?:\s*,\s*|\s+and\s+)?)+)", re.IGNORECASE)


def parse_tasks(text: str, feature: Feature) -> None:
    phase: str | None = None
    for line in text.splitlines():
        if m := PHASE_HEADING.match(line):
            phase = m["title"].strip()
            continue
        m = TASK_LINE.match(line)
        if not m:
            continue
        rest = m["rest"].strip()
        story = None
        if s := STORY_RE.search(rest):
            story = s.group("id")
        depends: list[str] = []
        for d in DEPENDS_RE.finditer(rest):
            depends += [t for _, t in find_refs(d.group(1), TASK_RE)]
        desc = re.sub(r"^\s*(\[[^\]]+\]\s*)+", "", rest).strip()
        feature.tasks.append(
            Task(
                id=m["id"],
                text=desc,
                done=m["done"].lower() == "x",
                parallel="[P]" in rest,
                story=story,
                phase=phase,
                paths=list(dict.fromkeys(PATH_RE.findall(rest))),
                requirements=[i for _, i in find_refs(rest, REQ_RE)],
                depends_on=depends,
            )
        )


def parse_feature(feature_dir: Path) -> Feature:
    feature = Feature(id=feature_dir.name, title=feature_dir.name, path=str(feature_dir))
    spec = feature_dir / "spec.md"
    tasks = feature_dir / "tasks.md"
    if spec.exists():
        parse_spec(spec.read_text(encoding="utf-8"), feature)
    if tasks.exists():
        parse_tasks(tasks.read_text(encoding="utf-8"), feature)
    return feature


def discover_features(root: Path) -> list[Feature]:
    """Every ``specs/<feature>/`` directory that holds a spec.md or tasks.md."""
    specs = root / "specs"
    if not specs.is_dir():
        return []
    return [
        parse_feature(d)
        for d in sorted(specs.iterdir())
        if d.is_dir() and ((d / "spec.md").exists() or (d / "tasks.md").exists())
    ]


# Re-exported for callers that only need the criterion regex.
__all__ = ["CRIT_RE", "Criterion", "Feature", "Requirement", "Story", "Task", "discover_features"]
