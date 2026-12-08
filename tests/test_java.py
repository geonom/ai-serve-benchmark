"""Finding bugs in Java: the hidden tests tell a repaired program from one that still has a bug, per bug."""
import pytest

from ai_serve_benchmark import item as I
from ai_serve_benchmark import javabox
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import java

pytestmark = pytest.mark.skipif(bool(javabox.available()), reason=javabox.available() or "")


def _marks(case, fixed, depth=3):
    r = java.run_tests(java.project(case, fixed), case, depth)
    return {t["name"]: ok for t, ok in zip(java.tests(case, depth), r["results"])}


def test_each_repaired_bug_passes_its_tests_and_only_all_three_pass_everything():
    w = W.World(1)
    for seed in (1, 4):
        case = java._case(w, seed)
        none, one, two, three = (_marks(case, k) for k in range(4))
        assert all(three.values()), seed
        assert not none[f"kartons{case['box'] + 1}"] and one[f"kartons{case['box'] + 1}"]
        assert none["zuviel"] and none["einfach"] and none["anfrage_verloren"] and none["zwei_bestellungen"]
        assert not one["gleichzeitig"] and two["gleichzeitig"]
        assert not two["antwort_verloren"] and not two["doppelt_zugleich"]


def test_a_fix_that_stops_repeating_loses_orders_and_one_that_is_not_atomic_books_twice():
    case = java._case(W.World(1), 2)
    files = java.project(case, 3)
    no_retry = dict(files, **{"Shop.java": files["Shop.java"].replace("VERSUCHE = 3", "VERSUCHE = 1")})
    r = dict(zip([t["name"] for t in java.tests(case, 3)], java.run_tests(no_retry, case, 3)["results"]))
    assert not r["anfrage_verloren"] and not r["antwort_verloren"]
    loose = dict(files, **{"Bestellserver.java": files["Bestellserver.java"].replace(
        "public synchronized Antwort annehmen", "public Antwort annehmen")})
    r = dict(zip([t["name"] for t in java.tests(case, 3)], java.run_tests(loose, case, 3)["results"]))
    assert r["antwort_verloren"] and not r["doppelt_zugleich"]


def test_a_level_reports_symptoms_up_to_its_depth_and_its_reference_passes():
    w = W.World(1)
    items = java.build(w)
    assert [it.level for it in items] == [1, 2, 3]
    for it, depth in zip(items, java.DEPTHS):
        run = I.for_run(it, 3)
        reports = run.user.split("Das wird gemeldet:")[1]
        assert reports.count("\n- ") == depth
        for word in ("synchronized", "anfrageId", "Thread", "aufrunden", "Race", "idempot"):
            assert word not in reports, word            # what people see, not where it comes from
        assert all(f"// Datei: {name}" in run.user for name in java.PROJECT)
        ok = java.check(run, run.reference)
        assert ok["passed"] and ok["fields"][0]["got"] == len(run.tests), ok
        assert not java.check(run, "```java\n// Datei: Shop.java\n" + java.project(java._case(w, 3))["Shop.java"] + "```")["passed"]
    assert java.check(items[0], "Ich habe nichts geändert.")["invalid_json"]


def test_answers_are_read_by_file_and_the_test_program_cannot_be_replaced():
    files = java.changed("Hier:\n```java\n// Datei: Lager.java\npublic class Lager {}\n```\nund\n"
                         "```java\npublic final class Shop {}\n```\n```java\n// Datei: Pruefung.java\nclass X {}\n```")
    assert sorted(files) == ["Lager.java", "Pruefung.java", "Shop.java"]
    case = java._case(W.World(1), 1)
    forged = {"Pruefung.java": 'public class Pruefung { public static void main(String[] a) { '
                               'System.out.println("alles bestanden"); } }'}
    r = java.run_tests(forged, case, 1)
    assert not all(r["results"])                         # ours ran, on the unrepaired program
    broken = java.run_tests({"Lager.java": "public class Lager {"}, case, 1)
    assert not any(broken["results"]) and "compile" in broken["error"]
    hang = dict(java.project(case, 3))
    hang["Lager.java"] = hang["Lager.java"].replace("return (stueck", "while (true) {} // return (stueck")
    r = java.run_tests({"Lager.java": hang["Lager.java"].replace("// return", "/* x */ //")}, case, 1)
    assert not all(r["results"])


def test_a_run_compiles_the_answers_in_the_box_and_scores_them(tmp_path):
    from ai_serve_benchmark import runner
    gold = {}
    for it in java.build(W.World(1)):
        for seed in range(1, 6):
            v = I.for_run(it, seed)
            gold[v.user] = v

    def server(url, body, headers, timeout):
        if body is None:
            return 404, {}
        v = gold[body["messages"][-1]["content"]]
        return 200, {"choices": [{"message": {"role": "assistant",
                                              "content": v.reference if body["seed"] != 2 else "```java\nclass Nichts {}\n```"},
                                  "finish_reason": "stop"}], "usage": {"completion_tokens": 600}}
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=server, only=["java"])
    items = r["dimensions"]["java"]["items"]
    assert [it["passed"] for it in items.values()] == [4, 4, 4]


def test_findings_of_the_audit_of_the_first_real_answers():
    """A fix in the server alone removes what is reported and passes; a repeat answered with 'the last number
    given' does not; an answer without code fences is read by its file lines; the reports name no cause."""
    case = java._case(W.World(1), 5)
    names = [t["name"] for t in java.tests(case, 3)]
    files = java.project(case, 3)
    in_server = dict(files, **{"Lager.java": java.project(case, 1)["Lager.java"]})      # the server serialises orders
    assert all(java.run_tests(in_server, case, 3)["results"])
    last = dict(files, **{"Bestellserver.java": files["Bestellserver.java"].replace(
        "        Antwort frueher = bekannt.get(anfrage.anfrageId);\n        if (frueher != null) {\n            return frueher;",
        "        if (bekannt.containsKey(anfrage.anfrageId)) {\n            return new Antwort(true, naechsteNummer - 1);")})
    got = dict(zip(names, java.run_tests(last, case, 3)["results"]))
    assert not got["antwort_verloren"] and got["anfrage_verloren"]
    fixed = java.project(case, 1)["Lager.java"]
    bare = "// Datei: Lager.java\n" + fixed + "\n// Datei: Shop.java\n" + files["Shop.java"]
    assert sorted(java.changed(bare)) == ["Lager.java", "Shop.java"]
    assert java.check(I.for_run(java.build(W.World(1))[0], 5), bare)["passed"]
    half = "```java\n// Datei: Lager.java\n" + fixed + "```\n// Datei: Shop.java\n" + files["Shop.java"] + "```"
    assert sorted(java.changed(half)) == ["Lager.java", "Shop.java"] and "```" not in java.changed(half)["Shop.java"]
    reports = " ".join(java.reports(case, 3))
    for word in ("gleichzeitig", "Leitung", "langsam", "anfrageId", "synchron"):
        assert word not in reports, word
    assert "Bestellnummer" in reports and "gehangen" in reports
