"""How much a result can be trusted: ranges for few runs, and when two models really differ."""
from ai_serve_benchmark import stats as S


def attempts(passed, start=1):
    return [{"seed": start + i, "passed": bool(p)} for i, p in enumerate(passed)]


def test_wilson_is_wide_for_twelve_runs_and_stays_inside_zero_and_one():
    low, high = S.wilson(6, 12)
    assert 0.25 < low < 0.30 and 0.70 < high < 0.75           # 6 of 12 says little more than "between 1/4 and 3/4"
    assert S.wilson(0, 12)[0] == 0.0 and 0.2 < S.wilson(0, 12)[1] < 0.3
    assert S.wilson(12, 12)[1] == 1.0 and 0.7 < S.wilson(12, 12)[0] < 0.8
    assert S.wilson(0, 0) == (0.0, 1.0)
    narrow = S.wilson(60, 120)
    assert narrow[1] - narrow[0] < (high - low) / 2             # ten times the runs: far narrower


def test_a_dimensions_score_is_the_sum_of_its_levels_with_a_range_around_it():
    levels = [attempts([1] * 12), attempts([1] * 6 + [0] * 6), attempts([0] * 12)]
    r = S.score_range(levels)
    assert r["score"] == 1.5 and r["low"] < 1.5 < r["high"] and 1.0 <= r["low"] and r["high"] <= 2.0
    assert S.score_range(levels) == r                            # a fixed seed: the same file, the same range
    sure = S.score_range([attempts([1] * 12)] * 3)
    assert sure == {"score": 3.0, "low": 3.0, "high": 3.0}
    assert S.score_range([[], [], []]) == {"score": 0.0, "low": 0.0, "high": 3.0}


def test_a_run_without_an_answer_is_left_out_not_counted_as_wrong():
    level = attempts([1] * 11) + [{"seed": 12, "error": "connection refused"}]
    assert S.score_range([level])["score"] == 1.0


def test_two_models_differ_only_beyond_the_scatter_of_their_runs():
    strong = [attempts([1] * 12), attempts([1] * 11 + [0]), attempts([1] * 9 + [0] * 3)]
    weak = [attempts([1] * 10 + [0] * 2), attempts([0] * 10 + [1] * 2), attempts([0] * 12)]
    d = S.difference(strong, weak)
    assert d["clear"] and d["low"] > 0 and d["runs"] == 12 and abs(d["difference"] - 1.667) < 0.01
    near = [attempts([1] * 12), attempts([1] * 10 + [0] * 2), attempts([1] * 9 + [0] * 3)]
    d = S.difference(strong, near)
    assert not d["clear"] and d["low"] <= 0 <= d["high"]         # one run more or less is no finding
    back = S.difference(weak, strong)
    assert back["clear"] and back["high"] < 0
    assert S.difference(strong, [[], [], []])["runs"] == 0


def test_a_tendency_towards_a_place_shows_in_what_was_chosen_wrongly():
    def a(want, got):
        return {"fields": [{"field": "einladen", "expected": want, "got": got}, {"field": "fehlt", "expected": 1}]}
    seen = [a("A", "A"), a("B", "A"), a("C", "A"), a("B", "B"), a("C", "C"), a("A", "<missing>")]
    p = S.pull(seen, "einladen", "ABC")
    assert p["A"] == {"right": 2, "chosen": 3, "wrongly": 2} and p["B"] == {"right": 2, "chosen": 1, "wrongly": 0}
    assert p["C"]["chosen"] == 1
