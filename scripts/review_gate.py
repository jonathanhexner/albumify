"""Code review gate v2 (spec-126): a scorecard for every new or changed Python / TypeScript module.

    python -m scripts.review_gate [--base main] [--head REF] [--out scorecard.md] [--include-tests]
                                  [--allow-npx-download]

Checks per module: branch complexity and nesting, swallowed exceptions, size, duplicate blocks, domain code
leaking into generic packages (import-linter contracts in pyproject.toml) and boundary logging. The scorecard ends
with an empty SOLID table the reviewer fills. Thresholds: docs/guides/CODE_REVIEW_CHECKLIST.md section 9.
Exit 1 when any changed module has a FAIL. Console output is ASCII only (Windows).
"""
from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from scripts.review_gate_lib.changed_files import ChangedFiles
from scripts.review_gate_lib.complexity import ComplexityCheck
from scripts.review_gate_lib.duplicates import DuplicateCheck
from scripts.review_gate_lib.exceptions import ExceptionCheck
from scripts.review_gate_lib.leaks import LeakCheck
from scripts.review_gate_lib.model import FAIL, Check, CheckInputs, Finding, GateInputs, ModuleFile
from scripts.review_gate_lib.scorecard import ScorecardInputs, ScorecardWriter, ascii_only
from scripts.review_gate_lib.size import SizeCheck
from scripts.review_gate_lib.telemetry import TelemetryCheck
from scripts.review_gate_lib.typescript import TypeScriptCheck

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class GateResult:
    modules: List[ModuleFile] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    metrics: Dict[str, Dict[str, str]] = field(default_factory=dict)
    markdown: str = ""
    exit_code: int = 0


def default_checks(allow_npx_download: bool = False) -> List[Check]:
    return [SizeCheck(), ComplexityCheck(), ExceptionCheck(), TypeScriptCheck(),
            DuplicateCheck(allow_npx_download=allow_npx_download), LeakCheck(), TelemetryCheck()]


class ReviewGate:
    """``calc(inputs)`` runs every check over the changed modules and writes the scorecard."""

    def __init__(self, checks: Optional[List[Check]] = None, changed: Optional[ChangedFiles] = None):
        self.checks = checks
        self.changed = changed or ChangedFiles()

    def calc(self, inputs: GateInputs) -> GateResult:
        modules = self.changed.calc(inputs)
        check_inputs = CheckInputs(repo=inputs.repo, modules=modules)
        result = GateResult(modules=modules)
        for check in self.checks if self.checks is not None else default_checks(inputs.allow_npx_download):
            out = check.calc(check_inputs)
            result.findings.extend(out.findings)
            for path, values in out.metrics.items():
                result.metrics.setdefault(path, {}).update(values)
        scope = f"changed since merge base with `{inputs.base}`" + (f" up to `{inputs.head}`" if inputs.head else "")
        result.markdown = ScorecardWriter().calc(ScorecardInputs(modules, result.findings, result.metrics,
                                                                 scope=scope))
        changed = {m.path for m in modules}
        result.exit_code = int(any(f.severity == FAIL and f.path in changed for f in result.findings))
        return result


def _console_summary(result: GateResult) -> str:
    changed = {m.path for m in result.modules}
    fails = [f for f in result.findings if f.severity == FAIL and f.path in changed]
    lines = [f"review gate: {len(result.modules)} modules, {len(fails)} FAIL"]
    lines += [f"  FAIL [{f.check}] {f.path}:{f.line} {f.message}" for f in fails[:20]]
    if len(fails) > 20:
        lines.append(f"  ... {len(fails) - 20} more in the scorecard")
    lines.append("verdict: " + ("FAIL" if result.exit_code else "PASS"))
    return ascii_only("\n".join(lines))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", default="main")
    ap.add_argument("--head", default="", help="review merge-base..HEAD-REF instead of the working tree")
    ap.add_argument("--repo", type=Path, default=REPO_ROOT)
    ap.add_argument("--out", type=Path, help="write the Markdown scorecard here (default: print it)")
    ap.add_argument("--include-tests", action="store_true")
    ap.add_argument("--allow-npx-download", action="store_true", help="let npx fetch jscpd if not installed")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    inputs = GateInputs(repo=args.repo.resolve(), base=args.base, head=args.head,
                        include_tests=args.include_tests, allow_npx_download=args.allow_npx_download)
    result = ReviewGate().calc(inputs)
    if args.out:
        args.out.write_text(result.markdown, encoding="ascii")
        print(f"scorecard: {ascii_only(str(args.out))}")
    else:
        print(result.markdown)
    print(_console_summary(result))
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
