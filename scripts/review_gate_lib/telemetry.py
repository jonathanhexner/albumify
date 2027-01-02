"""Boundary-telemetry rule of the review gate (spec-126 R7).

A boundary is a FastAPI route, a Modal function / method, or a job handler (``run`` / ``calc`` / ``handle*`` in
``sim_bench/serving``, or any ``handle_*`` / ``*_handler``). It is logged when it has: a start and an end log (two
non-error log calls outside except blocks), an error log (error level, or any level inside an except block), and an
id (``id``, ``*_id`` or ``*Id``) in some log call. A telemetry decorator or ``with`` helper (``TELEMETRY_WRAPPERS``)
covers all three. Routes are covered as a whole when their module calls a request-logging installer
(``ROUTE_LOG_INSTALLERS``, e.g. ``install_boundary_logging(app)``: one middleware logging every request). Pipeline steps are logged by ``PipelineExecutor`` (start, duration, error per step), so they
count as covered, and so does a body that only returns a literal (``/health``). A new boundary (absent at the
merge base) that misses a part is a FAIL; an existing one a WARN.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import Iterator, List, Optional, Set, Tuple

from scripts.review_gate_lib.model import FAIL, WARN, CheckInputs, CheckResult, Finding, ModuleFile, python_modules
from scripts.review_gate_lib.pyast import ERROR_LEVELS, log_level
from scripts.review_gate_lib.size import is_step_file

ROUTE_VERBS = {"get", "post", "put", "patch", "delete", "head", "options", "api_route", "websocket"}
MODAL_DECORATORS = {"function", "local_entrypoint", "web_endpoint", "fastapi_endpoint", "asgi_app", "method"}
MODAL_RECEIVERS = re.compile(r"^(app|stub|modal)$")
ROUTE_RECEIVERS = re.compile(r"(^|_)(app|router)$", re.IGNORECASE)   # app, router, public_router; not mapper
JOB_PACKAGE = "sim_bench/serving/"
JOB_METHODS = {"run", "calc"}
HANDLER_NAME = re.compile(r"^handle_|_handler$")
ID_NAME = re.compile(r"(^|_)id$|[a-z]Id$")          # id, job_id, self.run_id, jobId; not valid / paid
TELEMETRY_WRAPPERS = {"logged", "traced", "log_boundary", "telemetry", "instrumented"}
ROUTE_LOG_INSTALLERS = {"install_boundary_logging"}
FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass(frozen=True)
class Boundary:
    qualname: str
    kind: str
    node: ast.FunctionDef


def _dotted(node: ast.expr) -> List[str]:
    node = node.func if isinstance(node, ast.Call) else node
    parts = []
    while isinstance(node, ast.Attribute):
        parts.insert(0, node.attr)
        node = node.value
    return ([node.id] if isinstance(node, ast.Name) else []) + parts


def decorator_kind(decorator: ast.expr) -> Optional[str]:
    parts = _dotted(decorator)
    if len(parts) < 2:
        return "wrapper" if parts and parts[0] in TELEMETRY_WRAPPERS else None
    receiver, name = parts[-2], parts[-1]
    if isinstance(decorator, ast.Call) and name in ROUTE_VERBS and ROUTE_RECEIVERS.search(receiver):
        return "route"
    if name in MODAL_DECORATORS and MODAL_RECEIVERS.match(receiver):
        return "modal"
    return "wrapper" if name in TELEMETRY_WRAPPERS else None


def _walk_functions(body: List[ast.stmt], prefix: str = "", cls: str = "") -> Iterator[tuple]:
    for node in body:
        if isinstance(node, ast.ClassDef):
            yield from _walk_functions(node.body, f"{prefix}{node.name}.", node.name)
        elif isinstance(node, FUNCS):
            yield f"{prefix}{node.name}", node, cls
            yield from _walk_functions(node.body, f"{prefix}{node.name}.", "")


def boundary_kind(module_path: str, func: ast.FunctionDef, cls: str) -> Optional[str]:
    kinds = sorted({decorator_kind(d) for d in func.decorator_list} - {None, "wrapper"})
    if kinds:
        return kinds[0]
    is_job_method = module_path.startswith(JOB_PACKAGE) and bool(cls) and func.name in JOB_METHODS
    return "job handler" if is_job_method or HANDLER_NAME.search(func.name) else None


def boundaries(module_path: str, text: str) -> List[Boundary]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []  # ComplexityCheck reports the syntax error
    found = [(q, f, boundary_kind(module_path, f, c)) for q, f, c in _walk_functions(tree.body)]
    return [Boundary(q, kind, f) for q, f, kind in found if kind]


def installs_route_logging(text: str) -> bool:
    """True when the module calls a request-logging installer (a middleware that logs every route)."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return False
    calls = (n for n in ast.walk(tree) if isinstance(n, ast.Call))
    return any((_dotted(c) or [""])[-1] in ROUTE_LOG_INSTALLERS for c in calls)


def _except_nodes(func: ast.FunctionDef) -> Set[int]:
    return {id(n) for h in ast.walk(func) if isinstance(h, ast.ExceptHandler) for n in ast.walk(h)}


def _has_id(call: ast.Call) -> bool:
    names = [n.id for n in ast.walk(call) if isinstance(n, ast.Name)]
    names += [n.attr for n in ast.walk(call) if isinstance(n, ast.Attribute) and n is not call.func]
    return any(ID_NAME.search(name) for name in names)


def _wrapped(func: ast.FunctionDef) -> bool:
    """A telemetry decorator or ``with <wrapper>(...)`` covers start, end, error and id at once."""
    if any(decorator_kind(d) == "wrapper" for d in func.decorator_list):
        return True
    scopes = [n for n in ast.walk(func) if isinstance(n, (ast.With, ast.AsyncWith))]
    names = {(_dotted(item.context_expr) or [""])[-1] for n in scopes for item in n.items}
    return bool(names & TELEMETRY_WRAPPERS)


def log_calls(func: ast.FunctionDef) -> Tuple[List[ast.Call], List[ast.Call]]:
    """(plain, error) log calls; an error call is at error level or sits inside an except block."""
    in_except = _except_nodes(func)
    plain, errors = [], []
    for node in ast.walk(func):
        level = log_level(node)
        if level:
            is_error = id(node) in in_except or level in ERROR_LEVELS
            (errors if is_error else plain).append(node)
    return plain, errors


def is_literal_only(func: ast.FunctionDef) -> bool:
    """A body that only returns a literal (``/health``) does no work worth logging."""
    body = [s for s in func.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    if len(body) != 1 or not isinstance(body[0], ast.Return) or body[0].value is None:
        return False
    try:
        ast.literal_eval(body[0].value)
    except ValueError:
        return False
    return True


def missing_parts(func: ast.FunctionDef) -> List[str]:
    """What the boundary's logging lacks: 'start/end', 'error', 'id' (empty when it is covered)."""
    if _wrapped(func) or is_literal_only(func):
        return []
    plain, errors = log_calls(func)
    present = {"start/end": len(plain) >= 2, "error": bool(errors), "id": any(map(_has_id, plain + errors))}
    return [part for part, ok in present.items() if not ok]


class TelemetryCheck:
    """``calc(inputs)``: every boundary logs start, end, error and an id; FAIL for new ones, WARN for existing."""

    def calc(self, inputs: CheckInputs) -> CheckResult:
        result = CheckResult()
        for module in python_modules(inputs):
            self._module(module, result)
        return result

    @staticmethod
    def _module(module: ModuleFile, result: CheckResult) -> None:
        if is_step_file(module.path):
            result.metric(module.path, "telemetry", "executor")
            return
        found = boundaries(module.path, module.text)
        existing = {b.qualname for b in boundaries(module.path, module.base_text)}
        routes_logged = installs_route_logging(module.text)
        covered = 0
        for b in found:
            missing = [] if routes_logged and b.kind == "route" else missing_parts(b.node)
            covered += not missing
            if missing:
                new = b.qualname not in existing
                result.findings.append(Finding(module.path, "telemetry", FAIL if new else WARN, b.node.lineno,
                                               f"{'new' if new else 'existing'} {b.kind} {b.qualname}: "
                                               f"no {', '.join(missing)} log"))
        result.metric(module.path, "telemetry", f"{covered}/{len(found)}" if found else "-")
