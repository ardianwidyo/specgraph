"""Extract files, functions, calls and spec references from source code.

Python files get a full AST pass (functions, methods, call names, test markers).
TypeScript and JavaScript files (.ts, .tsx, .js, .jsx) use tree-sitter when the
optional ``specgraph[ts]`` extra is installed. Other languages are stored as File
nodes with the spec refs found in their text.
Implements FR-002.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from specgraph.refs import REQ_RE, TASK_RE, find_refs

SOURCE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt", ".sql"}
TS_JS_SUFFIXES = {".ts", ".tsx", ".js", ".jsx"}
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
        or name.endswith(
            (
                "_test.py",
                ".test.ts",
                ".spec.ts",
                ".test.tsx",
                ".spec.tsx",
                ".test.js",
                ".spec.js",
                ".test.jsx",
                ".spec.jsx",
                "_test.go",
            )
        )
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


_TS_FUNC_VALUE_TYPES = {"arrow_function", "function_expression", "generator_function"}
_TS_CLASS_TYPES = {"class_declaration", "abstract_class_declaration", "class"}
_TS_TEST_RUNNERS = {"test", "it"}


def _ts_language(suffix: str) -> Any | None:
    """Return a cached tree-sitter Language for JS/TS, or None if the optional extra is absent."""
    try:
        import tree_sitter
    except ImportError:
        return None
    try:
        if suffix in (".js", ".jsx"):
            import tree_sitter_javascript

            return tree_sitter.Language(tree_sitter_javascript.language())
        if suffix == ".ts":
            import tree_sitter_typescript

            return tree_sitter.Language(tree_sitter_typescript.language_typescript())
        if suffix == ".tsx":
            import tree_sitter_typescript

            return tree_sitter.Language(tree_sitter_typescript.language_tsx())
    except ImportError:
        return None
    return None


def _ts_node_text(node: Any, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _ts_call_names(node: Any, source: bytes) -> list[str]:
    names: list[str] = []
    stack = [node]
    while stack:
        cur = stack.pop()
        if cur.type == "call_expression":
            fn_node = cur.child_by_field_name("function")
            name: str | None = None
            if fn_node is not None:
                if fn_node.type == "identifier":
                    name = _ts_node_text(fn_node, source)
                elif fn_node.type == "member_expression":
                    prop = fn_node.child_by_field_name("property")
                    if prop is not None:
                        name = _ts_node_text(prop, source)
            if name and name not in names:
                names.append(name)
        for child in reversed(cur.children):
            stack.append(child)
    return names


def _leading_comment_start_line(lines: list[str], start_line: int) -> int:
    """Walk up contiguous comment lines (// or /* ... */) directly above ``start_line`` (1-based)."""
    idx = start_line - 2  # 0-based line immediately above
    in_block = False
    while idx >= 0:
        stripped = lines[idx].strip()
        if in_block:
            if "/*" in stripped:
                in_block = False
            idx -= 1
            continue
        if stripped.startswith("//"):
            idx -= 1
        elif stripped.endswith("*/"):
            if "/*" not in stripped:
                in_block = True
            idx -= 1
        else:
            break
    return idx + 2


def _slug_test_name(raw: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", raw.strip("'\"`")).strip("_").lower()
    if not slug:
        return "test_case"
    return slug if slug.startswith("test") else f"test_{slug}"


def _parse_ts_js(rel: str, text: str, suffix: str, file_is_test: bool) -> list[Function]:
    """Parse TypeScript/JavaScript functions, methods, calls, and refs via tree-sitter. Implements FR-002."""
    lang = _ts_language(suffix)
    if lang is None:
        return []
    import tree_sitter

    source = text.encode("utf-8")
    tree = tree_sitter.Parser(lang).parse(source)
    lines = text.splitlines()
    out: list[Function] = []
    seen_ids: set[str] = set()

    def add_fn(name: str, qual: str, node: Any, ref_start_line: int, is_test: bool) -> None:
        fn_id = f"{rel}::{qual}"
        if fn_id in seen_ids:
            return
        seen_ids.add(fn_id)
        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1
        scan_start = _leading_comment_start_line(lines, ref_start_line)
        body = "\n".join(lines[scan_start - 1 : end_line])
        out.append(
            Function(
                id=fn_id,
                name=name,
                qualname=qual,
                file=rel,
                line=start_line,
                end_line=end_line,
                is_test=is_test,
                calls=_ts_call_names(node, source),
                req_refs=list(dict.fromkeys(find_refs(body, REQ_RE))),
                task_refs=find_refs(body, TASK_RE),
            )
        )

    def enclosing_start_line(node: Any) -> int:
        cur = node
        while cur.parent is not None and cur.parent.type in (
            "export_statement",
            "lexical_declaration",
            "variable_declaration",
        ):
            cur = cur.parent
        return cur.start_point[0] + 1

    def visit(node: Any, prefix: str) -> None:
        for child in node.children:
            ctype = child.type
            if ctype in _TS_CLASS_TYPES:
                name_node = child.child_by_field_name("name")
                cls_name = _ts_node_text(name_node, source) if name_node else ""
                next_prefix = f"{prefix}{cls_name}." if cls_name else prefix
                visit(child, next_prefix)
            elif ctype in ("function_declaration", "generator_function_declaration"):
                name_node = child.child_by_field_name("name")
                if name_node is not None:
                    name = _ts_node_text(name_node, source)
                    qual = f"{prefix}{name}"
                    add_fn(
                        name,
                        qual,
                        child,
                        enclosing_start_line(child),
                        file_is_test and name.startswith("test"),
                    )
                    visit(child, f"{qual}.")
            elif ctype == "method_definition":
                name_node = child.child_by_field_name("name")
                if name_node is not None:
                    name = _ts_node_text(name_node, source)
                    qual = f"{prefix}{name}"
                    add_fn(
                        name,
                        qual,
                        child,
                        child.start_point[0] + 1,
                        file_is_test and name.startswith("test"),
                    )
                    visit(child, f"{qual}.")
            elif ctype == "variable_declarator":
                name_node = child.child_by_field_name("name")
                val_node = child.child_by_field_name("value")
                if name_node is not None and val_node is not None and val_node.type in _TS_FUNC_VALUE_TYPES:
                    name = _ts_node_text(name_node, source)
                    qual = f"{prefix}{name}"
                    add_fn(
                        name,
                        qual,
                        val_node,
                        enclosing_start_line(child),
                        file_is_test and name.startswith("test"),
                    )
                    visit(val_node, f"{qual}.")
                else:
                    visit(child, prefix)
            elif file_is_test and ctype == "call_expression":
                fn_node = child.child_by_field_name("function")
                runner = _ts_node_text(fn_node, source) if fn_node and fn_node.type == "identifier" else None
                args = child.child_by_field_name("arguments")
                if runner in _TS_TEST_RUNNERS and args is not None:
                    named = [a for a in args.children if a.is_named]
                    if len(named) >= 2 and named[0].type in ("string", "template_string") and named[1].type in _TS_FUNC_VALUE_TYPES:
                        tname = _slug_test_name(_ts_node_text(named[0], source))
                        qual = f"{prefix}{tname}"
                        add_fn(tname, qual, child, child.start_point[0] + 1, True)
                        continue
                visit(child, prefix)
            else:
                visit(child, prefix)

    visit(tree.root_node, "")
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
        elif path.suffix in TS_JS_SUFFIXES:
            sf.functions = _parse_ts_js(rel, text, path.suffix, test)
        files.append(sf)
    return files
