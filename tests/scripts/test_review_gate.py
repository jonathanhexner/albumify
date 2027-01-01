"""spec-126: ``scripts/review_gate.py`` scores changed modules. Fixture modules with known findings
(``tests/scripts/fixtures/review_gate/``) and throwaway git repos in a temp folder; no network, no npx."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from scripts.review_gate import GateResult, ReviewGate, main
from scripts.review_gate_lib.changed_files import ChangedFiles
from scripts.review_gate_lib.complexity import ComplexityCheck
from scripts.review_gate_lib.duplicates import DuplicateCheck, parse_jscpd_report
from scripts.review_gate_lib.exceptions import ExceptionCheck
from scripts.review_gate_lib.leaks import LeakCheck, read_report
from scripts.review_gate_lib.model import FAIL, INFO, WARN, CheckInputs, Finding, GateInputs, ModuleFile
from scripts.review_gate_lib.scorecard import ScorecardInputs, ScorecardWriter
from scripts.review_gate_lib.size import SizeCheck
from scripts.review_gate_lib.telemetry import TelemetryCheck
from scripts.review_gate_lib.typescript import TypeScriptCheck

FIXTURES = Path(__file__).parent / "fixtures" / "review_gate"


def _fixture(name: str, path: str = "", base_text: str = "") -> ModuleFile:
    lang = "ts" if name.endswith(".ts") else "py"
    return ModuleFile(path=path or f"pkg/{name}", lang=lang, text=(FIXTURES / name).read_text(encoding="utf-8"),
                      base_text=base_text)


def _inputs(*modules: ModuleFile, repo: Path = FIXTURES) -> CheckInputs:
    return CheckInputs(repo=repo, modules=list(modules))


def _messages(findings, severity=None):
    return sorted(f.message for f in findings if severity is None or f.severity == severity)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args], cwd=repo, check=True,
                   capture_output=True)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    (r / "pkg").mkdir(parents=True)
    _git(r, "init", "-q", "-b", "main")
    (r / "pkg" / "old.py").write_text("x = 1\n", encoding="utf-8")
    (r / "pkg" / "same.py").write_text("y = 1\n", encoding="utf-8")
    _git(r, "add", ".")
    _git(r, "commit", "-q", "-m", "base")
    _git(r, "checkout", "-q", "-b", "feature")
    return r


class ut_ChangedFiles:
    def test_changed_files_since_base(self, repo):
        (repo / "pkg" / "old.py").write_text("x = 2\n", encoding="utf-8")
        (repo / "pkg" / "new.py").write_text("z = 1\n", encoding="utf-8")
        (repo / "web").mkdir()
        (repo / "web" / "page.tsx").write_text("export const a = 1;\n", encoding="utf-8")
        (repo / "tests").mkdir()
        (repo / "tests" / "test_x.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
        (repo / "notes.md").write_text("not code\n", encoding="utf-8")
        (repo / "pkg" / "café.py").write_text("c = 1\n", encoding="utf-8")   # git must not quote the name
        _git(repo, "add", "pkg/old.py")
        _git(repo, "commit", "-q", "-m", "change old")            # committed + untracked new files

        modules = ChangedFiles().calc(GateInputs(repo=repo, base="main"))
        assert [m.path for m in modules] == ["pkg/café.py", "pkg/new.py", "pkg/old.py", "web/page.tsx"]
        old = next(m for m in modules if m.path == "pkg/old.py")
        assert old.base_text == "x = 1\n" and old.text == "x = 2\n"
        assert next(m for m in modules if m.path == "pkg/new.py").base_text == ""

        with_tests = ChangedFiles().calc(GateInputs(repo=repo, base="main", include_tests=True))
        assert "tests/test_x.py" in [m.path for m in with_tests]

        up_to_head = ChangedFiles().calc(GateInputs(repo=repo, base="main", head="HEAD"))
        assert [m.path for m in up_to_head] == ["pkg/old.py"]     # only what is committed


class ut_Complexity:
    def test_complexity_and_nesting(self):
        out = ComplexityCheck().calc(_inputs(_fixture("complex_mod.py")))
        fails = _messages(out.findings, FAIL)
        assert fails == ["branchy: cyclomatic complexity 11 (limit 10)", "deep: nesting depth 4 (limit 3)"]
        assert _messages(out.findings, WARN) == [
            "many: 5 parameters (limit 4); group them in a typed request object"]
        assert out.metrics["pkg/complex_mod.py"] == {"max_cc": "11", "max_nest": "4"}

    def test_each_method_and_closure_is_scored_once(self):
        body = [line for i in range(11) for line in (f"        if x == {i}:", f"            return {i}")]
        text = "\n".join(["class A:", "    def m(self, x):", *body, "        return 0", "", "",
                          "def outer():", "    def inner(x):", *body, "        return 0", "    return inner", ""])
        out = ComplexityCheck().calc(_inputs(ModuleFile("pkg/m.py", "py", text)))
        assert _messages(out.findings, FAIL) == ["A.m: cyclomatic complexity 12 (limit 10)",
                                                 "inner: cyclomatic complexity 12 (limit 10)"]


class ut_Exceptions:
    def test_swallowed_exceptions(self):
        out = ExceptionCheck().calc(_inputs(_fixture("excepts_mod.py")))
        by_line = {(f.line, f.severity) for f in out.findings}
        assert by_line == {(10, FAIL), (17, FAIL), (24, WARN)}    # bare, pass, log-only
        assert out.metrics["pkg/excepts_mod.py"]["try"] == "5 (3)"

    def test_many_try_blocks_warn(self):
        text = "".join(f"def f{i}():\n    try:\n        return 1\n    except ValueError:\n        return 0\n"
                       for i in range(6))
        out = ExceptionCheck().calc(_inputs(ModuleFile("pkg/t.py", "py", text)))
        assert [f.severity for f in out.findings] == [WARN]


class ut_Size:
    def test_module_size_rules(self):
        long_text = "\n".join(f"v{i} = {i}" for i in range(301)) + "\n"
        justified = '"""Big table.\n\nSize note: one lookup table, splitting it would scatter it."""\n' + long_text
        step = "\n".join(f"s{i} = {i}" for i in range(81)) + "\n"
        modules = [ModuleFile("pkg/long.py", "py", long_text), ModuleFile("pkg/justified.py", "py", justified),
                   ModuleFile("sim_bench/pipeline/steps/fat_step.py", "py", step),
                   ModuleFile("sim_bench/pipeline/steps/configs/fat_config.py", "py", step)]
        out = SizeCheck().calc(_inputs(*modules))
        assert {(f.path, f.message) for f in out.findings} == {
            ("pkg/long.py", "module has 301 source lines (limit 300)"),
            ("sim_bench/pipeline/steps/fat_step.py", "pipeline step file has 81 source lines (limit 80)")}
        assert out.metrics["pkg/justified.py"]["sloc"] == "301"          # the docstring is not counted


class ut_TypeScript:
    def test_typescript_scan(self):
        out = TypeScriptCheck().calc(_inputs(_fixture("nested.ts")))
        assert {(f.severity, f.line, f.message) for f in out.findings} == {
            (FAIL, 8, "control nesting depth 4 (limit 3)"),
            (FAIL, 18, "empty catch block: the error disappears")}
        assert out.metrics["pkg/nested.ts"] == {"max_nest": "4", "max_cc": "n/a", "try": "1 (1)"}


class ut_Duplicates:
    def test_duplicates_fallback_py_and_ts(self):
        modules = [_fixture(n) for n in ("dup_a.py", "dup_b.py", "dup_a.ts", "dup_b.ts", "complex_mod.py")]
        out = DuplicateCheck(use_jscpd=False).calc(_inputs(*modules))
        pairs = {(f.path, f.message) for f in out.findings}
        assert pairs == {("pkg/dup_a.py", "12-line block repeated at pkg/dup_b.py:3"),
                         ("pkg/dup_b.py", "12-line block repeated at pkg/dup_a.py:3"),
                         ("pkg/dup_a.ts", "12-line block repeated at pkg/dup_b.ts:3"),
                         ("pkg/dup_b.ts", "12-line block repeated at pkg/dup_a.ts:3")}
        assert out.metrics["pkg/complex_mod.py"]["dup_lines"] == "0"

    def test_block_under_threshold_is_not_reported(self):
        modules = [_fixture("dup_a.py"), _fixture("dup_b.py")]
        assert DuplicateCheck(use_jscpd=False, min_lines=13).calc(_inputs(*modules)).findings == []

    def test_jscpd_report_is_parsed(self, tmp_path):
        report = {"duplicates": [{"format": "python", "lines": 14,
                                  "firstFile": {"name": str(tmp_path / "pkg" / "a.py"), "start": 3, "end": 16},
                                  "secondFile": {"name": "pkg/b.py", "start": 10, "end": 23}}]}
        [block] = parse_jscpd_report(report, tmp_path)
        assert block.first == ("pkg/a.py", 3, 16) and block.second == ("pkg/b.py", 10, 23) and block.lines == 14


class ut_Leaks:
    def test_leak_contract_break(self, tmp_path):
        for pkg in ("gen", "dom"):
            (tmp_path / pkg).mkdir()
            (tmp_path / pkg / "__init__.py").write_text("", encoding="utf-8")
        (tmp_path / "dom" / "people.py").write_text("PEOPLE = 1\n", encoding="utf-8")
        (tmp_path / "gen" / "store.py").write_text("import os\nfrom dom.people import PEOPLE\n", encoding="utf-8")
        (tmp_path / "gen" / "old.py").write_text("import dom.people\n", encoding="utf-8")
        (tmp_path / "pyproject.toml").write_text(
            '[tool.importlinter]\nroot_packages = ["gen", "dom"]\n\n[[tool.importlinter.contracts]]\n'
            'name = "gen is generic"\ntype = "forbidden"\nsource_modules = ["gen"]\nforbidden_modules = ["dom"]\n'
            'allow_indirect_imports = true\n', encoding="utf-8")
        changed = ModuleFile("gen/store.py", "py", (tmp_path / "gen" / "store.py").read_text(encoding="utf-8"))
        out = LeakCheck().calc(_inputs(changed, repo=tmp_path))
        assert {(f.path, f.severity, f.line) for f in out.findings} == {("gen/store.py", FAIL, 2),
                                                                         ("gen/old.py", INFO, 1)}
        assert "gen is generic" in out.findings[0].message
        assert out.metrics["gen/store.py"]["leaks"] == "1"


    def test_unreadable_report_with_broken_contracts_warns(self):
        new_format = "Contracts: 2 kept, 1 broken.\n\nsome.module => other.module at line 3\n"
        assert read_report(new_format) == ([], "import-linter reports 1 broken contracts but no import line could "
                                               "be read; run lint-imports by hand")
        assert read_report("Contracts: 3 kept, 0 broken.\n") == ([], "")


class ut_Telemetry:
    def test_telemetry_new_vs_existing_boundary(self):
        base = "def create_app(app):\n    @app.get('/v1/albums/{job_id}')\n    def get_album(job_id):\n        pass\n"
        out = TelemetryCheck().calc(_inputs(_fixture("boundaries_mod.py", base_text=base)))
        found = {(f.severity, f.message) for f in out.findings}
        assert found == {
            (WARN, "existing route create_app.get_album: no start/end, error, id log"),
            (FAIL, "new modal run_job: no start/end, error, id log"),
            (FAIL, "new job handler handle_retry: no error, id log")}
        assert out.metrics["pkg/boundaries_mod.py"]["telemetry"] == "2/5"      # /health returns a literal: covered

    def test_routes_are_covered_by_an_installed_request_logger(self):
        text = "\n".join(["def create_app(app):", "    install_boundary_logging(app)", "",
                          "    @app.get('/v1/albums')", "    def list_albums():", "        pass", "",
                          "    @app.function()", "    def run_job(job_id):", "        pass", ""])
        out = TelemetryCheck().calc(_inputs(ModuleFile("pkg/api.py", "py", text)))
        assert _messages(out.findings) == ["new modal create_app.run_job: no start/end, error, id log"]
        assert out.metrics["pkg/api.py"]["telemetry"] == "1/2"

    def test_lookalike_names_are_not_routes_or_ids(self):
        text = "\n".join(["import logging", "logger = logging.getLogger(__name__)", "", "",
                          "@mapper.get('/x')", "def not_a_route():", "    pass", "", "",
                          "def handle_check(valid):", "    logger.info('start %s', valid)", "    logger.info('end')",
                          "    logger.error('bad %s', valid)", ""])
        out = TelemetryCheck().calc(_inputs(ModuleFile("pkg/look.py", "py", text)))
        assert _messages(out.findings) == ["new job handler handle_check: no id log"]

    def test_pipeline_steps_are_covered_by_the_executor(self):
        step = ModuleFile("sim_bench/pipeline/steps/some_step.py", "py", "def handle_x(job_id):\n    pass\n")
        out = TelemetryCheck().calc(_inputs(step))
        assert out.findings == [] and out.metrics[step.path]["telemetry"] == "executor"


class ut_Scorecard:
    def test_scorecard_has_solid_rows_and_is_ascii(self):
        modules = [ModuleFile("pkg/a.py", "py", ""), ModuleFile("pkg/b.ts", "ts", "")]
        findings = [Finding("pkg/a.py", "size", FAIL, 1, "module has 301 source lines — too big"),
                    Finding("pkg/other.py", "leak", INFO, 4, "imports dom")]
        md = ScorecardWriter().calc(ScorecardInputs(modules, findings, {"pkg/a.py": {"sloc": "301"}}))
        md.encode("ascii")                                          # raises if anything non-ASCII slipped in
        assert "Verdict: **FAIL** - 1 FAIL, 0 WARN, 0 INFO" in md
        assert "| `pkg/a.py` | 301 | - | - | - | - | - | - | 1 | 0 | FAIL |" in md
        assert "| `pkg/a.py` | _ | _ | _ | _ | _ | _ |" in md and "| `pkg/b.ts` | _ | _ | _ | _ | _ | _ |" in md
        assert "- INFO [leak] `pkg/other.py:4` imports dom" in md.split("## Outside")[1]


class ut_ReviewGate:
    def test_exit_code_follows_fails(self, repo, capsys):
        (repo / "pkg" / "new.py").write_text("def f():\n    try:\n        return 1\n    except:\n        return 0\n",
                                             encoding="utf-8")
        result = ReviewGate(checks=[ExceptionCheck()]).calc(GateInputs(repo=repo))
        assert isinstance(result, GateResult) and result.exit_code == 1
        (repo / "pkg" / "new.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        assert ReviewGate(checks=[ExceptionCheck()]).calc(GateInputs(repo=repo)).exit_code == 0

    def test_cli_writes_scorecard_and_prints_ascii(self, repo, tmp_path, capsys):
        (repo / "pkg" / "new.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        out = tmp_path / "card.md"
        code = main(["--repo", str(repo), "--out", str(out)])
        printed = capsys.readouterr().out
        printed.encode("ascii")
        assert "## SOLID" in out.read_text(encoding="ascii") and "verdict:" in printed
        assert code == int("verdict: FAIL" in printed)
