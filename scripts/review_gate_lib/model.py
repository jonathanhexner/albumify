"""Shared types of the review gate (spec-126): the module under review, a finding, and the check protocol."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Protocol

FAIL, WARN, INFO = "FAIL", "WARN", "INFO"
SEVERITY_ORDER = {FAIL: 0, WARN: 1, INFO: 2}


@dataclass(frozen=True)
class ModuleFile:
    """One changed source file. ``base_text`` is its text at the merge base ("" when the file is new)."""
    path: str            # repo-relative, forward slashes
    lang: str            # "py" or "ts"
    text: str
    base_text: str = ""


@dataclass(frozen=True)
class Finding:
    path: str
    check: str           # short rule family: "complexity", "nesting", "size", ...
    severity: str        # FAIL / WARN / INFO
    line: int
    message: str


@dataclass(frozen=True)
class GateInputs:
    """What to review: files changed since the merge base of ``base`` and ``head`` (working tree when no head)."""
    repo: Path
    base: str = "main"
    head: str = ""
    include_tests: bool = False
    allow_npx_download: bool = False


@dataclass(frozen=True)
class CheckInputs:
    repo: Path
    modules: List[ModuleFile] = field(default_factory=list)


@dataclass
class CheckResult:
    """Findings, plus per-module numbers for the scorecard table (``metrics[path][column] = value``)."""
    findings: List[Finding] = field(default_factory=list)
    metrics: Dict[str, Dict[str, str]] = field(default_factory=dict)

    def metric(self, path: str, column: str, value: object) -> None:
        self.metrics.setdefault(path, {})[column] = str(value)


class Check(Protocol):
    """Every rule family: reads the changed modules, returns a ``CheckResult``. Add a rule = add a class."""

    def calc(self, inputs: CheckInputs) -> CheckResult: ...


def python_modules(inputs: CheckInputs) -> List[ModuleFile]:
    return [m for m in inputs.modules if m.lang == "py"]
