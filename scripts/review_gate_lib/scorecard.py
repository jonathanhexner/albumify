"""ASCII Markdown scorecard of the review gate (spec-126 R9): module table, findings, empty SOLID table."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List

from scripts.review_gate_lib.model import FAIL, INFO, SEVERITY_ORDER, WARN, Finding, ModuleFile

COLUMNS = (("sloc", "SLOC"), ("max_cc", "Max CC"), ("max_nest", "Max nest"), ("try", "Try (swallowed)"),
           ("dup_lines", "Dup lines"), ("leaks", "Leaks"), ("telemetry", "Boundaries logged"))
SOLID_HEADER = "| Module | S | O | L | I | D | Evidence (one line per letter) |\n|---|---|---|---|---|---|---|"


@dataclass
class ScorecardInputs:
    modules: List[ModuleFile]
    findings: List[Finding]
    metrics: Dict[str, Dict[str, str]] = field(default_factory=dict)
    title: str = "Gate v2 scorecard"
    scope: str = ""


def ascii_only(text: str) -> str:
    return text.encode("ascii", errors="replace").decode("ascii")


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


class ScorecardWriter:
    """``calc(inputs)`` -> the scorecard as ASCII Markdown."""

    def calc(self, inputs: ScorecardInputs) -> str:
        by_path: Dict[str, List[Finding]] = defaultdict(list)
        for f in sorted(inputs.findings, key=lambda f: (SEVERITY_ORDER[f.severity], f.path, f.line)):
            by_path[f.path].append(f)
        changed = [m.path for m in inputs.modules]
        parts = [f"# {inputs.title}", "", self._summary(inputs), "", "## Modules", "",
                 self._table(changed, inputs.metrics, by_path), "", "## Findings", "",
                 self._findings(changed, by_path), "", "## Outside the changed modules (context)", "",
                 self._findings([p for p in by_path if p not in changed], by_path), "",
                 "## SOLID (reviewer fills: 1-5 each, none below 3, every 3 gets a TODO ticket)", "",
                 self._solid(changed), ""]
        return ascii_only("\n".join(parts))

    @staticmethod
    def _summary(inputs: ScorecardInputs) -> str:
        changed = {m.path for m in inputs.modules}
        counts = Counter(f.severity for f in inputs.findings if f.path in changed)
        verdict = "FAIL" if counts[FAIL] else "PASS"
        scope = f"Scope: {inputs.scope}. " if inputs.scope else ""
        return (f"{scope}{len(changed)} modules. Verdict: **{verdict}** - "
                f"{counts[FAIL]} FAIL, {counts[WARN]} WARN, {counts[INFO]} INFO in the changed modules.")

    @staticmethod
    def _table(changed: List[str], metrics: Dict[str, Dict[str, str]], by_path: Dict[str, List[Finding]]) -> str:
        head = "| Module | " + " | ".join(label for _, label in COLUMNS) + " | FAIL | WARN | Verdict |"
        rows = [head, "|" + "---|" * (len(COLUMNS) + 4)]
        for path in changed:
            sev = Counter(f.severity for f in by_path.get(path, []))
            values = [metrics.get(path, {}).get(key, "-") for key, _ in COLUMNS]
            verdict = "FAIL" if sev[FAIL] else "pass"
            rows.append(f"| `{path}` | " + " | ".join(values) + f" | {sev[FAIL]} | {sev[WARN]} | {verdict} |")
        return "\n".join(rows)

    @staticmethod
    def _findings(paths: List[str], by_path: Dict[str, List[Finding]]) -> str:
        lines = []
        for path in paths:
            for f in by_path.get(path, []):
                lines.append(f"- {f.severity} [{f.check}] `{f.path}:{f.line}` {_cell(f.message)}")
        return "\n".join(lines) or "None."

    @staticmethod
    def _solid(changed: List[str]) -> str:
        rows = [SOLID_HEADER] + [f"| `{path}` | _ | _ | _ | _ | _ | _ |" for path in changed]
        return "\n".join(rows)
