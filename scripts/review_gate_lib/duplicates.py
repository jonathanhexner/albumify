"""Duplicate-block rule of the review gate (spec-126 R5), Python and TypeScript.

jscpd is used when a local binary exists (``jscpd`` on PATH or ``node_modules/.bin``), or through ``npx --yes``
when ``allow_npx_download`` (npx contacts the registry even with ``--no-install``); otherwise a fallback
hashes windows of normalised lines (stripped, no blanks / comments / imports / brace-only lines). Both report
blocks of ``min_lines`` or more repeated within or across the changed modules.
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

from scripts.review_gate_lib.model import FAIL, CheckInputs, CheckResult, Finding, ModuleFile

logger = logging.getLogger(__name__)
MIN_LINES = 11                # "more than 10 lines"
MAX_OCCURRENCES = 20          # a window seen more often is boilerplate; stops the pair count exploding
SKIP_PREFIXES = ("#", "//", "import ", "from ", "*", "/*")


@dataclass(frozen=True)
class DupBlock:
    first: Tuple[str, int, int]       # path, start line, end line
    second: Tuple[str, int, int]
    lines: int


def normalised(text: str) -> List[Tuple[int, str]]:
    out = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if line and not line.startswith(SKIP_PREFIXES) and any(c.isalnum() for c in line):
            out.append((number, line))
    return out


def _window_index(lines: Dict[str, List[Tuple[int, str]]], size: int) -> Dict[int, List[Tuple[str, int]]]:
    index: Dict[int, List[Tuple[str, int]]] = defaultdict(list)
    for path, numbered in lines.items():
        norm = [line for _, line in numbered]
        for i in range(len(norm) - size + 1):
            index[hash(tuple(norm[i:i + size]))].append((path, i))
    return index


def _pairs(occurrences: List[Tuple[str, int]], size: int) -> Iterator[Tuple[str, int, str, int]]:
    """Every pair of places a window occurs, minus a window overlapping itself in one file."""
    occurrences = sorted(occurrences)[:MAX_OCCURRENCES]
    for n, (pa, ia) in enumerate(occurrences):
        yield from ((pa, ia, pb, ib) for pb, ib in occurrences[n + 1:] if pa != pb or ib - ia >= size)


def _aligned_pairs(index: Dict[int, List[Tuple[str, int]]], size: int) -> Dict[Tuple[str, str, int], List[int]]:
    """(path a, path b, offset) -> window starts in a that match b at that offset."""
    runs: Dict[Tuple[str, str, int], List[int]] = defaultdict(list)
    for occurrences in index.values():
        for pa, ia, pb, ib in _pairs(occurrences, size):
            runs[(pa, pb, ia - ib)].append(ia)
    return runs


def fallback_blocks(modules: List[ModuleFile], size: int = MIN_LINES) -> List[DupBlock]:
    lines = {m.path: normalised(m.text) for m in modules}
    blocks = []
    for (pa, pb, offset), starts in _aligned_pairs(_window_index(lines, size), size).items():
        starts = sorted(set(starts))
        run_start = prev = starts[0]
        for s in starts[1:] + [None]:
            if s is not None and s == prev + 1:
                prev = s
                continue
            a, b, n = lines[pa], lines[pb], prev - run_start + size
            blocks.append(DupBlock((pa, a[run_start][0], a[prev + size - 1][0]),
                                   (pb, b[run_start - offset][0], b[prev - offset + size - 1][0]), n))
            run_start = prev = s
    return blocks


def parse_jscpd_report(report: dict, repo: Path) -> List[DupBlock]:
    def where(side: dict) -> Tuple[str, int, int]:
        name = Path(side["name"])
        rel = name.relative_to(repo) if name.is_absolute() and name.is_relative_to(repo) else name
        return rel.as_posix(), int(side["start"]), int(side["end"])
    return [DupBlock(where(d["firstFile"]), where(d["secondFile"]), int(d["lines"]))
            for d in report.get("duplicates", [])]


class DuplicateCheck:
    """``calc(inputs)``: FAIL every block of 11+ lines repeated within or across the changed modules."""

    def __init__(self, allow_npx_download: bool = False, min_lines: int = MIN_LINES, use_jscpd: bool = True):
        self.allow_npx_download = allow_npx_download
        self.min_lines = min_lines
        self.use_jscpd = use_jscpd

    def calc(self, inputs: CheckInputs) -> CheckResult:
        result = CheckResult()
        blocks = self._jscpd(inputs) if self.use_jscpd else None
        if blocks is None:
            blocks = fallback_blocks(inputs.modules, self.min_lines)
        totals: Dict[str, int] = defaultdict(int)
        for block in blocks:
            for here, there in ((block.first, block.second), (block.second, block.first)):
                totals[here[0]] += block.lines
                result.findings.append(Finding(here[0], "duplicate", FAIL, here[1],
                                               f"{block.lines}-line block repeated at {there[0]}:{there[1]}"))
        for module in inputs.modules:
            result.metric(module.path, "dup_lines", totals.get(module.path, 0))
        return result

    def _command(self, repo: Path) -> List[str]:
        local = shutil.which("jscpd") or shutil.which("jscpd", path=str(repo / "node_modules" / ".bin"))
        if local:
            return [local]
        npx = shutil.which("npx")
        return [npx, "--yes", "jscpd"] if npx and self.allow_npx_download else []

    def _jscpd(self, inputs: CheckInputs) -> Optional[List[DupBlock]]:
        command = self._command(inputs.repo)
        if not command or not inputs.modules:
            return None
        with tempfile.TemporaryDirectory() as out:
            cmd = [*command, "--silent", "--min-lines", str(self.min_lines), "--reporters", "json",
                   "--output", out, *[m.path for m in inputs.modules]]
            done = subprocess.run(cmd, cwd=inputs.repo, capture_output=True, timeout=600)
            report = Path(out) / "jscpd-report.json"
            if done.returncode != 0 or not report.is_file():
                logger.warning("jscpd failed (exit %s); using the line-window fallback", done.returncode)
                return None
            return parse_jscpd_report(json.loads(report.read_text(encoding="utf-8")), inputs.repo)
