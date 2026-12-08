"""The results page: one self-contained HTML file, the newest result per model/mode/machine, nothing from the
model's answers rendered as markup, no reference to anything outside the file."""
import json
import re

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ai_serve_benchmark import report, runner
from test_runner import FakeServer


def results(tmp_path, model="m<script>alert(1)</script>.gguf"):
    runner.run("http://127.0.0.1:1", model, quick=True, out_dir=tmp_path, transport=FakeServer(), only=["triage"])
    return report.load(tmp_path.glob("*.json"))


def test_the_page_shows_scores_and_escapes_what_it_did_not_write(tmp_path):
    page = report.render(results(tmp_path))
    assert "Posteingang einordnen" in page and "<script>alert(1)" not in page and "&lt;script&gt;" in page
    assert re.search(r"<b>3</b> <span class=\"small\">/ 3</span>", page)


def test_nothing_is_loaded_from_outside_the_file(tmp_path):
    page = report.render(results(tmp_path))
    outside = [m for m in re.findall(r"(?:src|href)\s*=\s*[\"']?([^\"' >]{0,12})", page) if not m.startswith("data:image/")]
    assert not outside and "http://" not in page and "https://" not in page
    assert "<script" not in page.replace("&lt;script", "")


def test_only_the_newest_result_per_model_is_shown(tmp_path):
    results(tmp_path, "a.gguf")
    files = sorted(tmp_path.glob("*a.gguf*.json"))
    old = json.loads(files[0].read_text())
    old["started"] = "2020-01-01T00:00:00"
    (tmp_path / "older.json").write_text(json.dumps(old))
    (tmp_path / "broken.json").write_text("{not json")
    shown = report.load(tmp_path.glob("*.json"))
    assert len(shown) == 1 and shown[0]["started"] != "2020-01-01T00:00:00"


def test_an_empty_folder_gives_a_page_that_says_so(tmp_path):
    assert "No result files yet" in report.render(report.load(tmp_path.glob("*.json")))


# --- everything inspectable (owner, 2026-12-04): the real prompt and every answer with its verdict -------------------

def spoiled(tmp_path, only=("triage",)):
    bad = json.dumps({"abteilung": "it", "absender": "presse", "allergen_bezug": True,
                      "bestellnummer": "<img src=x onerror=alert(2)>"})
    srv = FakeServer(spoil=lambda item, seed: bad if item.id == "triage/stufe_1" and seed == 2 else None)
    runner.run("http://127.0.0.1:1", "m.gguf", quick=True, out_dir=tmp_path, transport=srv, only=list(only))
    return report.load(tmp_path.glob("*.json"))


def test_a_result_file_keeps_the_prompt_it_was_run_with(tmp_path):
    (r,) = spoiled(tmp_path)
    entry = r["dimensions"]["triage"]["items"]["triage/stufe_1"]
    p = entry["prompt"]
    assert "Du sortierst den Posteingang" in p["system"] and "bestellen" in p["user"]
    assert p["schema"]["required"] and p["expected"]["abteilung"] == "marketing"


def test_the_page_shows_the_prompt_every_answer_and_why_it_failed(tmp_path):
    page = report.render(spoiled(tmp_path))
    assert "Du sortierst den Posteingang" in page and "Lieferschein LS-" in page             # system and user text
    assert page.count("seed 2") >= 1 and "got" in page and "expected" in page
    assert "&quot;abteilung&quot;: &quot;it&quot;" in page or "abteilung: got" in page
    assert "<img src=x" not in page and "&lt;img src=x" in page                           # an answer is never markup
    assert not re.search(r"(src|href)\s*=\s*[\"']?http", page)
    runs = re.findall(r"class=\"run (ok|no)\"", page)
    assert len(runs) == 5 * 3 and runs.count("no") == 1


def test_tool_calls_code_and_pictures_can_be_inspected(tmp_path):
    from ai_serve_benchmark.dimensions import code, vision
    dims = ["tools"] + ([] if code.available() else ["code"]) + ([] if vision.available() else ["vision"])
    page = report.render(spoiled(tmp_path, only=dims))
    assert "change_delivery_date" in page and "list_orders" in page and "liefertermine" in page    # calls and state
    if "code" in dims:
        assert "function rechnung" in page and "rechnung([])" in page                 # the code and its tests
    if "vision" in dims:
        assert "data:image/" in page                                                       # the picture itself


def test_an_older_result_without_prompts_says_so(tmp_path):
    (r,) = spoiled(tmp_path)
    for entry in r["dimensions"]["triage"]["items"].values():
        entry.pop("prompt")
    page = report.render([r])
    assert "prompt was not stored" in page and "seed 2" in page


def test_a_failed_run_says_how_bad_its_fault_is():
    a = {"seed": 1, "passed": False, "fields": [{"field": "cashew_bruch_eur_je_kg", "ok": False, "expected": 7.9, "got": 7.75}]}
    html = report._run(a, None, "scans/mittel-preisnachtrag-scan")
    assert "severe fault" in html and "How bad" in html
    assert "fault" not in report._run({"seed": 1, "passed": True, "answer": "{}"}, None, "scans/mittel-preisnachtrag-scan")
