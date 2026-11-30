"""Extract files, functions, calls and spec references from source code.

Python files get a full AST pass (functions, methods, call names, test markers).
Other languages are stored as File nodes with the spec refs found in their text,
which is enough for traceability; adding a tree-sitter pass is a listed task.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

from specgraph.refs import REQ_RE, TASK_RE, find_refs

SOURCE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt", ".sql"}
SKIP_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".specgraph", ".specify",
    "dist", "build", ".mypy_cache", ".pytest_cache", ".ruff_cache", "specs",
}


@dataclass
class Function:
    id: str  # path::Qualified.name
    name: str  # short name, used to resolve calls
    qualname: str
    file: str
    line: int
    end_line: int
    is_test: bool
    calls: list[str] = field(default_factory=list)  # short names called
    req_refs: list[tuple[str | None, str]] = field(default_factory=list)
    task_refs: list[tuple[str | None, str]] = field(default_factory=list)


@dataclass
class SourceFile:
    path: str  # relative, posix
    language: str
    is_test: bool
    functions: list[Function] = field(default_factory=list)
    req_refs: list[tuple[str | None, str]] = field(default_factory=list)
    task_refs: list[tuple[str | None, str]] = field(default_factory=list)


def is_test_path(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return (
        rel.startswith("tests/")
        or "/tests/" in rel
        or name.startswith("test_")
        or name.endswith(("_test.py", ".test.ts", ".spec.ts", ".test.js", "_test.go"))
    )


def _marker_reqs(node: ast.AST) -> list[tuple[str | None, str]]:
    """``@pytest.mark.req("FR-001")`` / ``@pytest.mark.req("001-x/FR-001", "FR-002")``."""
    refs: list[tuple[str | None, str]] = []
    for dec in getattr(node, "decorator_list", []):
        if isinstance(dec, ast.Call) and getattr(dec.func, "attr", None) == "req":
            for arg in dec.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    refs += find_refs(arg.value, REQ_RE)
    return refs


def _call_names(node: ast.AST) -> list[str]:
    names: list[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            f = sub.func
            name = f.id if isinstance(f, ast.Name) else getattr(f, "attr", None)
            if name and name not in names:
                names.append(name)
    return names


def _parse_python(rel: str, text: str, file_is_test: bool) -> list[Function]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    lines = text.splitlines()
    out: list[Function] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                visit(child, f"{prefix}{child.name}.")
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = f"{prefix}{child.name}"
                end = getattr(child, "end_lineno", child.lineno) or child.lineno
                # Decorators sit above the def line; include them in the scanned body.
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                body = "\n".join(lines[start - 1 : end])
                is_test = file_is_test and child.name.startswith("test")
                out.append(
                    Function(
                        id=f"{rel}::{qual}",
                        name=child.name,
                        qualname=qual,
                        file=rel,
                        line=child.lineno,
                        end_line=end,
                        is_test=is_test,
                        calls=_call_names(child),
                        req_refs=list(dict.fromkeys(find_refs(body, REQ_RE) + _marker_reqs(child))),
                        task_refs=find_refs(body, TASK_RE),
                    )
                )
                visit(child, f"{qual}.")

    visit(tree, "")
    return out


def scan_code(root: Path, exclude: list[str] | None = None) -> list[SourceFile]:
    """Scan ``root`` for source files. ``exclude`` holds path prefixes such as ``examples``."""
    prefixes = [e.strip("/") + "/" for e in (exclude or [])]
    files: list[SourceFile] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in SOURCE_SUFFIXES:
            continue
        rel_parts = path.relative_to(root).parts
        if any(p in SKIP_DIRS or p.startswith(".") for p in rel_parts[:-1]):
            continue
        rel = "/".join(rel_parts)
        if any(rel.startswith(px) for px in prefixes):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        test = is_test_path(rel)
        sf = SourceFile(
            path=rel,
            language=path.suffix.lstrip("."),
            is_test=test,
            req_refs=find_refs(text, REQ_RE),
            task_refs=find_refs(text, TASK_RE),
        )
        if path.suffix == ".py":
            sf.functions = _parse_python(rel, text, test)
        files.append(sf)
    return files
