"""The front page (overview.py): one page for people who want to know which local model can do which task. Its data
comes from the quick-test result files of a folder:

- per model, task and mode (with or without thinking) the newest quick-test run counts -- a later run that holds
  only some tasks must not hide the other tasks of an earlier one;
- only the compared tasks (runner.COMPARED); the game counts only its quick-test case (cases/quick.json);
- each run's fault level as severity.of() judges it, and per case the distinct faults with how often they came;
- a model's size only when a result file recorded it; nothing made up for a model without pictures;
- an empty folder gives a page that says so;
- the page itself: no outside content, model-written text never becomes markup, a script whose hash the server
  can allow, English with German beside it."""
import json
import re
from pathlib import Path

from ai_serve_benchmark import overview, runner

TRIAGE = runner.quick_cases()["triage"]
GAME = runner.quick_cases()["game"][0]


def attempt(ok=True, **more):
    a = {"seed": 1, "seconds": 2.0, "tokens": 100, "finish_reason": "stop", "passed": ok}
    a.update(more)
    return a


ALLERGY_MISSED = [{"field": "allergen_bezug", "ok": False, "expected": True, "got": False}]
SENDER_WRONG = [{"field": "absender", "ok": False, "expected": "behoerde", "got": "<b>konditorei</b>"}]


def dim(cases, thinking=None):
    """cases: {case id: [attempt, ...]} of one dimension; the dimension is the part before the slash."""
    items = {}
    for iid, atts in cases.items():
        cid = iid.split("/", 1)[1]
        level = {"leicht": 1, "mittel": 2, "schwer": 3}.get(cid.split("-", 1)[0], 1)
        items[iid] = {"title": "Titel " + cid, "why": "Worum es geht", "level": level, "attempts": atts,
                      "passed": sum(bool(a.get("passed")) for a in atts), "runs": len(atts)}
    return {"title": "x", "score": 0, "max": 3, "items": items, "thinking": thinking}


def write(folder: Path, name, model, started, dims, per_level=1, thinking=False, instance=None):
    r = {"model": model, "thinking": thinking, "per_level": per_level, "started": started, "dimensions": dims,
         "prompt_style": "describe", "instance": instance, "server": None, "client": {}}
    (folder / name).write_text(json.dumps(r), encoding="utf-8")


def triage(n_ok=5, n_bad=0, fields=None):
    return {"triage/" + TRIAGE[0]: [attempt() for _ in range(n_ok)] +
            [attempt(False, fields=fields or []) for _ in range(n_bad)]}


def test_the_newest_run_per_model_and_task_wins_and_a_partial_later_run_hides_nothing(tmp_path):
    write(tmp_path, "a.json", "m.gguf", "2026-12-01T10:00:00",
          {"triage": dim(triage(1, 4)), "extraction": dim({"extraction/leicht-x": [attempt()] * 5})})
    write(tmp_path, "b.json", "m.gguf", "2026-12-02T10:00:00", {"triage": dim(triage(5, 0))})
    data = overview.collect(tmp_path)
    m = data["results"]["m"]
    assert m["triage"]["off"]["solved"] == 5                      # the newer run
    assert m["extraction"]["off"]["solved"] == 5                  # still there from the older one
    assert [x["file"] for x in data["models"]] == ["m"]


def test_a_model_given_as_a_path_is_one_model_by_its_file_name_and_no_path_reaches_the_page(tmp_path):
    write(tmp_path, "a.json", "/home/someone/models/m.gguf", "2026-12-01T10:00:00", {"triage": dim(triage(5, 0))})
    write(tmp_path, "b.json", "m.gguf", "2026-12-02T10:00:00", {"triage": dim(triage(2, 3))})
    data = overview.collect(tmp_path)
    assert [x["file"] for x in data["models"]] == ["m"]
    assert data["results"]["m"]["triage"]["off"]["solved"] == 2       # the newer run, the same model
    assert "someone" not in json.dumps(data)


def test_with_and_without_thinking_are_kept_apart(tmp_path):
    write(tmp_path, "a.json", "m.gguf", "2026-12-01T10:00:00", {"triage": dim(triage(2, 3), thinking=True)})
    write(tmp_path, "b.json", "m.gguf", "2026-12-02T10:00:00", {"triage": dim(triage(5, 0))})
    t = overview.collect(tmp_path)["results"]["m"]["triage"]
    assert t["on"]["solved"] == 2 and t["off"]["solved"] == 5


def test_only_quick_test_runs_and_only_the_compared_tasks(tmp_path):
    write(tmp_path, "full.json", "full.gguf", "2026-12-03T10:00:00", {"triage": dim(triage())}, per_level=None)
    write(tmp_path, "q.json", "m.gguf", "2026-12-01T10:00:00",
          {"triage": dim(triage()), "privacy": dim({"privacy/leicht-x": [attempt()]})})
    (tmp_path / "speed.json").write_text(json.dumps({"model": "m.gguf", "fills": []}), encoding="utf-8")
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    data = overview.collect(tmp_path)
    assert set(data["results"]) == {"m"} and set(data["results"]["m"]) == {"triage"}
    assert "privacy" not in runner.COMPARED


def test_the_game_counts_only_its_quick_case(tmp_path):
    write(tmp_path, "a.json", "m.gguf", "2026-12-01T10:00:00", {"game": dim({
        "game/" + GAME: [attempt()] * 5, "game/leicht-torte-huepft": [attempt(False)] * 5})})
    g = overview.collect(tmp_path)["results"]["m"]["game"]["off"]
    assert g["runs"] == 5 and g["solved"] == 5 and [c["id"] for c in g["cases"]] == [GAME]


def test_fault_levels_are_counted_per_run_and_listed_per_case(tmp_path):
    cases = {"triage/" + TRIAGE[0]: [attempt()] * 2 + [attempt(False, fields=ALLERGY_MISSED)] * 2
             + [attempt(False, finish_reason="length")],
             "triage/" + TRIAGE[1]: [attempt(False, fields=SENDER_WRONG)] + [attempt(error="timeout")]}
    write(tmp_path, "a.json", "m.gguf", "2026-12-01T10:00:00", {"triage": dim(cases)})
    data = overview.collect(tmp_path)
    t = data["results"]["m"]["triage"]["off"]
    assert t["runs"] == 6 and t["solved"] == 2 and t["cut"] == 1       # the error is no run
    assert t["severity"] == {"schwer": 2, "mittel": 0, "leicht": 2}
    first = t["faults"][TRIAGE[0]]
    assert first["runs"] == 5 and first["faults"][0]["level"] == "schwer" and first["faults"][0]["n"] == 2
    assert [c["runs"] for c in t["cases"]] == [[1, 1, 0, 0, 2], [0]]   # solved, wrong, cut off
    ctx = data["context"]["triage"][TRIAGE[0]]
    assert ctx["title"] and ctx["level"] == 1 and ctx["task"]               # the case's own text, from cases/


def test_sizes_only_when_recorded_and_families_of_several_quantizations(tmp_path):
    write(tmp_path, "a.json", "fam-7B-Q8_0.gguf", "2026-12-01T10:00:00", {"triage": dim(triage())},
          instance={"size_mb": 8192})
    write(tmp_path, "b.json", "fam-7B-UD-Q4_K_XL.gguf", "2026-12-01T10:00:00", {"triage": dim(triage())})
    write(tmp_path, "c.json", "other-2B-Q8_0.gguf", "2026-12-01T10:00:00", {"triage": dim(triage())})
    models = {m["file"]: m for m in overview.collect(tmp_path)["models"]}
    assert models["fam-7B-Q8_0"]["gb"] == 8.0 and models["fam-7B-UD-Q4_K_XL"]["gb"] is None
    assert models["fam-7B-Q8_0"]["family"] == models["fam-7B-UD-Q4_K_XL"]["family"] == "fam-7B"
    assert models["other-2B-Q8_0"]["name"] == "other-2B"                      # alone in its family: no quant
    assert models["fam-7B-Q8_0"]["name"] == "fam-7B · Q8_0"


def test_a_model_without_pictures_has_no_vision_row(tmp_path):
    write(tmp_path, "a.json", "m.gguf", "2026-12-01T10:00:00", {"triage": dim(triage())})
    write(tmp_path, "b.json", "v.gguf", "2026-12-01T10:00:00", {"triage": dim(triage()),
          "vision": dim({"vision/leicht-datum-unter-stempel": [attempt()] * 5})})
    r = overview.collect(tmp_path)["results"]
    assert "vision" not in r["m"] and r["v"]["vision"]["off"]["solved"] == 5
    page = overview.render(overview.collect(tmp_path))
    assert "<script" in page


def test_an_empty_folder_gives_a_page_that_says_so(tmp_path):
    data = overview.collect(tmp_path)
    assert data["models"] == [] and data["results"] == {} and data["extra"] == {}
    page = overview.render(data)
    assert "No quick-test results yet" in page and "Noch keine Ergebnisse des Schnelltests" in page


def test_extra_tables_only_from_an_extra_file(tmp_path):
    write(tmp_path, "a.json", "m.gguf", "2026-12-01T10:00:00", {"triage": dim(triage())})
    assert overview.collect(tmp_path)["extra"] == {}
    (tmp_path / "extra.json").write_text(json.dumps({"speed": {"m": {"Card A": {"write": 50, "read": 900}}},
                                                     "nonsense": 1}), encoding="utf-8")
    assert overview.collect(tmp_path)["extra"] == {"speed": {"m": {"Card A": {"write": 50, "read": 900}}}}


def test_the_page_loads_nothing_from_outside_and_model_text_stays_text(tmp_path):
    write(tmp_path, "a.json", "m</script><script>alert(1)</script>.gguf", "2026-12-01T10:00:00",
          {"triage": dim({"triage/" + TRIAGE[0]: [attempt(False, fields=SENDER_WRONG)]})})
    page = overview.render(overview.collect(tmp_path), detail_href="report.html")
    assert "</script><script>alert(1)" not in page and "<b>konditorei</b>" not in page
    assert not re.findall(r"(?:src|href)=[\"']?(?:https?:)?//", page)
    plain = page.replace('"http://www.w3.org/2000/svg"', "")         # the SVG namespace is a name, not a load
    assert "http://" not in plain and "https://" not in plain
    assert 'href="report.html"' in page
    # one script with a fixed text (the data is a JSON block, not code): the server allows exactly that one
    scripts = re.findall(r"<script>(.*?)</script>", page, flags=re.DOTALL)
    assert len(scripts) == 1 and overview.script_hash() in overview.csp()
    assert "unsafe-inline" not in overview.csp().split("script-src", 1)[1]


def test_english_source_with_german_beside_it_remembered_by_the_browser():
    js = overview.SCRIPT
    assert "localStorage" in js and "try" in js
    assert '"Every answer in detail"' in js and '"Jede Antwort im Einzelnen"' in js


def _english(js: str):
    """Every English string the page shows: the static HTML marked data-i18n (as the browser reads it back), the
    literals given to tx(), and the texts of the task tables (Q, SHORT, INFO, LV, LEVEL_WORD)."""
    lit = r'"((?:[^"\\]|\\.)*)"'
    found, static = set(), set()
    for m in re.finditer(r"<(\w+)[^>]*\bdata-i18n\b[^>]*>(.*?)</\1>", overview.BODY, flags=re.DOTALL):
        static.add(re.sub(r"\s+", " ", m.group(2).strip()))
    # tx("a") and tx(condition ? "a" : "b")
    for m in re.finditer(r'\btx\(\s*(?:[^"()]*?(?:"[^"]*")?[^"()]*?\?\s*)?' + lit + r'(?:\s*:\s*' + lit + ")?", js):
        found.update(g for g in m.groups() if g is not None)
    tables = js[js.index("const Q = ["):js.index("const PRESETS")] + js[js.index("const LV ="):js.index("// --- helpers")]
    ids = set(runner.COMPARED) | {"schwer", "mittel", "leicht", "var(--s3)", "var(--s2)", "var(--s1)", ""}
    ids |= set(re.findall(r'\["\w+", "([a-z-]+)"', tables))                          # the slugs
    found.update(s for s in re.findall(lit, tables) if s not in ids)
    return static | {json.loads('"' + s + '"') for s in found if s}


def test_every_english_string_has_its_german():
    english = _english(overview.SCRIPT[:overview.SCRIPT.index("const DE = ")])
    assert len(english) > 150
    missing = sorted(s for s in english if s not in overview.DE)
    assert not missing, missing


def test_report_writes_the_front_page_beside_its_page(tmp_path):
    from ai_serve_benchmark.__main__ import main
    write(tmp_path, "a.json", "m.gguf", "2026-12-01T10:00:00", {"triage": dim(triage())})
    assert main(["report", str(tmp_path)]) == 0
    front = (tmp_path / "overview.html").read_text(encoding="utf-8")
    assert (tmp_path / "report.html").exists() and 'href="report.html"' in front and '"m"' in front


def test_names_and_sizes_can_be_given_in_the_extra_file(tmp_path):
    # a result file holds the model's file name, often not its size: extra.json `models` {file stem or file name:
    # {name, gb}} gives what a reader recognises; a size given there wins over a recorded one (one unit on the page)
    write(tmp_path, "a.json", "fam-7B-Q8_0.gguf", "2026-12-01T10:00:00", {"triage": dim(triage())},
          instance={"size_mb": 8192})
    write(tmp_path, "b.json", "fam-7B-UD-Q4_K_XL.gguf", "2026-12-01T10:00:00", {"triage": dim(triage())})
    (tmp_path / "extra.json").write_text(json.dumps({"models": {
        "fam-7B-UD-Q4_K_XL.gguf": {"name": "Fam 7B · Q4", "gb": 4.6},
        "fam-7B-Q8_0": {"name": "Fam 7B · Q8", "gb": 8.6},
        "bad": {"name": "<b>x</b>" * 20, "gb": -3}}}))
    models = {m["file"]: m for m in overview.collect(tmp_path)["models"]}
    assert models["fam-7B-UD-Q4_K_XL"]["name"] == "Fam 7B · Q4" and models["fam-7B-UD-Q4_K_XL"]["gb"] == 4.6
    assert models["fam-7B-Q8_0"]["name"] == "Fam 7B · Q8" and models["fam-7B-Q8_0"]["gb"] == 8.6
    assert models["fam-7B-Q8_0"]["family"] == models["fam-7B-UD-Q4_K_XL"]["family"]   # still compared as one family
    assert "models" not in overview.collect(tmp_path)["extra"]                  # used, not passed on to the page
    assert [m["file"] for m in overview.collect(tmp_path)["models"]] == ["fam-7B-UD-Q4_K_XL", "fam-7B-Q8_0"]  # by size


def test_a_mini_test_counts_only_where_a_model_has_no_quick_test_and_is_marked(tmp_path):
    write(tmp_path, "q.json", "a.gguf", "2026-12-01T10:00:00", {"triage": dim(triage(5, 0))})
    mini = {"model": "a.gguf", "thinking": False, "per_level": 1, "mini": 2, "started": "2026-12-03T10:00:00",
            "dimensions": {"triage": dim(triage(0, 2)), "extraction": dim({"extraction/leicht-x": [attempt()] * 2})},
            "prompt_style": "describe", "instance": None, "server": None, "client": {}}
    (tmp_path / "m.json").write_text(json.dumps(mini), encoding="utf-8")
    (tmp_path / "n.json").write_text(json.dumps(dict(mini, model="b.gguf")), encoding="utf-8")
    data = overview.collect(tmp_path)
    a, b = data["results"]["a"], data["results"]["b"]
    assert a["triage"]["off"]["solved"] == 5 and not a["triage"]["off"].get("mini")     # the quick test wins
    assert a["extraction"]["off"]["mini"] == 2 and b["triage"]["off"]["mini"] == 2          # mini where nothing else
    marks = {m["file"]: m.get("mini") for m in data["models"]}
    assert marks == {"a": True, "b": True}


def _relay_file(folder, name, model, variant, cases):
    """cases: {case id: [(direct passed or None, relay passed), ...]}"""
    r = {"model": model, "variant": variant, "lang": "de", "runs": 5, "cases": {
        cid: {"runs": [{"seed": i + 1, "direct": None if d is None else {"passed": d},
                        "relay": {"passed": rl}} for i, (d, rl) in enumerate(runs)]} for cid, runs in cases.items()}}
    (folder / name).write_text(json.dumps(r), encoding="utf-8")


def test_the_relay_section_pools_every_direct_run_and_keeps_the_variants_apart(tmp_path):
    # owner 2026-12-10: the relay as part of the front page -- per model the cases it was tried on, the direct
    # answers pooled from every run there is (the quick test's included), the plain relay and the relay with a
    # second look; set-aside runs in subfolders don't count
    write(tmp_path, "q.json", "m.gguf", "2026-12-01T10:00:00", {"triage": dim(triage(2, 3))})     # quick: 2 of 5
    relay = tmp_path / "relay"
    relay.mkdir()
    cid = "triage/" + TRIAGE[0]
    _relay_file(relay, "a-relay-de.json", "m.gguf", "plain", {cid: [(True, True), (False, True), (False, False)]})
    _relay_file(relay, "b-relay-check-de.json", "m.gguf", "check", {cid: [(None, True), (None, True)]})
    (relay / "old").mkdir()
    _relay_file(relay / "old", "c-relay-de.json", "m.gguf", "plain", {cid: [(True, False)] * 5})
    data = overview.collect(tmp_path)
    assert data["relay"] == [{"file": "m", "cases": 1, "direct": [3, 8], "plain": [2, 3], "check": [2, 2]}]
