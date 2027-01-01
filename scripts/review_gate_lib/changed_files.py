"""Which Python / TypeScript files changed since the merge base with a base ref (spec-126 R1)."""
from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import List, Optional

from scripts.review_gate_lib.model import GateInputs, ModuleFile

logger = logging.getLogger(__name__)

LANG_BY_SUFFIX = {".py": "py", ".ts": "ts", ".tsx": "ts"}
EXCLUDED_PREFIXES = ("specs/", "reports/", "notebooks/", "archive/", "scripts/archive/", "design_drafts/",
                     "face_cluster_legacy/")
TEST_PREFIXES = ("tests/",)


def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, check=check)
    return done.stdout.decode("utf-8", errors="replace")


class ChangedFiles:
    """``calc(inputs)`` -> the changed modules with their current and merge-base text.

    Without ``inputs.head`` the working tree counts: committed, uncommitted and untracked changes.
    With ``inputs.head`` only ``merge-base..head`` counts and the text is read from that commit.
    """

    def calc(self, inputs: GateInputs) -> List[ModuleFile]:
        merge_base = git(inputs.repo, "merge-base", inputs.base, inputs.head or "HEAD").strip()
        paths = self._paths(inputs, merge_base)
        skip = EXCLUDED_PREFIXES + (() if inputs.include_tests else TEST_PREFIXES)
        kept = [p for p in paths if Path(p).suffix in LANG_BY_SUFFIX and not p.startswith(skip)
                and "node_modules/" not in p]
        logger.info("review gate: %d changed modules since %s (%s)", len(kept), inputs.base, merge_base[:10])
        return [self._module(inputs, merge_base, p) for p in sorted(set(kept))]

    def _paths(self, inputs: GateInputs, merge_base: str) -> List[str]:
        if inputs.head:
            return git(inputs.repo, "diff", "--name-only", "--diff-filter=d", merge_base, inputs.head).splitlines()
        tracked = git(inputs.repo, "diff", "--name-only", "--diff-filter=d", merge_base).splitlines()
        untracked = git(inputs.repo, "ls-files", "--others", "--exclude-standard").splitlines()
        return tracked + untracked

    def _module(self, inputs: GateInputs, merge_base: str, path: str) -> ModuleFile:
        text = self._read(inputs, path)
        base_text = git(inputs.repo, "show", f"{merge_base}:{path}", check=False)
        return ModuleFile(path=path, lang=LANG_BY_SUFFIX[Path(path).suffix], text=text, base_text=base_text)

    @staticmethod
    def _read(inputs: GateInputs, path: str) -> str:
        if inputs.head:
            return git(inputs.repo, "show", f"{inputs.head}:{path}")
        return (inputs.repo / path).read_text(encoding="utf-8", errors="replace")


def module_name(path: str) -> Optional[str]:
    """``sim_bench/storage/database.py`` -> ``sim_bench.storage.database`` (package ``__init__`` -> the package)."""
    if not path.endswith(".py"):
        return None
    parts = path[:-3].split("/")
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
