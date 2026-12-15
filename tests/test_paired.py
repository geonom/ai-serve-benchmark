"""Two quick-test result sets compared run by run: the same task, the same case and the same sampling seed on both
sides. Only the pairs that came out differently say anything about which side is better; the exact McNemar test
says whether their split is more than chance."""
import json

from ai_serve_benchmark import paired as P
from ai_serve_benchmark import stats as S


def result(items, model="m"):
    """items: {(dim, item id): [passed, ...]} with seeds 1.. ; None stands for a run without an answer."""
    dims = {}
    for (dim, iid), runs in items.items():
        attempts = [{"seed": i + 1, "error": "timeout"} if p is None else {"seed": i + 1, "passed": bool(p)}
                    for i, p in enumerate(runs)]
        dims.setdefault(dim, {"items": {}})["items"][iid] = {"attempts": attempts}
    return {"model": model, "dimensions": dims}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# --- pure statistics -----------------------------------------------------------------------------------------------

def test_mcnemar_exact_p_against_known_values():
    assert S.mcnemar(0, 0) == 1.0
    assert abs(S.mcnemar(10, 5) - 0.3018) < 0.0005          # 2 * P(X <= 5), X ~ Bin(15, 1/2)
    assert S.mcnemar(5, 10) == S.mcnemar(10, 5)
    assert abs(S.mcnemar(1, 0) - 1.0) < 1e-12
    assert abs(S.mcnemar(6, 0) - 0.03125) < 1e-12            # 2 / 2**6
    assert S.mcnemar(3, 3) == 1.0                            # capped at 1


def test_with_about_twenty_differing_pairs_a_split_of_15_to_5_is_shown_and_14_to_6_is_not():
    # what METHOD.md says about 215 runs: a difference of 10 runs, about 5 percentage points, is what it can show
    assert S.mcnemar(15, 5) < 0.05 <= S.mcnemar(14, 6)
    assert 0.04 < 10 / 215 < 0.05


def test_wilson_bounds_against_known_values():
    low, high = S.wilson(181, 215)
    assert abs(low - 0.7871) < 0.001 and abs(high - 0.8846) < 0.001
    low, high = S.wilson(5, 10)
    assert abs(low - 0.2366) < 0.001 and abs(high - 0.7634) < 0.001


def test_paired_counts_only_keys_both_sides_have():
    a = {("x", "1", 1): True, ("x", "1", 2): True, ("x", "2", 1): False, ("y", "1", 1): True, ("y", "9", 1): True}
    b = {("x", "1", 1): True, ("x", "1", 2): False, ("x", "2", 1): True, ("y", "1", 1): True, ("z", "1", 1): False}
    r = S.paired(a, b)
    assert r["pairs"] == 4 and r["solved_a"] == 3 and r["solved_b"] == 3
    assert r["only_a"] == 1 and r["only_b"] == 1
    assert r["unpaired_a"] == 1 and r["unpaired_b"] == 1
    assert r["by_task"] == {"x": {"only_a": 1, "only_b": 1, "pairs": 3}, "y": {"only_a": 0, "only_b": 0, "pairs": 1}}
    assert r["p"] == 1.0


def test_the_verdict_never_says_more_than_the_test():
    assert P.verdict({"p": 0.302, "only_a": 10, "only_b": 5}, "Q3", "Q8") == "no difference the test can show"
    assert P.verdict({"p": 0.05, "only_a": 15, "only_b": 5}, "Q3", "Q8") == "no difference the test can show"
    assert P.verdict({"p": 0.04, "only_a": 15, "only_b": 5}, "Q3", "Q8") == "Q3 solved more runs than Q8 (p = 0.04)"
    assert P.verdict({"p": 0.001, "only_a": 0, "only_b": 12}, "Q3", "Q8") == "Q8 solved more runs than Q3 (p = 0.001)"


# --- reading result files ------------------------------------------------------------------------------------------

def test_runs_are_keyed_by_task_case_and_seed_and_runs_without_answer_are_left_out(tmp_path):
    f = write(tmp_path / "a.json", result({("docs", "d1"): [1, 0, None]}))
    assert P.runs([str(f)]) == {("docs", "d1", 1): True, ("docs", "d1", 2): False}


def test_a_run_split_over_several_files_is_merged_from_a_folder_or_a_glob(tmp_path):
    write(tmp_path / "A" / "part1.json", result({("docs", "d1"): [1, 1]}))
    write(tmp_path / "A" / "part2.json", result({("tables", "t1"): [0, 1]}))
    write(tmp_path / "A" / "notes.txt", {"not": "a result"})
    want = {("docs", "d1", 1): True, ("docs", "d1", 2): True, ("tables", "t1", 1): False, ("tables", "t1", 2): True}
    assert P.runs([str(tmp_path / "A")]) == want
    assert P.runs([str(tmp_path / "A" / "*.json")]) == want
    assert P.runs([str(tmp_path / "A" / "part1.json"), str(tmp_path / "A" / "part2.json")]) == want


def test_files_that_are_not_quick_test_results_are_skipped(tmp_path):
    write(tmp_path / "A" / "speed.json", {"model": "m", "fills": []})
    write(tmp_path / "A" / "r.json", result({("docs", "d1"): [1]}))
    assert P.runs([str(tmp_path / "A")]) == {("docs", "d1", 1): True}


def test_compare_two_sides_end_to_end(tmp_path):
    write(tmp_path / "A" / "r.json", result({("docs", "d1"): [1, 1, 1, None], ("tables", "t1"): [1, 0, 1]}))
    write(tmp_path / "B" / "r1.json", result({("docs", "d1"): [1, 0, 0, 1]}))
    write(tmp_path / "B" / "r2.json", result({("tables", "t1"): [1, 0, 1], ("game", "g1"): [1]}))
    r = P.compare([str(tmp_path / "A")], [str(tmp_path / "B")], "small", "big")
    assert r["label_a"] == "small" and r["label_b"] == "big"
    assert r["pairs"] == 6 and r["solved_a"] == 5 and r["solved_b"] == 3
    assert r["only_a"] == 2 and r["only_b"] == 0 and r["p"] == 0.5
    assert r["unpaired_a"] == 0 and r["unpaired_b"] == 2      # B's 4th docs run (A has no answer) and the game run
    assert r["ci_a"] == S.wilson(5, 6) and r["ci_b"] == S.wilson(3, 6)
    text = P.text(r)
    assert "small: 5 of 6 runs solved" in text and "big: 3 of 6 runs solved" in text
    assert "only small solved 2, only big solved 0" in text and "p = 0.500" in text
    assert "docs: 2 / 0 of 3" in text and "tables" not in text   # tasks without a difference are not listed
    assert "unpaired: small 0, big 2" in text
    assert text.rstrip().endswith("no difference the test can show")


def test_the_command_line_prints_the_comparison_and_keeps_the_texts_page(tmp_path, capsys):
    from ai_serve_benchmark.__main__ import main
    write(tmp_path / "A" / "r.json", result({("docs", "d1"): [1, 1]}))
    write(tmp_path / "B" / "r.json", result({("docs", "d1"): [1, 0]}))
    assert main(["paired", str(tmp_path / "A"), str(tmp_path / "B"), "--label-a", "Q3", "--label-b", "Q8"]) == 0
    out = capsys.readouterr().out
    assert "Q3: 2 of 2 runs solved" in out and "only Q3 solved 1, only Q8 solved 0" in out


def test_more_than_two_sides_means_an_unquoted_glob_and_is_refused(tmp_path, capsys):
    from ai_serve_benchmark.__main__ import main
    files = [str(write(tmp_path / f"{i}.json", result({("docs", "d1"): [1]}))) for i in range(3)]
    assert main(["paired", *files]) == 2
    assert "quote" in capsys.readouterr().err


def test_passes_with_another_first_seed_add_up_instead_of_overwriting_each_other(tmp_path):
    """2026-12-14: a --first-seed 101 pass numbers its runs 1..5 again; the seed it sent is in sampling_seed."""
    from ai_serve_benchmark import paired as P
    first = result({("tables", "c1"): [True, True, True, True, True]})
    later = result({("tables", "c1"): [False, False, False, False, False]})
    for k, a in enumerate(later["dimensions"]["tables"]["items"]["c1"]["attempts"]):
        a["sampling_seed"] = 101 + k
    write(tmp_path / "A" / "one.json", first)
    write(tmp_path / "A" / "two.json", later)
    runs = P.runs([str(tmp_path / "A")])
    assert len(runs) == 10 and sum(runs.values()) == 5


def test_a_pass_with_first_seed_2_overlaps_no_run_of_the_first(tmp_path):
    """2026-12-15: --first-seed 2 asks case k with sampling seed k+1 -- the seed the first pass used for case k+1.
    Keyed by the sampling seed alone, the two overwrote each other (Qwen4 Q3/Q4, three passes: 301 pairs of 645)."""
    from ai_serve_benchmark import paired as P
    passes = []
    for first in (1, 2, 3):
        r = result({("tables", "c1"): [True, False, True, False, True]})
        for k, a in enumerate(r["dimensions"]["tables"]["items"]["c1"]["attempts"]):
            a["seed"] = k + 1
            if first != 1:
                a["sampling_seed"] = k + first
        passes.append(write(tmp_path / "A" / f"{first}.json", r))
    runs = P.runs([str(tmp_path / "A")])
    assert len(runs) == 15 and sum(runs.values()) == 9
