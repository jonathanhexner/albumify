"""Domain-leak rule of the review gate (spec-126 R6): import-linter forbidden-import contracts.

The contracts live in ``pyproject.toml`` ``[tool.importlinter]`` (generic packages import no domain package, the
public API does not import the frozen owner API). A broken import in a changed module is a FAIL; one in any other
module is listed as INFO so the debt stays visible without blocking unrelated work.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from scripts.review_gate_lib.model import FAIL, INFO, WARN, CheckInputs, CheckResult, Finding

logger = logging.getLogger(__name__)
BROKEN_IMPORT = re.compile(r"^-\s+(\S+)\s+->\s+(\S+)\s+\(l\.(\d+)")
BROKEN_SUMMARY = re.compile(r"Contracts: \d+ kept, (\d+) broken")
RUNNER = ("import sys; from importlinter.cli import lint_imports_command; "
          "sys.argv = ['lint-imports', sys.argv[1], '--no-cache']; lint_imports_command()")


def parse_broken(output: str) -> List[Tuple[str, str, str, int]]:
    """import-linter text report -> (contract, importer, imported, line) per broken import."""
    lines = output.splitlines()
    contract, out = "", []
    for i, line in enumerate(lines):
        underline = lines[i + 1] if i + 1 < len(lines) else ""
        if line.strip() and set(underline.strip()) == {"-"} and len(underline.strip()) == len(line.strip()):
            contract = line.strip()
        m = BROKEN_IMPORT.match(line.strip())
        if m:
            out.append((contract, m.group(1), m.group(2), int(m.group(3))))
    return out


def read_report(output: str) -> Tuple[List[Tuple[str, str, str, int]], str]:
    """(broken imports, problem). The problem is set when the report says contracts broke but no import line
    parsed: the report format changed, and the gate must not pass silently."""
    broken = parse_broken(output)
    summary = BROKEN_SUMMARY.search(output)
    if summary and int(summary.group(1)) and not broken:
        return broken, (f"import-linter reports {summary.group(1)} broken contracts but no import line could be "
                        "read; run lint-imports by hand")
    return broken, ""


def module_path(repo: Path, module: str) -> str:
    base = module.replace(".", "/")
    return f"{base}/__init__.py" if (repo / base / "__init__.py").is_file() else f"{base}.py"


class LeakCheck:
    """``calc(inputs)``: run the import-linter contracts and attribute each broken import to its file."""

    def __init__(self, config: str = "pyproject.toml"):
        self.config = config

    def calc(self, inputs: CheckInputs) -> CheckResult:
        result = CheckResult()
        config = inputs.repo / self.config
        if "[tool.importlinter]" not in (config.read_text(encoding="utf-8") if config.is_file() else ""):
            result.findings.append(Finding(self.config, "leak", WARN, 1, "no [tool.importlinter] contracts found"))
            return result
        env = {**os.environ, "COLUMNS": "1000", "PYTHONIOENCODING": "utf-8"}
        done = subprocess.run([sys.executable, "-c", RUNNER, self.config], cwd=inputs.repo, capture_output=True,
                              env=env, timeout=600)
        output = done.stdout.decode("utf-8", errors="replace")
        if done.returncode not in (0, 1) or "Contracts" not in output:
            tail = done.stderr.decode("utf-8", errors="replace").strip().splitlines()[-1:] or ["no output"]
            result.findings.append(Finding(self.config, "leak", WARN, 1, f"import-linter did not run: {tail[0]}"))
            return result
        broken, problem = read_report(output)
        if problem:
            result.findings.append(Finding(self.config, "leak", WARN, 1, problem))
        self._attribute(inputs, broken, result)
        return result

    @staticmethod
    def _attribute(inputs: CheckInputs, broken: List[Tuple[str, str, str, int]], result: CheckResult) -> None:
        changed = {m.path for m in inputs.modules}
        counts: Dict[str, int] = {}
        for contract, importer, imported, line in broken:
            path = module_path(inputs.repo, importer)
            severity = FAIL if path in changed else INFO
            counts[path] = counts.get(path, 0) + 1
            result.findings.append(Finding(path, "leak", severity, line,
                                           f"imports {imported}, breaking contract '{contract}'"))
        for module in (m for m in inputs.modules if m.lang == "py"):
            result.metric(module.path, "leaks", counts.get(module.path, 0))
        logger.info("leak check: %d broken imports, %d in changed modules", len(broken),
                    sum(counts.get(p, 0) for p in changed))
