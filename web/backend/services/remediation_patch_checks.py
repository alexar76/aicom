"""Mistakes in a rewrite that parse, import and match no rule, and fail on the first call.

2026-11-17: a fix branch used `urlsplit(url).params`. Only `urlparse` returns that field, so every request to an
ordinary address would have raised; the patch passed the syntax check, the name check and MOMUS's rule. The code is
not run here (it was written by a model, next to the service's keys): standard-library names are looked up on the
real modules instead, which needs none of it.

`unproven_claim` is about the answer that is not a patch: "the code is already right".

`dropped_call_parts` is about the other direction: what the patch lost. 2026-12-26: asked to pin an address, one model
passed the helper the hub's base URL, so every search went to `/`, and another renamed a header the hub reads. Both
patches were safe, and both broke the call they were meant to protect.
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import re
import sys
import urllib.parse
from typing import Any

#: Importing these does something visible, or needs a display.
_NOT_IMPORTED = {"antigravity", "this", "idlelib", "tkinter", "turtle", "turtledemo", "__main__", "test", "lib2to3"}

#: Functions whose result has a fixed set of fields that is easy to mix up.
_RESULT_TYPES: dict[Any, type] = {
    urllib.parse.urlsplit: urllib.parse.SplitResult,
    urllib.parse.urlparse: urllib.parse.ParseResult,
    urllib.parse.urldefrag: urllib.parse.DefragResult,
}
_TUPLE_LENGTHS: dict[Any, int] = {urllib.parse.urlunsplit: 5, urllib.parse.urlunparse: 6}


def _module(name: str) -> Any:
    top = name.split(".")[0]
    if top not in sys.stdlib_module_names or top in _NOT_IMPORTED:
        return None
    try:
        return importlib.import_module(name)
    except Exception:  # noqa: BLE001 - a module this platform lacks says nothing about the patch
        return None


def _has(module: Any, attr: str) -> bool:
    if hasattr(module, attr):
        return True
    try:
        return importlib.util.find_spec(f"{module.__name__}.{attr}") is not None
    except (ImportError, ValueError, AttributeError):
        return False


def _own_nodes(scope: ast.AST):
    """Nodes of one function, without the functions defined inside it."""
    todo = list(ast.iter_child_nodes(scope))
    while todo:
        node = todo.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            todo.extend(ast.iter_child_nodes(node))


def _mistakes(source: str) -> dict[str, int]:
    """{what is wrong: first line} for one Python file."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return {}     # first_syntax_error says it better
    found: dict[str, int] = {}
    modules: dict[str, Any] = {}
    objects: dict[str, Any] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                module = _module(a.name if a.asname else a.name.split(".")[0])
                if module is not None:
                    modules[a.asname or a.name.split(".")[0]] = module
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            module = _module(node.module)
            if module is None:
                continue
            for a in node.names:
                if a.name == "*":
                    continue
                if not _has(module, a.name):
                    found.setdefault(f"'{node.module}' has no '{a.name}'", node.lineno)
                elif hasattr(module, a.name):
                    objects[a.asname or a.name] = getattr(module, a.name)
    # A name the file also binds itself is not reliably the module any more.
    rebound = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
    rebound |= {a.arg for a in ast.walk(tree) if isinstance(a, ast.arg)}
    rebound |= {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}

    def called(func: ast.AST) -> Any:
        if isinstance(func, ast.Name) and func.id not in rebound:
            return objects.get(func.id)
        parts: list[str] = []
        while isinstance(func, ast.Attribute):
            parts.append(func.attr)
            func = func.value
        if not isinstance(func, ast.Name) or func.id in rebound:
            return None
        value = modules.get(func.id, objects.get(func.id))
        for part in reversed(parts):
            value = getattr(value, part, None)
        return value

    def lookup(table: dict[Any, Any], func: ast.AST) -> Any:
        value = called(func)
        return table.get(value) if callable(value) and getattr(value, "__hash__", None) else None

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id not in rebound:
            module = modules.get(node.value.id)
            if module is not None and not _has(module, node.attr):
                found.setdefault(f"'{module.__name__}' has no '{node.attr}'", node.lineno)
        elif isinstance(node, ast.Call) and len(node.args) == 1 and isinstance(node.args[0], ast.Tuple) \
                and not any(isinstance(e, ast.Starred) for e in node.args[0].elts):
            want, got = lookup(_TUPLE_LENGTHS, node.func), len(node.args[0].elts)
            if want and got != want:
                found.setdefault(f"{called(node.func).__name__}() takes {want} parts, not {got}", node.lineno)

    scopes = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))] + [tree]
    for scope in scopes:
        nodes = list(_own_nodes(scope))
        kinds: dict[str, set[Any]] = {}
        stores: dict[str, int] = {}
        for n in nodes:
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                stores[n.id] = stores.get(n.id, 0) + 1
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) \
                    and isinstance(n.value, ast.Call):
                kinds.setdefault(n.targets[0].id, set()).add(lookup(_RESULT_TYPES, n.value.func))
        for n in nodes:
            if not isinstance(n, ast.Attribute):
                continue
            kind = None
            if isinstance(n.value, ast.Call):
                kind = lookup(_RESULT_TYPES, n.value.func)
            elif isinstance(n.value, ast.Name) and stores.get(n.value.id) == 1 and len(kinds.get(n.value.id, ())) == 1:
                (kind,) = kinds[n.value.id]
            if kind is not None and not hasattr(kind, n.attr):
                found.setdefault(f"{kind.__name__} has no '{n.attr}'", n.lineno)
    return found


def new_stdlib_mistakes(before: dict[str, str], rewrites: dict[str, str]) -> str:
    """Standard-library names the rewrite uses that do not exist, all of them. "" when it adds none."""
    out: list[str] = []
    for rel, new in rewrites.items():
        if not rel.endswith(".py"):
            continue
        old = _mistakes(before.get(rel, ""))
        out += [f"{rel}:{line}: {what}" for what, line in sorted(_mistakes(new).items(), key=lambda kv: kv[1])
                if what not in old]
    return "; ".join(out[:5])


#: The parts of a request that are written out in code: a URL path, and a header name.
_CALL_PART = re.compile(r"/[A-Za-z0-9_.~-]+(/[A-Za-z0-9_.~-]+)*/?|[A-Z][A-Za-z0-9]*(-[A-Z][A-Za-z0-9]*)+")


def _call_parts(source: str) -> dict[str, dict[str, int]]:
    """{function: {path or header name: times}}; "" is the code outside functions."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return {}
    out: dict[str, dict[str, int]] = {}

    def visit(node: ast.AST, inside: str) -> None:
        for child in ast.iter_child_nodes(node):
            named = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            if isinstance(child, ast.Constant) and isinstance(child.value, str) and _CALL_PART.fullmatch(child.value):
                here = out.setdefault(inside, {})
                here[child.value] = here.get(child.value, 0) + 1
            visit(child, f"{inside}.{child.name}".lstrip(".") if named else inside)

    visit(tree, "")
    return out


def dropped_call_parts(before: dict[str, str], rewrites: dict[str, str]) -> str:
    """URL paths and header names a function has fewer of, and that did not move elsewhere in the file. "" when none.

    For fixes that change where a request connects, not what it says."""
    lost: list[str] = []
    for rel, new in rewrites.items():
        if not rel.endswith(".py"):
            continue
        old_parts, new_parts = _call_parts(before.get(rel, "")), _call_parts(new)

        def elsewhere(parts: dict[str, dict[str, int]], function: str, text: str) -> int:
            return sum(c.get(text, 0) for f, c in parts.items() if f != function)

        for function, texts in old_parts.items():
            for text, times in texts.items():
                # counted, not just present: a route's own header parameter has the same name as the header it sends
                if new_parts.get(function, {}).get(text, 0) < times \
                        and elsewhere(new_parts, function, text) <= elsewhere(old_parts, function, text):
                    lost.append(f"{rel}: {text!r} is gone from {function or 'the module'} ({times} -> {new_parts.get(function, {}).get(text, 0)})")
    return "; ".join(lost[:5])


__all__ = ["dropped_call_parts", "new_stdlib_mistakes"]


#: Shorter than this, a quote (`return True`) is in most files and points at nothing.
_MIN_QUOTE_CHARS = 24


def _code_lines(rel: str, text: str) -> list[str]:
    """The lines that do something: no comments, no docstrings, whitespace squeezed."""
    skipped: set[int] = set()
    if rel.endswith(".py"):
        try:
            for node in ast.walk(ast.parse(text)):
                if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                        and isinstance(node.value.value, str)):
                    skipped |= set(range(node.lineno, (node.end_lineno or node.lineno) + 1))
        except (SyntaxError, ValueError):
            pass
    lines = [" ".join(line.split()) for n, line in enumerate(text.splitlines(), 1) if n not in skipped]
    return [line for line in lines if line and not line.startswith(("#", "//"))]


def unproven_claim(claim: dict[str, Any], files: dict[str, str]) -> str:
    """Why "the code is already right" is not to be believed as stated, or "".

    The answer ends the job without a patch, so it has to cost more than a sentence: it names the file and
    copies the lines that already do the right thing. That proves the model read this code, not that it is
    right; a person still reads it, and the finding stays open."""
    rel = str(claim.get("file") or "").strip()
    if rel not in files:
        return f"it names {rel or 'no file'!r}, which is not one of the files shown"
    code = set(_code_lines(rel, files[rel]))
    everything = {" ".join(line.split()) for line in files[rel].splitlines()}
    quoted = [" ".join(line.split()) for line in str(claim.get("quote") or "").splitlines()]
    invented = [line for line in quoted if line and line not in everything]
    if invented:
        return f"the quoted line is not in {rel}: {invented[0][:120]}"
    if sum(len(line) for line in set(quoted) & code) < _MIN_QUOTE_CHARS:
        return f"it quotes no code from {rel} that would show it (comments and docstrings do not count)"
    return ""
