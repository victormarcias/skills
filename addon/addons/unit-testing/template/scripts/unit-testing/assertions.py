#!/usr/bin/env python3
"""Reports the Python tests that assert nothing or are always skipped.

Usage: assertions.py <file>...
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Union

Function = Union[ast.FunctionDef, ast.AsyncFunctionDef]
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
# Calls that check something, besides those whose name starts with "assert".
CHECKS = {"fail", "raises", "warns", "deprecated_call"}
SKIPS = {"unittest.skip", "skip", "pytest.mark.skip", "mark.skip"}
SKIP_CALLS = {"pytest.skip", "self.skipTest"}


def dotted(node: ast.expr) -> str:
    """The name of an expression such as `a.b.c`, or its last part."""
    if isinstance(node, ast.Call):
        return dotted(node.func)
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        head = dotted(node.value)
        return f"{head}.{node.attr}" if head else node.attr
    return ""


def is_constant(node: ast.expr) -> bool:
    return all(
        not isinstance(part, (ast.Name, ast.Attribute, ast.Call))
        for part in ast.walk(node)
    )


def asserts(function: Function, helpers: set[str]) -> bool:
    for node in ast.walk(function):
        if isinstance(node, ast.Assert) and not is_constant(node.test):
            return True
        if not isinstance(node, ast.Call):
            continue
        name = dotted(node.func).split(".")[-1]
        if name in helpers or name in CHECKS:
            return True
        if name.startswith(("assert", "_assert")):
            # An assertion of nothing but literals is trivial.
            if not node.args or not all(map(is_constant, node.args)):
                return True
    return False


def skipped(function: Function) -> bool:
    """Skipped whatever happens: a conditional skip does not count."""
    if any(dotted(item) in SKIPS for item in function.decorator_list):
        return True
    return any(
        isinstance(line, ast.Expr)
        and isinstance(line.value, ast.Call)
        and dotted(line.value) in SKIP_CALLS
        for line in function.body
    )


def helpers_of(tree: ast.Module) -> set[str]:
    """The functions of the file that assert, directly or through another."""
    functions = [n for n in ast.walk(tree) if isinstance(n, FUNCTIONS)]
    found: set[str] = set()
    while True:
        more = {
            function.name
            for function in functions
            if not function.name.startswith("test") and asserts(function, found)
        }
        if more <= found:
            return found
        found |= more


def tests_of(tree: ast.Module) -> list[tuple[Function, list[ast.expr]]]:
    """Each test with the decorators of its class."""
    found: list[tuple[Function, list[ast.expr]]] = []
    for node in tree.body:
        decorators: list[ast.expr] = []
        body: list[ast.stmt] = [node]
        if isinstance(node, ast.ClassDef):
            if not (node.bases or node.name.startswith("Test")):
                continue
            decorators, body = node.decorator_list, node.body
        for item in body:
            if isinstance(item, FUNCTIONS) and item.name.startswith("test"):
                names = (dotted(d) for d in item.decorator_list)
                if not any(name.endswith("fixture") for name in names):
                    found.append((item, decorators))
    return found


def problems(path: str) -> list[str]:
    try:
        tree = ast.parse(Path(path).read_bytes())
    except (SyntaxError, ValueError) as error:
        return [f"{path}: it cannot be parsed: {error}"]
    helpers = helpers_of(tree)
    found: list[str] = []
    for test, decorators in tests_of(tree):
        where = f"{path}:{test.lineno}: {test.name}"
        if skipped(test) or any(dotted(d) in SKIPS for d in decorators):
            found.append(f"{where} is skipped")
        elif not asserts(test, helpers):
            found.append(f"{where} asserts nothing")
    return found


def main() -> int:
    found = [line for path in sys.argv[1:] for line in problems(path)]
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
