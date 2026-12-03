"""Statistics for drawn instances: a rate with its Wilson interval, and McNemar's exact test for two models that ran
the same instances (only the instances where they disagree say anything about which one is better)."""
from __future__ import annotations

import math
import statistics
from typing import List, Optional, Sequence, Tuple

Z95 = 1.959963984540054
ALPHA = 0.05


def wilson(k: int, n: int, z: float = Z95) -> Tuple[float, float]:
    """95 % interval for a pass rate k/n; with n = 0 nothing is known."""
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar(only_a: int, only_b: int) -> float:
    """Exact two-sided p-value: `only_a` instances passed by A alone, `only_b` by B alone."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(only_a, only_b) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def verdict(only_a: int, only_b: int, alpha: float = ALPHA) -> str:
    if mcnemar(only_a, only_b) >= alpha:
        return "not distinguishable"
    return "A better" if only_a > only_b else "B better"


def spread(values: Sequence[float]) -> Optional[Tuple[float, float, float]]:
    """(first quartile, median, third quartile); a single value is all three."""
    vals: List[float] = sorted(values)
    if not vals:
        return None
    if len(vals) == 1:
        return vals[0], vals[0], vals[0]
    q1, med, q3 = statistics.quantiles(vals, n=4, method="inclusive")
    return q1, med, q3
