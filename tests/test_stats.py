"""Statistics over drawn instances (owner, 2026-12-03: "statistically more robust than one-shots"): every rate with its
interval, a comparison of two models only through a paired test on the same instances."""
import math

import pytest

from ai_serve_benchmark import stats


def test_wilson_interval_known_values():
    lo, hi = stats.wilson(17, 20)
    assert math.isclose(lo, 0.640, abs_tol=0.005) and math.isclose(hi, 0.948, abs_tol=0.005)


@pytest.mark.parametrize("k,n", [(0, 5), (5, 5), (0, 1), (1, 1)])
def test_wilson_stays_inside_0_1_and_contains_the_rate(k, n):
    lo, hi = stats.wilson(k, n)
    assert 0.0 <= lo <= k / n <= hi <= 1.0


def test_wilson_without_attempts_says_nothing():
    assert stats.wilson(0, 0) == (0.0, 1.0)


def test_mcnemar_counts_only_the_disagreements():
    # 10 instances where only A passed, none where only B passed: A is better (p ~ 0.002)
    assert stats.mcnemar(10, 0) < 0.01
    # balanced disagreements: no difference
    assert stats.mcnemar(5, 5) == 1.0
    # no disagreement at all: nothing to tell apart
    assert stats.mcnemar(0, 0) == 1.0
    assert math.isclose(stats.mcnemar(6, 1), 0.125, abs_tol=1e-9)


def test_verdict_names_a_winner_only_when_the_test_says_so():
    assert stats.verdict(10, 0) == "A better"
    assert stats.verdict(0, 10) == "B better"
    assert stats.verdict(3, 1) == "not distinguishable"


def test_median_and_quartiles():
    assert stats.spread([3.0]) == (3.0, 3.0, 3.0)
    assert stats.spread([1.0, 2.0, 3.0, 4.0, 100.0])[1] == 3.0
    assert stats.spread([]) is None
