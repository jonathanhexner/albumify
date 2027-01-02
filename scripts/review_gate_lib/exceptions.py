"""try/except rules of the review gate (spec-126 R3): bare, swallowed and log-only excepts; try count."""
from __future__ import annotations

import ast
from typing import Optional

from scripts.review_gate_lib.model import FAIL, WARN, CheckInputs, CheckResult, Finding, python_modules
from scripts.review_gate_lib.pyast import is_log_statement

BROAD = {"Exception", "BaseException"}
MAX_TRY_PER_MODULE = 5
TRY_NODES = (ast.Try,) + ((ast.TryStar,) if hasattr(ast, "TryStar") else ())


def _is_broad(handler: ast.ExceptHandler) -> bool:
    types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(isinstance(t, ast.Name) and t.id in BROAD for t in types)


def _is_inert(stmt: ast.stmt) -> bool:
    """A statement that neither handles nor re-raises: pass, ``...``, continue, break, bare return."""
    if isinstance(stmt, (ast.Pass, ast.Continue, ast.Break)):
        return True
    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
        return True
    return isinstance(stmt, ast.Return) and (stmt.value is None or isinstance(stmt.value, ast.Constant))


def classify(handler: ast.ExceptHandler) -> Optional[str]:
    """'bare' / 'swallowed' / 'log-only' for a suspicious handler, None for one that handles or re-raises."""
    if handler.type is None:
        return "bare"
    if not _is_broad(handler) or any(isinstance(n, ast.Raise) for n in ast.walk(handler)):
        return None
    if all(_is_inert(s) for s in handler.body):
        return "swallowed"
    if all(_is_inert(s) or is_log_statement(s) for s in handler.body):
        return "log-only"
    return None


MESSAGES = {
    "bare": (FAIL, "bare `except:` catches everything, including KeyboardInterrupt"),
    "swallowed": (FAIL, "broad except that only passes / continues: the error disappears"),
    "log-only": (WARN, "broad except that only logs and carries on: fine off the main path, a FAIL on "
                       "load-bearing code (reviewer decides)"),
}


class ExceptionCheck:
    """``calc(inputs)``: FAIL bare and swallowed broad excepts, WARN log-only ones and more than 5 try blocks."""

    def calc(self, inputs: CheckInputs) -> CheckResult:
        result = CheckResult()
        for module in python_modules(inputs):
            try:
                tree = ast.parse(module.text)
            except SyntaxError:
                continue  # ComplexityCheck reports the syntax error once
            tries = [n for n in ast.walk(tree) if isinstance(n, TRY_NODES)]
            suspicious = 0
            for handler in (h for t in tries for h in t.handlers):
                kind = classify(handler)
                if kind:
                    suspicious += 1
                    severity, message = MESSAGES[kind]
                    result.findings.append(Finding(module.path, "except", severity, handler.lineno, message))
            if len(tries) > MAX_TRY_PER_MODULE:
                result.findings.append(Finding(module.path, "except", WARN, tries[0].lineno,
                                               f"{len(tries)} try blocks in one module (limit "
                                               f"{MAX_TRY_PER_MODULE}): is error handling spread too thin?"))
            result.metric(module.path, "try", f"{len(tries)} ({suspicious})")
        return result
