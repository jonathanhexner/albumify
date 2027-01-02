"""spec-123 R6: ``RateLimiter``, a sliding window per key (``sim_bench/utils/rate_limit.py``)."""
from __future__ import annotations

import pytest

from sim_bench.utils.rate_limit import RateLimiter


class FakeClock:
    def __init__(self):
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


class ut_RateLimiter:
    def test_allows_limit_calls_per_window_then_refuses(self):
        clock = FakeClock()
        rl = RateLimiter(3, 60, clock=clock)
        assert [rl.allow("a") for _ in range(4)] == [True, True, True, False]
        clock.t += 59.9
        assert rl.allow("a") is False
        clock.t += 0.2                           # the first three left the window
        assert [rl.allow("a") for _ in range(4)] == [True, True, True, False]

    def test_keys_are_independent(self):
        rl = RateLimiter(1, 60, clock=FakeClock())
        assert (rl.allow("a"), rl.allow("b"), rl.allow("a")) == (True, True, False)

    def test_a_refused_call_is_not_counted(self):
        clock = FakeClock()
        rl = RateLimiter(2, 10, clock=clock)
        rl.allow("k")
        clock.t += 5
        rl.allow("k")
        for _ in range(50):
            assert rl.allow("k") is False        # waiting while refused does not push the window
        clock.t += 5.1                           # the first call left; only the second is in the window
        assert rl.allow("k") is True

    def test_idle_keys_are_dropped(self):
        clock = FakeClock()
        rl = RateLimiter(5, 1, clock=clock)
        for i in range(500):
            rl.allow(f"guess-{i}")
        clock.t += 2
        for _ in range(1000):
            rl.allow("live")
        assert set(rl._calls) == {"live"}

    @pytest.mark.parametrize("limit,window", [(0, 60), (5, 0), (5, -1)])
    def test_bad_settings(self, limit, window):
        with pytest.raises(ValueError):
            RateLimiter(limit, window)
