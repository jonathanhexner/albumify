"""TypeScript rules of the review gate (spec-126 R8): nesting, try/catch count, empty catch.

No TS parser and no network, so this is a scanner: comments and string literals are blanked, then braces opened by
a control keyword (if / else / for / while / do / switch / try / catch) are counted as nesting levels. Cyclomatic
complexity is reported as "n/a".
"""
from __future__ import annotations

import re
from typing import List

from scripts.review_gate_lib.model import FAIL, WARN, CheckInputs, CheckResult, Finding

MAX_NESTING = 3
MAX_TRY_PER_MODULE = 5
NOISE = re.compile(r"//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\])*`", re.S)
TOKEN = re.compile(r"\b(if|else|for|while|do|switch|try|catch)\b|[{};]")
EMPTY_CATCH = re.compile(r"\bcatch\s*(\([^)]*\))?\s*\{\s*\}")
TRY = re.compile(r"\btry\s*\{")


def blank_noise(text: str) -> str:
    """Comments and strings -> spaces, keeping newlines so line numbers stay right."""
    return NOISE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def control_depth(code: str) -> tuple[int, int]:
    """(deepest control-block level, its line)."""
    stack: List[bool] = []
    pending_control = False
    deepest, line = 0, 1
    for m in TOKEN.finditer(code):
        token = m.group(0)
        if token == "{":
            stack.append(pending_control)
            pending_control = False
            level = sum(stack)
            if level > deepest:
                deepest, line = level, code.count("\n", 0, m.start()) + 1
        elif token == "}":
            stack = stack[:-1]
        elif token == ";":
            pending_control = False
        else:
            pending_control = True
    return deepest, line


def _line(code: str, index: int) -> int:
    return code.count("\n", 0, index) + 1


class TypeScriptCheck:
    """``calc(inputs)``: FAIL control nesting above 3 and empty catch blocks; WARN more than 5 try blocks."""

    def calc(self, inputs: CheckInputs) -> CheckResult:
        result = CheckResult()
        for module in (m for m in inputs.modules if m.lang == "ts"):
            code = blank_noise(module.text)
            depth, line = control_depth(code)
            tries = TRY.findall(code)
            empty = list(EMPTY_CATCH.finditer(code))
            result.metric(module.path, "max_nest", depth)
            result.metric(module.path, "max_cc", "n/a")
            result.metric(module.path, "try", f"{len(tries)} ({len(empty)})")
            if depth > MAX_NESTING:
                result.findings.append(Finding(module.path, "nesting", FAIL, line,
                                               f"control nesting depth {depth} (limit {MAX_NESTING})"))
            for m in empty:
                result.findings.append(Finding(module.path, "except", FAIL, _line(code, m.start()),
                                               "empty catch block: the error disappears"))
            if len(tries) > MAX_TRY_PER_MODULE:
                result.findings.append(Finding(module.path, "except", WARN, 1,
                                               f"{len(tries)} try blocks in one module (limit {MAX_TRY_PER_MODULE})"))
        return result
