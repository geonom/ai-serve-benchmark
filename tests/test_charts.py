"""The charts of the result pages: well-formed, escaped, and honest about what was not run."""
import xml.etree.ElementTree as ET

from ai_serve_benchmark import charts as C

AXES = ["Posteingang einordnen", "Daten auslesen", "Tabellen", "Code", "Bilder lesen"]


def test_a_radar_is_well_formed_and_marks_what_was_not_run():
    svg = C.radar(AXES, [("m<1>.gguf", [3, 1.5, 0, None, 2.25]), ("b", [1, 1, 1, 1, 1])])
    root = ET.fromstring(svg)                                   # well-formed XML
    webs = [p for p in root.iter() if p.get("class", "").startswith("web")]
    assert len(webs) == 2 and "m&lt;1&gt;.gguf" in svg and "<1>" not in svg
    assert "not run" in svg and "1.5 of 3" in svg
    assert svg.count('class="ring"') == 3 and svg.count('class="spoke"') == len(AXES)
    four = C.radar(AXES, [(str(i), [1] * 5) for i in range(4)])
    assert four.count('class="web') == 3                        # never more than three webs over each other
    assert C.radar(AXES[:2], [("a", [1, 2])]) == ""


def test_a_legend_only_for_two_or_more():
    assert C.legend(["a"]) == "" and C.legend(["a", "<b>"]).count("<i ") == 2 and "&lt;b&gt;" in C.legend(["a", "<b>"])


def test_the_grid_prints_the_figure_in_every_cell_and_a_dash_for_what_was_not_run():
    html = C.grid([("model a", "m-a.html", [3.0, 0.0, None]), ("model b", "", [1.5, 2.0, 1.0])],
                  [("Posteingang", "d-triage.html"), ("Tabellen", ""), ("Bilder", "")])
    assert html.count('class="cell"') == 6 and ">3.0<" in html and ">–<" in html and "<b>4.5</b>" in html
    assert "<b>3.0</b><span> of 6</span>" in html and "<b>4.5</b><span> of 9</span>" in html    # of what it ran
    assert 'href="m-a.html"' in html and 'href="d-triage.html"' in html


def test_level_bars_carry_the_range_of_the_true_share():
    html = C.levels([("leicht", 12, 12), ("mittel", 6, 12), ("schwer", 0, 12)])
    assert html.count('class="track"') == 3 and "6/12" in html
    assert "between 25% and 75%" in html and "width:50.0%" in html


def test_the_scatter_labels_every_point():
    svg = C.scatter([("a", 20.0, 2.5), ("b<", 80.0, 1.0), ("c", None, 1.0)], "tokens per second", "score", 27.0)
    ET.fromstring(svg)
    assert svg.count("<circle") == 2 and "b&lt;" in svg
    assert C.scatter([], "x", "y", 3.0) == ""


def test_the_level_grid_shows_every_level_and_counts_only_what_ran():
    html = C.level_grid([("model a", "m-a.html", [(1.5, [(12, 12), (6, 12), (0, 12)]), None]),
                         ("model <b>", "", [(3.0, [(12, 12)] * 3), (0.5, [(6, 12), (0, 12), (0, 12)])])],
                        [("Posteingang", "d-triage.html"), ("Bilder", "")])
    assert html.count("<svg") == 3 and "easy 12/12, medium 6/12, hard 0/12" in html and ">–<" in html
    assert "<b>50%</b><span> solved</span>" in html and "<b>58%</b><span> solved</span>" in html
    assert html.count('class="barfill"') == 2 + 3 + 1          # an empty level draws no bar
    assert 'href="m-a.html"' in html and "<script" not in html


def test_the_ranking_draws_a_range_for_every_model():
    svg = C.ranking([("large", 0.78, 0.74, 0.81, "78 %"), ("small<i>", 0.2, 0.17, 0.24, "20 %")])
    assert svg.count("<circle") == 2 and "small&lt;i&gt;" in svg and "<i>" not in svg
    assert "range 74% – 81%" in svg and C.ranking([]) == ""


def test_the_dumbbell_says_the_difference_as_a_figure_and_leaves_out_what_did_not_run():
    svg = C.dumbbell([("Tabellen", 0.2, 2.5), ("Code", 2.2, 1.1), ("Bilder", None, 1.0), ("Werkzeuge", 2.0, 2.0)])
    assert "+2.3" in svg and "−1.1" in svg and "±0.0" in svg and "not run" in svg
    assert svg.count('class="up"') == 1 and svg.count('class="down"') == 1 and svg.count('class="flat"') == 1


def test_the_case_grid_has_a_column_per_case_and_the_levels_side_by_side():
    html = C.cases([("a", [[True, False, None], [False, False, False]]), ("b", [[False, False, True], [True]])],
                   ["easy", "<a href='t.html'>hard</a>"])
    assert html.count('class="sq on"') == 3 and html.count('class="sq"') == 6 and html.count("<th>3</th>") == 2
    assert "case 2: not solved" in html and "<a href='t.html'>hard</a>" in html and C.cases([]) == ""


def test_a_model_is_dominated_when_another_is_at_least_as_good_in_everything_and_better_in_one():
    from ai_serve_benchmark import charts, stats
    rows = [("big", 80.0, [14.0, 16000]), ("mid", 70.0, [18.0, 7000]), ("slow", 60.0, [20.0, 8000]),
            ("tiny", 1.0, [3.0, 600]), ("twin", 70.0, [18.0, 7000]), ("unknown", 65.0, [19.0, None])]
    d = stats.dominated(rows)
    assert d["big"] == [] and d["tiny"] == [] and d["mid"] == [] and d["twin"] == []     # equals do not dominate
    assert d["slow"] == ["mid", "twin", "unknown"]          # more solved, less time, smaller (or size unknown)
    assert d["unknown"] == ["big", "mid", "twin"]           # the unknown size is left out of the comparison
    svg = charts.scatter([(n, c[0], g) for n, g, c in rows], "minutes", "solved", 100.0, hollow=["slow"])
    assert svg.count('class="hollow"') == 1 and svg.count('class="dot s1"') == 5


def test_each_dumbbell_value_stands_beside_its_own_dot():
    """Owner 2026-12-14: the left dot's figure to its left, the right dot's to its right -- whichever is hollow."""
    import re
    svg = C.dumbbell([("Tabellen", 0.2, 2.5), ("Code", 2.2, 1.1), ("Werkzeuge", 2.0, 2.0)])
    vals = re.findall(r'<text class="value" x="([\d.]+)" y="([\d.]+)"( text-anchor="end")?>([\d.]+)</text>', svg)
    rows = {}
    for x, y, end, v in vals:
        rows.setdefault(y, []).append((float(x), bool(end), v))
    tab, code, tools = (sorted(r) for r in rows.values())
    assert [(e, v) for _, e, v in tab] == [(True, "0.2"), (False, "2.5")]       # left figure right-aligned, left of it
    assert [(e, v) for _, e, v in code] == [(True, "1.1"), (False, "2.2")]      # lower value first even when it is "after"
    assert [(e, v) for _, e, v in tools] == [(False, "2.0")]                    # the same figure twice: once


def test_a_scatter_by_family_gives_a_family_one_colour_for_its_dot_tie_and_name():
    svg = C.scatter([("gemma-4-12b", 17.0, 61.0), ("Qwen4-35B", 9.0, 86.0), ("gemma-4-E4B", 6.0, 61.0)],
                    "seconds", "solved", 100.0, families=True)
    ET.fromstring(svg)
    assert C.family("gemma-4-E4B") == C.family("/models/Gemma 4 26B") == "gemma" and C.family("Qwen3.5-4B") == "qwen"
    assert svg.count('class="dot f1"') == 2 and svg.count('class="dot f2"') == 1   # the family with more models first
    assert svg.count('class="name f1"') == 2 and svg.count('class="tie f2"') == 1
    nine = [(f"{chr(97 + i)}x", 1.0 + i, 10.0 * i) for i in range(9)]               # a ninth family: no new hue
    assert 'class="dot f0"' in C.scatter(nine, "s", "y", 100.0, families=True)
