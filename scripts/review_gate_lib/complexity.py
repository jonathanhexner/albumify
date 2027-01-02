"""Branching rules of the review gate (spec-126 R2): cyclomatic complexity, nesting depth, parameter count."""
from __future__ import annotations

import ast
from typing import Iterator, List, Tuple

from radon.complexity import cc_visit

from scripts.review_gate_lib.model import FAIL, WARN, CheckInputs, CheckResult, Finding, python_modules

MAX_CC = 10
MAX_NESTING = 3
MAX_PARAMS = 4
FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)
# control flow only: a ``with`` is a resource scope, not a branch, so it does not count as a level
BLOCKS = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.Match)
SCOPES = (ast.With, ast.AsyncWith)
if hasattr(ast, "TryStar"):
    BLOCKS = BLOCKS + (ast.TryStar,)


def radon_blocks(text: str) -> Iterator[Tuple[str, int, int]]:
    """(name, line, complexity) per function, method and closure. radon already lists methods at the top level
    and scores closures apart from their parent, so classes are skipped and only closures are walked into."""
    stack = [b for b in cc_visit(text) if not hasattr(b, "methods")]
    while stack:
        block = stack.pop()
        stack.extend(block.closures)
        yield block.fullname, block.lineno, block.complexity


def _children(stmt: ast.stmt) -> List[Tuple[List[ast.stmt], int]]:
    """Statement lists under a block, each with the depth it adds (an ``elif`` adds none)."""
    if isinstance(stmt, ast.If) and len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ast.If):
        return [(stmt.body, 1), (stmt.orelse, 0)]
    if isinstance(stmt, ast.Match):
        return [(case.body, 1) for case in stmt.cases]
    lists = [getattr(stmt, name, []) for name in ("body", "orelse", "finalbody")]
    lists += [handler.body for handler in getattr(stmt, "handlers", [])]
    return [(stmts, 1) for stmts in lists if stmts]


def nesting_depth(stmts: List[ast.stmt], level: int = 0) -> int:
    """Deepest block level in a function body; nested defs and classes are measured on their own."""
    deepest = level
    for stmt in stmts:
        if isinstance(stmt, SCOPES):
            deepest = max(deepest, nesting_depth(stmt.body, level))
        elif isinstance(stmt, BLOCKS):
            # an ``elif`` is an If in ``orelse``: it is measured at this level, not one deeper
            inner = [nesting_depth(body, level + extra) for body, extra in _children(stmt)]
            deepest = max([deepest, level + 1] + inner)
    return deepest


def param_count(func: ast.FunctionDef) -> int:
    args = func.args
    names = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs]
    return len([n for n in names if n not in ("self", "cls")])


class ComplexityCheck:
    """``calc(inputs)``: FAIL a function with complexity above 10 or nesting above 3; WARN above 4 parameters."""

    def calc(self, inputs: CheckInputs) -> CheckResult:
        result = CheckResult()
        for module in python_modules(inputs):
            try:
                tree = ast.parse(module.text)
            except SyntaxError as exc:
                result.findings.append(Finding(module.path, "syntax", FAIL, exc.lineno or 1,
                                               f"does not parse: {exc.msg}"))
                continue
            self._complexity(module.path, module.text, result)
            self._nesting_and_params(module.path, tree, result)
        return result

    @staticmethod
    def _complexity(path: str, text: str, result: CheckResult) -> None:
        blocks = list(radon_blocks(text))
        result.metric(path, "max_cc", max((cc for _, _, cc in blocks), default=0))
        for name, line, cc in blocks:
            if cc > MAX_CC:
                result.findings.append(Finding(path, "complexity", FAIL, line,
                                               f"{name}: cyclomatic complexity {cc} (limit {MAX_CC})"))

    @staticmethod
    def _nesting_and_params(path: str, tree: ast.Module, result: CheckResult) -> None:
        deepest = 0
        for func in (n for n in ast.walk(tree) if isinstance(n, FUNCS)):
            depth = nesting_depth(func.body)
            deepest = max(deepest, depth)
            if depth > MAX_NESTING:
                result.findings.append(Finding(path, "nesting", FAIL, func.lineno,
                                               f"{func.name}: nesting depth {depth} (limit {MAX_NESTING})"))
            if param_count(func) > MAX_PARAMS:
                result.findings.append(Finding(path, "params", WARN, func.lineno,
                                               f"{func.name}: {param_count(func)} parameters (limit {MAX_PARAMS}); "
                                               "group them in a typed request object"))
        result.metric(path, "max_nest", deepest)
