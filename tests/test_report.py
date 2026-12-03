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
    assert re.search(r"<b>12</b> <span class=\"small\">/ 12</span>", page)


def test_nothing_is_loaded_from_outside_the_file(tmp_path):
    page = report.render(results(tmp_path))
    assert not re.search(r"(src|href)\s*=", page) and "http://" not in page and "https://" not in page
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
