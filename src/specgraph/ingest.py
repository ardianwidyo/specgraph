"""Build the traceability graph from a repository.

Graph model (see specs/001-specgraph-core/data-model.md)::

    (Feature)<-[:IN_FEATURE]-(Story|Requirement|Criterion|Task)
    (Requirement)-[:PART_OF]->(Story)          (Criterion)-[:MEASURES]->(Requirement)
    (Task)-[:FOR_STORY]->(Story)               (Task)-[:IMPLEMENTS]->(Requirement)
    (Task)-[:TOUCHES]->(File)                  (Task)-[:DEPENDS_ON]->(Task)
    (Function)-[:DEFINED_IN]->(File)           (Function)-[:CALLS]->(Function)
    (Function|File)-[:IMPLEMENTS]->(Requirement)
    (Function {is_test})-[:VERIFIES]->(Requirement)
    (Commit)-[:CHANGED]->(File)  (Commit)-[:COMPLETES]->(Task)  (Commit)-[:REFERENCES]->(Requirement)
    (Task)-[:CLAIMED_BY {at}]->(Agent)         -- written by agents, kept across re-ingests

Ingest is a full rebuild inside one transaction, so it is idempotent and a
half-finished ingest never leaves a broken graph for agents that are reading.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from specgraph.parsers.code import SourceFile, scan_code
from specgraph.parsers.git import Commit, read_commits
from specgraph.parsers.speckit import Feature, discover_features
from specgraph.store import Store


@dataclass
class IngestReport:
    features: int = 0
    requirements: int = 0
    tasks: int = 0
    files: int = 0
    functions: int = 0
    commits: int = 0
    links: int = 0
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return self.__dict__


class Resolver:
    """Map short refs (``FR-001``) to graph ids (``001-todo-api/FR-001``)."""

    def __init__(self, features: list[Feature], report: IngestReport):
        self.by_key: dict[str, dict[str, list[str]]] = {"FR": defaultdict(list), "T": defaultdict(list)}
        self.file_features: dict[str, list[str]] = defaultdict(list)
        self.features = [f.id for f in features]
        for f in features:
            for r in f.requirements:
                self.by_key["FR"][r.id].append(f.id)
            for t in f.tasks:
                self.by_key["T"][t.id].append(f.id)
                for p in t.paths:
                    if f.id not in self.file_features[p]:
                        self.file_features[p].append(f.id)
        self.report = report

    def resolve(self, feature: str | None, key: str, where: str,
                prefer: list[str] | None = None) -> str | None:
        kind = "FR" if key.startswith("FR") else "T"
        owners = self.by_key[kind].get(key, [])
        if not feature and len(owners) > 1 and prefer:
            hinted = [o for o in owners if o in prefer]
            if len(hinted) == 1:
                return f"{hinted[0]}/{key}"
        if not feature and len(owners) > 1:
            # Prefer the feature whose tasks planned this file.
            path = where.split("::", 1)[0]
            planned = [o for o in owners if o in self.file_features.get(path, [])]
            if len(planned) == 1:
                return f"{planned[0]}/{key}"
        if feature:
            match = [o for o in owners if o == feature or o.startswith(feature)]
            if match:
                return f"{match[0]}/{key}"
            if any(f == feature or f.startswith(feature) for f in self.features):
                self.report.warnings.append(f"{where}: {feature}/{key} not found in that spec")
            # A prefix naming no feature of this repo is an example id in a string: ignore.
            return None
        if not owners:
            self.report.warnings.append(f"{where}: {key} not found in any spec")
            return None
        if len(owners) > 1:
            self.report.warnings.append(
                f"{where}: {key} is ambiguous ({', '.join(owners)}); linked to {owners[-1]}. "
                f"Write it as {owners[-1]}/{key} to be explicit."
            )
        return f"{owners[-1]}/{key}"  # latest feature wins


def _claims(store: Store) -> list[dict]:
    return store.run(
        "MATCH (t:Task)-[c:CLAIMED_BY]->(a:Agent) RETURN t.id AS task, a.name AS agent, c.at AS at"
    )


def ingest(root: Path, store: Store, with_git: bool = True,
           exclude: list[str] | None = None) -> IngestReport:
    root = root.resolve()
    report = IngestReport()
    features = discover_features(root)
    files = scan_code(root, exclude)
    commits = read_commits(root) if with_git else []
    res = Resolver(features, report)

    with store.transaction():
        claims = _claims(store)
        store.run("MATCH (n) WHERE NOT n:Agent DETACH DELETE n")
        _write_specs(store, features, report, root)
        _write_code(store, files, res, report)
        _write_commits(store, commits, res, report)
        for c in claims:
            store.run(
                "MATCH (t:Task {id:$task}) MERGE (a:Agent {name:$agent}) "
                "MERGE (t)-[r:CLAIMED_BY]->(a) SET r.at = $at",
                c,
            )
    report.links = store.run("MATCH ()-[r]->() RETURN count(r) AS n")[0]["n"]
    return report


def _write_specs(store: Store, features: list[Feature], report: IngestReport, root: Path) -> None:
    for f in features:
        report.features += 1
        store.run(
            "CREATE (:Feature {id:$id, title:$title, path:$path})",
            {"id": f.id, "title": f.title, "path": f.path},
        )
        fid = f.id
        store.run(
            "MATCH (f:Feature {id:$fid}) UNWIND $rows AS row "
            "CREATE (s:Story {id:$fid + '/' + row.id, key:row.id, title:row.title, "
            "text:row.title, priority:row.priority, feature:$fid})-[:IN_FEATURE]->(f)",
            {"fid": fid, "rows": [s.__dict__ for s in f.stories]},
        )
        store.run(
            "MATCH (f:Feature {id:$fid}) UNWIND $rows AS row "
            "CREATE (r:Requirement {id:$fid + '/' + row.id, key:row.id, text:row.text, feature:$fid})"
            "-[:IN_FEATURE]->(f) "
            "WITH r, row UNWIND row.stories AS sk "
            "MATCH (s:Story {id:$fid + '/' + sk}) CREATE (r)-[:PART_OF]->(s)",
            {"fid": fid, "rows": [r.__dict__ for r in f.requirements]},
        )
        store.run(
            "MATCH (f:Feature {id:$fid}) UNWIND $rows AS row "
            "CREATE (c:Criterion {id:$fid + '/' + row.id, key:row.id, text:row.text, feature:$fid})"
            "-[:IN_FEATURE]->(f) "
            "WITH c, row UNWIND row.requirements AS rk "
            "MATCH (r:Requirement {id:$fid + '/' + rk}) CREATE (c)-[:MEASURES]->(r)",
            {"fid": fid, "rows": [c.__dict__ for c in f.criteria]},
        )
        rows = [
            t.__dict__ | {"path_rows": [{"p": p, "exists": (root / p).exists()} for p in t.paths]}
            for t in f.tasks
        ]
        store.run(
            "MATCH (f:Feature {id:$fid}) UNWIND $rows AS row "
            "CREATE (t:Task {id:$fid + '/' + row.id, key:row.id, text:row.text, done:row.done, "
            "parallel:row.parallel, phase:row.phase, story:row.story, feature:$fid})-[:IN_FEATURE]->(f)",
            {"fid": fid, "rows": rows},
        )
        store.run(
            "UNWIND $rows AS row WITH row WHERE row.story IS NOT NULL "
            "MATCH (t:Task {id:$fid + '/' + row.id}), (s:Story {id:$fid + '/' + row.story}) "
            "CREATE (t)-[:FOR_STORY]->(s)",
            {"fid": fid, "rows": rows},
        )
        store.run(
            "UNWIND $rows AS row UNWIND row.requirements AS rk "
            "MATCH (t:Task {id:$fid + '/' + row.id}), (r:Requirement {id:$fid + '/' + rk}) "
            "MERGE (t)-[:IMPLEMENTS]->(r)",
            {"fid": fid, "rows": rows},
        )
        store.run(
            "UNWIND $rows AS row UNWIND row.depends_on AS dk "
            "MATCH (t:Task {id:$fid + '/' + row.id}), (d:Task {id:$fid + '/' + dk}) "
            "MERGE (t)-[:DEPENDS_ON]->(d)",
            {"fid": fid, "rows": rows},
        )
        # Paths named in tasks become File nodes even before the file exists:
        # a planned-but-missing file is itself a useful gap signal.
        store.run(
            "UNWIND $rows AS row UNWIND row.path_rows AS pr "
            "MERGE (file:File {path:pr.p}) ON CREATE SET file.exists = pr.exists "
            "WITH row, file MATCH (t:Task {id:$fid + '/' + row.id}) MERGE (t)-[:TOUCHES]->(file)",
            {"fid": fid, "rows": rows},
        )
        report.requirements += len(f.requirements)
        report.tasks += len(f.tasks)


def _write_code(store: Store, files: list[SourceFile], res: Resolver, report: IngestReport) -> None:
    report.files = len(files)
    store.run(
        "UNWIND $rows AS row MERGE (f:File {path:row.path}) "
        "SET f.language = row.language, f.is_test = row.is_test, f.exists = true",
        {"rows": [{"path": f.path, "language": f.language, "is_test": f.is_test} for f in files]},
    )
    fn_rows, impl_rows, verify_rows, file_impl_rows = [], [], [], []
    by_name: dict[str, list[str]] = defaultdict(list)
    for sf in files:
        for fn in sf.functions:
            fn_rows.append(
                {k: getattr(fn, k) for k in ("id", "name", "qualname", "file", "line", "end_line", "is_test")}
                | {"in_test_file": sf.is_test}
            )
            if not fn.is_test:
                by_name[fn.name].append(fn.id)
            for feat, key in fn.req_refs:
                rid = res.resolve(feat, key, fn.id)
                if rid:
                    (verify_rows if fn.is_test else impl_rows).append({"fn": fn.id, "req": rid})
        if sf.language != "py":
            for feat, key in sf.req_refs:
                rid = res.resolve(feat, key, sf.path)
                if rid:
                    file_impl_rows.append({"path": sf.path, "req": rid})
    report.functions = len(fn_rows)
    store.run(
        "UNWIND $rows AS row MATCH (file:File {path:row.file}) "
        "CREATE (fn:Function {id:row.id, name:row.name, qualname:row.qualname, file:row.file, "
        "line:row.line, end_line:row.end_line, is_test:row.is_test, in_test_file:row.in_test_file})-[:DEFINED_IN]->(file)",
        {"rows": fn_rows},
    )
    # Calls are resolved by short name to functions defined in this repo only.
    call_rows = [
        {"src": fn.id, "dst": target}
        for sf in files
        for fn in sf.functions
        for name in fn.calls
        for target in by_name.get(name, [])
        if target != fn.id
    ]
    store.run(
        "UNWIND $rows AS row MATCH (a:Function {id:row.src}), (b:Function {id:row.dst}) "
        "MERGE (a)-[:CALLS]->(b)",
        {"rows": call_rows},
    )
    store.run(
        "UNWIND $rows AS row MATCH (fn:Function {id:row.fn}), (r:Requirement {id:row.req}) "
        "MERGE (fn)-[:IMPLEMENTS]->(r)",
        {"rows": impl_rows},
    )
    store.run(
        "UNWIND $rows AS row MATCH (fn:Function {id:row.fn}), (r:Requirement {id:row.req}) "
        "MERGE (fn)-[:VERIFIES]->(r)",
        {"rows": verify_rows},
    )
    store.run(
        "UNWIND $rows AS row MATCH (f:File {path:row.path}), (r:Requirement {id:row.req}) "
        "MERGE (f)-[:IMPLEMENTS]->(r)",
        {"rows": file_impl_rows},
    )


def _write_commits(store: Store, commits: list[Commit], res: Resolver, report: IngestReport) -> None:
    report.commits = len(commits)
    rows = []
    for c in commits:
        where = f"commit {c.sha[:7]}"
        # Hint: features planning the changed files, then the features of tasks named in the message.
        prefer = sorted({f for p in c.files for f in res.file_features.get(p, [])})
        tasks = [t for feat, key in c.task_refs if (t := res.resolve(feat, key, where, prefer))]
        task_feats = sorted({t.split("/", 1)[0] for t in tasks})
        reqs = [r for feat, key in c.req_refs
                if (r := res.resolve(feat, key, where, task_feats or prefer))]
        rows.append({
            "sha": c.sha, "author": c.author, "date": c.date, "files": c.files,
            "tasks": tasks, "reqs": reqs,
            "subject": c.message.splitlines()[0] if c.message else "",
        })
    store.run(
        "UNWIND $rows AS row CREATE (c:Commit {sha:row.sha, author:row.author, date:row.date, "
        "subject:row.subject}) "
        "WITH c, row UNWIND row.files AS p MATCH (f:File {path:p}) MERGE (c)-[:CHANGED]->(f)",
        {"rows": rows},
    )
    store.run(
        "UNWIND $rows AS row UNWIND row.tasks AS tid MATCH (c:Commit {sha:row.sha}), (t:Task {id:tid}) "
        "MERGE (c)-[:COMPLETES]->(t)",
        {"rows": rows},
    )
    store.run(
        "UNWIND $rows AS row UNWIND row.reqs AS rid MATCH (c:Commit {sha:row.sha}), (r:Requirement {id:rid}) "
        "MERGE (c)-[:REFERENCES]->(r)",
        {"rows": rows},
    )
