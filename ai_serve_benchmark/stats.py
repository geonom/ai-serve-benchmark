"""How much a result can be trusted. Twelve runs per level are few, so every figure gets a range, and two models
count as different only when their difference is larger than what the runs' own scatter explains.

- wilson(k, n): the range in which a level's true share of solved runs lies (95 %), from k solved of n.
- score_range(levels): a dimension's score (the sum of its levels' shares) with a range, by drawing the runs anew
  with replacement. Run k is the same case on every level, so whole runs are drawn, not single answers.
- difference(a, b): the same for the difference of two models on the same runs (paired: both saw the same cases).
- pull(attempts, field, values): for a choice among places (which application to invite), how often each place was
  chosen against how often it was right -- a tendency towards a place shows there.
- mcnemar(b, c), paired(a, b): two result sets run by run (same task, case and seed); only the pairs that came out
  differently count, and the exact McNemar test says whether their split is more than chance.

Everything is drawn from a fixed seed: the same result file gives the same ranges on every machine."""
from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional, Sequence, Tuple

DRAWS = 2000
Z = 1.96


def wilson(k: int, n: int, z: float = Z) -> Tuple[float, float]:
    if n <= 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    # at the edges the bound is the observed share itself (rounding must not push it past)
    return (0.0 if k == 0 else max(0.0, mid - half)), (1.0 if k == n else min(1.0, mid + half))


def mcnemar(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value: b pairs solved only by one side, c only by the other. Under "no difference"
    each such pair is a coin toss, so the smaller count is binomial(b + c, 1/2)."""
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def paired(a: Dict[Any, bool], b: Dict[Any, bool]) -> Dict[str, Any]:
    """a, b: (task, case, seed) -> solved. Compares the keys both have; by_task per task (the key's first part)."""
    keys = sorted(set(a) & set(b), key=repr)
    only_a = [k for k in keys if a[k] and not b[k]]
    only_b = [k for k in keys if b[k] and not a[k]]
    by_task: Dict[Any, Dict[str, int]] = {}
    for k in keys:
        t = by_task.setdefault(k[0], {"only_a": 0, "only_b": 0, "pairs": 0})
        t["pairs"] += 1
        t["only_a"] += a[k] and not b[k]
        t["only_b"] += b[k] and not a[k]
    n, solved_a, solved_b = len(keys), sum(a[k] for k in keys), sum(b[k] for k in keys)
    return {"pairs": n, "solved_a": solved_a, "solved_b": solved_b,
            "ci_a": wilson(solved_a, n), "ci_b": wilson(solved_b, n),
            "only_a": len(only_a), "only_b": len(only_b), "p": mcnemar(len(only_a), len(only_b)),
            "unpaired_a": len(a) - n, "unpaired_b": len(b) - n, "by_task": by_task}


def by_seed(levels: Sequence[Sequence[Dict[str, Any]]]) -> Dict[int, List[bool]]:
    """seed -> solved or not on each level; a run that has no answer on a level (server error) is left out there."""
    out: Dict[int, List[Any]] = {}
    for i, attempts in enumerate(levels):
        for a in attempts:
            if "error" in a:
                continue
            out.setdefault(a.get("seed", 1), [None] * len(levels))[i] = bool(a.get("passed"))
    return out


def _score(rows: Sequence[Sequence[Any]], n_levels: int) -> float:
    total = 0.0
    for i in range(n_levels):
        col = [row[i] for row in rows if row[i] is not None]
        total += sum(col) / len(col) if col else 0.0
    return total


def _percentiles(values: List[float]) -> Tuple[float, float]:
    values.sort()
    return values[int(0.025 * (len(values) - 1))], values[int(math.ceil(0.975 * (len(values) - 1)))]


def score_range(levels: Sequence[Sequence[Dict[str, Any]]], draws: int = DRAWS) -> Dict[str, float]:
    runs = by_seed(levels)
    rows, n = [runs[s] for s in sorted(runs)], len(levels)
    if not rows:
        return {"score": 0.0, "low": 0.0, "high": float(n)}
    rng = random.Random("ai-serve-benchmark:range")
    drawn = [_score([rows[rng.randrange(len(rows))] for _ in rows], n) for _ in range(draws)]
    low, high = _percentiles(drawn)
    return {"score": round(_score(rows, n), 3), "low": round(low, 3), "high": round(high, 3)}


def difference(a: Sequence[Sequence[Dict[str, Any]]], b: Sequence[Sequence[Dict[str, Any]]],
               draws: int = DRAWS) -> Dict[str, Any]:
    """a minus b on the runs both have. `clear` says whether the range of the difference leaves out zero."""
    ra, rb = by_seed(a), by_seed(b)
    seeds, n = sorted(set(ra) & set(rb)), len(a)
    if not seeds:
        return {"difference": 0.0, "low": -float(n), "high": float(n), "clear": False, "runs": 0}
    rng = random.Random("ai-serve-benchmark:difference")
    drawn = []
    for _ in range(draws):
        pick = [seeds[rng.randrange(len(seeds))] for _ in seeds]
        drawn.append(_score([ra[s] for s in pick], n) - _score([rb[s] for s in pick], n))
    low, high = _percentiles(drawn)
    diff = _score([ra[s] for s in seeds], n) - _score([rb[s] for s in seeds], n)
    return {"difference": round(diff, 3), "low": round(low, 3), "high": round(high, 3),
            "clear": low > 0 or high < 0, "runs": len(seeds)}


def pull(attempts: Sequence[Dict[str, Any]], field: str, values: Sequence[str]) -> Dict[str, Dict[str, int]]:
    """For each value: how often it was the right answer, how often it was given, how often given wrongly."""
    out = {v: {"right": 0, "chosen": 0, "wrongly": 0} for v in values}
    for a in attempts:
        for f in a.get("fields") or []:
            if f.get("field") != field:
                continue
            want, got = f.get("expected"), f.get("got")
            if want in out:
                out[want]["right"] += 1
            if got in out:
                out[got]["chosen"] += 1
                out[got]["wrongly"] += got != want
    return out


def dominated(rows: Sequence[Tuple[str, float, Sequence[Optional[float]]]]) -> Dict[str, List[str]]:
    """rows: (name, gain, costs). For each name those that dominate it: at least as much gain at no higher cost of
    any kind, and better in at least one of them. A cost that is not known for one of the two is left out of their
    comparison. Who is dominated by nobody is on the Pareto front: no other is better in everything."""
    out: Dict[str, List[str]] = {}
    for name, gain, costs in rows:
        out[name] = []
        for other, g2, c2 in rows:
            if other == name:
                continue
            pairs = [(a, b) for a, b in zip(c2, costs) if a is not None and b is not None]
            if g2 >= gain and all(a <= b for a, b in pairs) and (g2 > gain or any(a < b for a, b in pairs)):
                out[name].append(other)
    return out


# --- hand-written cases: a fixed case asked several times ----------------------------------------------------------

def stability(cases: Sequence[Sequence[bool]]) -> Tuple[int, int, int]:
    """(always, sometimes, never): in how many cases every run was solved, some, none. Two models with the same
    share differ in this: one knows a case or does not, the other is right by chance."""
    always = sum(1 for c in cases if c and all(c))
    never = sum(1 for c in cases if c and not any(c))
    return always, sum(1 for c in cases if c) - always - never, never


def _drawn_share(cases: Sequence[Sequence[bool]], rng: random.Random) -> float:
    total = sum(len(c) for c in cases)
    return sum(sum(c[rng.randrange(len(c))] for _ in c) for c in cases if c) / total if total else 0.0


def case_range(cases: Sequence[Sequence[bool]], draws: int = DRAWS) -> Dict[str, float]:
    """The share of runs solved and the range it takes when each case's runs are drawn anew -- the cases stay,
    only the chance within a case varies. A model that solves each case always or never has no range at all."""
    total = sum(len(c) for c in cases)
    if not total:
        return {"share": 0.0, "low": 0.0, "high": 1.0}
    rng = random.Random("ai-serve-benchmark:case-range")
    low, high = _percentiles([_drawn_share(cases, rng) for _ in range(draws)])
    return {"share": round(sum(sum(c) for c in cases) / total, 4), "low": round(low, 4), "high": round(high, 4)}


def case_difference(a: Sequence[Sequence[bool]], b: Sequence[Sequence[bool]], draws: int = DRAWS) -> Dict[str, Any]:
    """Share of a minus share of b on the same cases, with the range the difference takes when each case's runs are
    drawn anew for both; `clear` when that range stays on one side of zero."""
    rng = random.Random("ai-serve-benchmark:case-difference")
    low, high = _percentiles([_drawn_share(a, rng) - _drawn_share(b, rng) for _ in range(draws)])
    na, nb = sum(len(c) for c in a) or 1, sum(len(c) for c in b) or 1
    diff = sum(sum(c) for c in a) / na - sum(sum(c) for c in b) / nb
    return {"difference": round(diff, 4), "low": round(low, 4), "high": round(high, 4),
            "clear": (low > 0 or high < 0) or (low == high == diff and diff != 0)}
