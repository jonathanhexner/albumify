"""SIGHTING-164 guard: no scheduled Modal function runs more often than every 10 minutes.

Neon only suspends after 5 min with no queries and bills every awake hour; a ``dispatch`` every 30 s kept it awake
24/7 and used up the free quota with no users. Every scheduled function in ``modal_app.py`` either touches the
database or could start to, so the rule covers them all. Read from the source (ast), so Modal need not be imported.
"""
from __future__ import annotations

import ast
from pathlib import Path

MODAL_APP = Path(__file__).resolve().parents[2] / "sim_bench" / "serving" / "modal_app.py"
MIN_PERIOD_S = 600
UNIT_S = {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800}


def _schedules():
    """(function name, schedule call) for every decorated function with a ``schedule=`` keyword."""
    out = []
    for node in ast.walk(ast.parse(MODAL_APP.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.FunctionDef):
            continue
        for dec in node.decorator_list:
            if isinstance(dec, ast.Call):
                out += [(node.name, kw.value) for kw in dec.keywords if kw.arg == "schedule"]
    return out


def _period_s(call: ast.Call) -> float:
    return sum(UNIT_S[kw.arg] * ast.literal_eval(kw.value) for kw in call.keywords)


def test_every_schedule_is_at_least_10_minutes():
    found = _schedules()
    assert found, "no schedules found: the parser no longer matches modal_app.py"
    for name, call in found:
        kind = call.func.attr if isinstance(call.func, ast.Attribute) else ""
        if kind == "Period":
            assert _period_s(call) >= MIN_PERIOD_S, f"{name}: every {_period_s(call):.0f} s keeps Neon awake"
        elif kind == "Cron":
            minute = ast.literal_eval(call.args[0]).split()[0]
            assert minute.isdigit(), f"{name}: cron minute {minute!r} runs more than once an hour"
        else:
            raise AssertionError(f"{name}: unknown schedule {ast.dump(call)}")


def test_the_queue_watcher_has_no_clock():
    """watch_queue is started by uploads; only the daily sweep is scheduled."""
    by_name = dict(_schedules())
    assert "watch_queue" not in by_name and "dispatch" not in by_name
    assert _period_s(by_name["sweep_queue"]) == 86400


def test_the_clean_up_runs_once_a_day_and_the_api_has_no_clock():
    """spec-120 W7: retention + purge in one daily ``sweep``; the public API wakes Neon only on requests."""
    by_name = dict(_schedules())
    assert _period_s(by_name["sweep"]) == 86400
    assert "public_api" not in by_name
