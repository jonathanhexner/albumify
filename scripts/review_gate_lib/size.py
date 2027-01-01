"""Module size rule of the review gate (spec-126 R4): source lines per module, thin pipeline step files."""
from __future__ import annotations

import re

from radon.raw import analyze

from scripts.review_gate_lib.model import FAIL, CheckInputs, CheckResult, Finding, ModuleFile

MAX_MODULE_SLOC = 300
MAX_STEP_SLOC = 80
STEP_DIR = "sim_bench/pipeline/steps/"
JUSTIFIED = re.compile(r"size note:|size-justified", re.IGNORECASE)
TOP_LINES = 30


def source_lines(module: ModuleFile) -> int:
    """radon source lines for Python (no blanks, comments or docstrings); non-blank, non-comment lines for TS."""
    if module.lang == "py":
        try:
            return analyze(module.text).sloc
        except SyntaxError:
            return _plain_count(module.text)  # radon cannot tokenise it; a plain count is still a size
    return _plain_count(module.text)


def _plain_count(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith(("#", "//")))


def is_step_file(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return path.startswith(STEP_DIR) and "/" not in path[len(STEP_DIR):] and not name.startswith("_")


class SizeCheck:
    """``calc(inputs)``: FAIL a module over 300 source lines (unless its top carries ``Size note:``) and a
    pipeline step file over 80."""

    def calc(self, inputs: CheckInputs) -> CheckResult:
        result = CheckResult()
        for module in inputs.modules:
            sloc = source_lines(module)
            result.metric(module.path, "sloc", sloc)
            limit = MAX_STEP_SLOC if is_step_file(module.path) else MAX_MODULE_SLOC
            justified = limit == MAX_MODULE_SLOC and JUSTIFIED.search("\n".join(module.text.splitlines()[:TOP_LINES]))
            if sloc > limit and not justified:
                kind = "pipeline step file" if limit == MAX_STEP_SLOC else "module"
                result.findings.append(Finding(module.path, "size", FAIL, 1,
                                               f"{kind} has {sloc} source lines (limit {limit})"))
        return result
