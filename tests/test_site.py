"""The results site (owner, 2026-12-04: one page with everything is no way to read results). Several small static
pages, each for one question: the overview (which model can do what), a dimension (what is tested, where models
part), a task (what was asked, what came back -- with a real answer of every model in view), a model (how it does,
weakest tasks first), the method. No scripts, nothing from outside, every link leads to a page that exists, and
nothing a model wrote becomes markup."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ai_serve_benchmark import report, runner, site
from test_runner import FakeServer


def built(tmp_path, styles=("describe", "examples"), thinking=(False,)):
    bad = json.dumps({"abteilung": "it", "absender": "presse", "allergen_bezug": True,
                      "bestellnummer": "<img src=x onerror=alert(2)>"})
    srv = FakeServer(spoil=lambda item, seed: bad if item.id == "triage/stufe_1" and seed == 2 else None)
    for model in ("small<i>.gguf", "large.gguf"):
        for style in styles:
            for th in thinking:
                runner.run("http://127.0.0.1:1", model, thinking=th, quick=True, out_dir=tmp_path / "r",
                           transport=srv, only=["triage", "tools"], style=style)
    out = tmp_path / "site"
    site.build(report.load((tmp_path / "r").glob("*.json")), out)
    return out


def test_the_pages_exist_and_every_link_leads_somewhere(tmp_path):
    out = built(tmp_path)
    names = {p.name for p in out.iterdir()}
    assert {"index.html", "method.html", "d-triage.html", "d-tools.html", "t-triage-stufe_1.html"} <= names
    assert any(n.startswith("m-") for n in names)
    for page in out.glob("*.html"):
        text = page.read_text(encoding="utf-8")
        for href in re.findall(r'href="([^"]+)"', text):
            assert not href.startswith(("http", "//")), (page.name, href)
            assert (out / href.split("#")[0]).exists(), (page.name, href)
        assert "<script" not in text and "http://" not in text and "https://" not in text, page.name
        assert 'href="index.html"' in text or page.name == "index.html", page.name           # a way back


def test_the_overview_is_small_and_says_under_which_conditions(tmp_path):
    out = built(tmp_path, thinking=(False, True))
    index = (out / "index.html").read_text(encoding="utf-8")
    assert len(index) < 60_000 and "Posteingang" in index
    assert index.count(">small&lt;i&gt;</b>") == 1                         # one row per model: one condition per page
    # the other conditions are one click away, named in the sentence above the table
    variants = set(re.findall(r'href="(index[^"]*\.html)"', index))
    assert len(variants) == 2 and all((out / v).exists() for v in variants)     # one condition changed per click
    assert len(list(out.glob("index*.html"))) == 4
    assert "thinking" in index.lower() and "example answer" in index


def test_a_task_page_shows_the_prompt_and_a_real_answer_of_every_model_without_a_click(tmp_path):
    out = built(tmp_path)
    page = (out / "t-triage-stufe_1.html").read_text(encoding="utf-8")
    assert "Du sortierst den Posteingang" in page and "genau diesen Feldern" in page
    in_view = re.sub(r"<details.*?</details>", "", page, flags=re.DOTALL)        # what shows without a click
    assert in_view.count("&quot;abteilung&quot;") >= 2             # an answer per model
    assert in_view.count("Betreff:") >= 2                          # and the mail that run was asked
    assert "<img src=x" not in page and "&lt;img src=x" in page    # the spoiled answer is text
    assert "got" in page and "expected" in page and "seed 2" in page
    assert page.count('class="run ') >= 2 * 2 * 5                   # every run of both models and both styles


def test_a_model_page_lists_its_weakest_tasks_first_and_the_machine(tmp_path):
    out = built(tmp_path)
    page = next(p for p in out.glob("m-large*.html") if "examples" not in p.name).read_text(encoding="utf-8")
    assert page.index("triage/stufe_1") < page.index("triage/stufe_2")        # 4/5 before 5/5
    assert "runs per task" in page and "Machine" in page and 'href="t-triage-stufe_1.html"' in page


def test_old_results_without_prompts_stay_out_when_newer_ones_exist(tmp_path):
    out = built(tmp_path)
    r = json.loads(next((tmp_path / "r").glob("*.json")).read_text(encoding="utf-8"))
    r.pop("prompt_style")
    r["model"], r["started"] = "ancient.gguf", "2020-01-01T00:00:00"
    (tmp_path / "r" / "old.json").write_text(json.dumps(r), encoding="utf-8")
    site.build(report.load((tmp_path / "r").glob("*.json")), out)
    assert "ancient" not in (out / "index.html").read_text(encoding="utf-8")


def test_the_charts_are_on_the_pages_they_answer_a_question_on(tmp_path):
    out = built(tmp_path, styles=("describe",), thinking=(False, True))
    index = (out / "index.html").read_text(encoding="utf-8")
    # overview: a bar per level in every cell, and the order of the models with its range
    assert 'class="lgrid"' in index and "easy 5/5" in index and "share solved with its range" in index
    assert "Which differences are real" in index and ("differs clearly" in index or "do not differ clearly" in index)
    # a dimension: the cases of all models side by side, one column per case, the levels next to each other
    dim = (out / "d-triage.html").read_text(encoding="utf-8")
    assert 'class="cases"' in dim and dim.count('class="lvl"') == 3 and 'href="t-triage-stufe_1.html"' in dim
    assert "case 2: not solved" in dim              # the spoiled answer of run 2 shows in its column
    # a model measured with and without thinking: what thinking changes, on both of its pages
    pages = [p.read_text(encoding="utf-8") for p in out.glob("m-large*.html")]
    assert len(pages) == 2 and all("What thinking changes" in p and "without thinking" in p for p in pages)
    alone = built(tmp_path / "alone", styles=("describe",))
    assert all("What thinking changes" not in p.read_text(encoding="utf-8") for p in alone.glob("m-*.html"))


def test_points_and_cost_side_by_side_with_and_without_thinking(tmp_path):
    """Owner 2026-12-07: points and what they cost together -- per model the run without thinking beside the one
    with: points, tokens and seconds per answer, answers cut off at the limit, points of the finished answers."""
    out = built(tmp_path, styles=("describe",), thinking=(False, True))
    page = (out / "costs.html").read_text(encoding="utf-8")
    index = (out / "index.html").read_text(encoding="utf-8")
    assert 'href="costs.html"' in index
    assert "small&lt;i&gt;" in page
    assert "small<i>" not in page                                   # a model name never becomes markup
    for words in ("tokens per answer", "seconds per answer", "cut off", "finished"):
        assert words in page, words
    assert page.count("<tr") >= 1 + 2 * 2                           # a header, then two rows per model


def test_the_run_in_view_says_how_bad_its_fault_is():
    from ai_serve_benchmark import site
    a = {"seed": 1, "passed": False, "answer": "{}",
         "fields": [{"field": "cashew_bruch_eur_je_kg", "ok": False, "expected": 7.9, "got": 7.75}]}
    assert "severe: " in site._answer(a, "scans/mittel-preisnachtrag-scan")


def test_with_speeds_measured_on_one_card_the_overview_puts_every_model_on_that_card(tmp_path):
    from test_wait import speed
    built(tmp_path, styles=("describe",))
    out = tmp_path / "site2"
    site.build(report.load((tmp_path / "r").glob("*.json")), out,
               speeds=[speed("/m/small<i>.gguf", 0, 100.0), speed("/m/large.gguf", 0, 50.0)])
    page = (out / "index.html").read_text(encoding="utf-8")
    assert "on one card" in page and "seconds per task on an RTX 3090 (estimated)" in page
    assert "small&lt;i&gt;" in page and "<i>" not in page.split("on one card")[1].split("</svg>")[0]
    one = tmp_path / "site3"                # a card that only one model was measured on: no chart of one dot
    site.build(report.load((tmp_path / "r").glob("*.json")), one, speeds=[speed("/m/large.gguf", 0, 50.0)])
    assert "on one card" not in (one / "index.html").read_text(encoding="utf-8")
