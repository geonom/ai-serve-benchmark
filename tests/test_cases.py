"""Hand-written cases: a file is exactly what is sent and what is expected; a level is a few cases, each asked
several times; a level's score is the mean of its cases."""
import json

import pytest

from ai_serve_benchmark import cases, item as I, runner, site, stats

CASE = """title: {title}
why: Prüft {title}.
=== system
Du sortierst. Die Antwort ist ein JSON-Objekt mit genau diesem Feld:
- zahl (ganze Zahl): die gesuchte Zahl
=== user
{user}
=== schema
{{"type": "object", "additionalProperties": false, "required": ["zahl"], "properties": {{"zahl": {{"type": "integer"}}}}}}
=== expected
{{"zahl": {zahl}}}
=== solution
Steht da.
"""


def folder(tmp_path, n=2):
    d = tmp_path / "demo"
    d.mkdir()
    k = 0
    for level in ("leicht", "mittel", "schwer"):
        for j in range(n):
            k += 1
            (d / f"{level}-fall-{j}.case").write_text(CASE.format(title=f"Fall {k}", user=f"Frage {k}", zahl=k),
                                                      encoding="utf-8")
    (d / "spare").mkdir()
    (d / "spare" / "leicht-reserve.case").write_text(CASE.format(title="R", user="R", zahl=0), encoding="utf-8")
    return tmp_path


def test_a_case_file_is_what_is_sent_and_what_is_expected(tmp_path):
    items = cases.load("demo", folder(tmp_path))
    assert [it.level for it in items] == [1, 1, 2, 2, 3, 3] and cases.has("demo", tmp_path)
    it = items[0]
    assert it.id == "demo/leicht-fall-0" and it.title == "Fall 1" and it.user == "Frage 1" and it.expected == {"zahl": 1}
    assert it.runs == cases.RUNS == 5 and it.why and not it.variants
    assert I.system_text(it) == it.system and "zahl (ganze Zahl)" in it.system        # nothing is added to it
    assert I.check(it, '{"zahl": 1}')["passed"] and not I.check(it, '{"zahl": 2}')["passed"]
    assert not cases.has("nothing", tmp_path)


def test_a_broken_file_is_refused_with_its_name(tmp_path):
    d = tmp_path / "demo"
    d.mkdir()
    good = CASE.format(title="A", user="B", zahl=1)
    for name, text in (("leicht-a.case", good.replace("=== expected", "=== erwartet")),
                       ("leicht-a.case", good.replace('{"zahl": 1}', "{zahl: 1}")),
                       ("leicht-a.case", good.replace("title: A\n", "")),
                       ("einfach-a.case", good), ("leicht-A b.case", good)):
        for old in d.glob("*.case"):
            old.unlink()
        (d / name).write_text(text, encoding="utf-8")
        with pytest.raises(cases.Broken) as e:
            cases.load("demo", tmp_path)
        assert name.split(".")[0][:6] in str(e.value)


class Dim:
    ID, TITLE, SAMPLING_TASK = "demo", "Demo", "general"

    def __init__(self, root):
        self.root = root

    def build(self, w):
        return cases.load("demo", self.root)


def test_every_case_is_asked_five_times_and_a_level_scores_the_mean_of_its_cases(tmp_path, monkeypatch):
    dim = Dim(folder(tmp_path))
    monkeypatch.setattr(runner, "ALL", [dim])
    asked = []

    def server(url, body, headers, timeout):
        if body is None:
            return 404, {}
        k = int(body["messages"][1]["content"].split()[1])
        asked.append((k, body["seed"]))
        right = k != 2 and not (k == 5 and body["seed"] > 2)         # case 2 never, case 5 in two of five runs
        return 200, {"choices": [{"message": {"role": "assistant", "content": json.dumps({"zahl": k if right else 0})},
                                  "finish_reason": "stop"}], "usage": {"completion_tokens": 5}}
    r = runner.run("http://x", "m", out_dir=tmp_path / "out", transport=server)
    assert sorted(asked) == [(k, s) for k in range(1, 7) for s in range(1, 6)]
    d = r["dimensions"]["demo"]
    assert d["max"] == 3 and d["score"] == round(0.5 + 1.0 + (0.4 + 1.0) / 2, 2)
    assert d["items"]["demo/leicht-fall-1"]["passed"] == 0 and d["items"]["demo/schwer-fall-0"]["passed"] == 2
    assert d["items"]["demo/schwer-fall-0"]["level"] == 3 and d["items"]["demo/schwer-fall-0"]["why"]
    levels = site._levels(r, "demo")
    assert [len(lv) for lv in levels] == [10, 10, 10] and len({a["seed"] for lv in levels for a in lv}) == 30
    rng = stats.score_range(levels)
    assert rng["score"] == 2.2 and rng["low"] <= 2.2 <= rng["high"]
    quick = runner.run("http://x", "m", quick=True, out_dir=tmp_path / "out", transport=server)
    assert all(it["runs"] == 5 for it in quick["dimensions"]["demo"]["items"].values())     # five is quick already


def test_the_inbox_cases_are_nine_fixed_mails_with_one_prompt_and_a_run_can_ask_for_them(tmp_path):
    items = cases.load("triage")
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
    assert len({it.user for it in items}) == 9 and all(it.why and it.reference for it in items)
    for it in items:
        assert I.schema_error(it.schema, it.expected) is None and I.check(it, json.dumps(it.expected))["passed"]
        assert "Heute ist Montag, der 24.05.2027." in it.system

    def server(url, body, headers, timeout):
        if body is None:
            return 404, {}
        it = next(i for i in items if i.user == body["messages"][1]["content"])
        return 200, {"choices": [{"message": {"role": "assistant", "content": json.dumps(it.expected)},
                                  "finish_reason": "stop"}], "usage": {"completion_tokens": 5}}
    r = runner.run("http://x", "m", out_dir=tmp_path, transport=server, only=["triage"], hand_written=True)
    d = r["dimensions"]["triage"]
    assert r["hand_written"] and d["score"] == 3.0 and d["max"] == 3 and len(d["items"]) == 9
    assert all(e["runs"] == 5 for e in d["items"].values())


def test_the_invoice_cases_are_nine_fixed_purchases_with_one_prompt_and_one_correct_invoice_per_level():
    items = cases.load("matching")
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
    assert len({json.dumps(it.schema, sort_keys=True) for it in items}) == 1 and len({it.user for it in items}) == 9
    clean = lambda e: not (e["falsche_menge"] or e["falscher_preis"] or e["nicht_bestellt"])       # noqa: E731
    for level in (1, 2, 3):
        assert sum(clean(it.expected) for it in items if it.level == level) == 1      # false alarms are measured
    for it in items:
        assert "rechenweg" not in it.expected and "rechenweg" in it.schema["properties"]
        answer = dict(it.expected, rechenweg="…")
        assert I.schema_error(it.schema, answer) is None and I.check(it, json.dumps(answer))["passed"]
        assert not I.check(it, json.dumps(dict(answer, zahlbetrag_eur=it.expected["zahlbetrag_eur"] + 1)))["passed"]
    assert any(it.expected["offener_abzug_eur"] for it in items)


def test_a_share_comes_with_the_range_of_its_repetitions_and_how_reliably_each_case_is_solved():
    steady = [[True] * 5] * 7 + [[False] * 5] * 2                     # knows seven cases, fails two, every time
    shaky = [[True, True, True, False, True]] * 7 + [[True, False, False, False, False]] * 2
    a, b = stats.case_range(steady), stats.case_range(shaky)
    assert a == {"share": round(35 / 45, 4), "low": round(35 / 45, 4), "high": round(35 / 45, 4)}     # no chance in it
    assert b["low"] < b["share"] < b["high"] and b["high"] - b["low"] > 0.15
    assert stats.stability(steady) == (7, 0, 2) and stats.stability(shaky) == (0, 9, 0)
    better = [[True] * 5] * 9
    d = stats.case_difference(better, shaky)
    assert d["clear"] and d["low"] > 0 and d["difference"] > 0.2
    assert not stats.case_difference(shaky, shaky)["clear"]
    assert stats.case_difference(better, steady)["clear"]                # two fixed shares that differ: clear


def test_blacking_out_with_tools_is_scored_by_the_text_afterwards_and_gets_six_rounds():
    from ai_serve_benchmark.dimensions import privacy_tools as P
    from ai_serve_benchmark.world import World
    items = P.build(World(1))
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and all(it.max_rounds == 6 for it in items)
    assert [t["function"]["name"] for t in items[0].tools] == ["suchen", "ersetzen"]
    for it in items:
        assert "schwaerzen (Liste)" not in it.system and "sechs Runden" in it.system
        assert "Du nennst die Textstellen" not in it.system and "\n4. Was du schwärzt" in it.system
        assert all(list(t["function"]["parameters"]["properties"]) == ["zeichenfolge"] for t in it.tools)
        doc = it.new_world()
        assert doc.observed()["noch_lesbar"] and not doc.observed()["verloren"]      # untouched: everything readable
        for name, args in it.reference:
            doc.call(name, args)
        assert doc.observed() == it.expected
    doc = items[0].new_world()
    word = doc.check["muss_weg"][0] if isinstance(doc.check["muss_weg"][0], str) else doc.check["muss_weg"][0][0]
    found = doc.call("suchen", {"zeichenfolge": word.upper()})                              # case does not matter
    assert found["treffer"] >= 1 and word.lower() in found["stellen"][0].lower()
    assert doc.call("ersetzen", {"zeichenfolge": word.upper()})["geschwaerzt"] == found["treffer"]
    assert doc.call("suchen", {"zeichenfolge": word})["treffer"] == 0
    needed = doc.check["muss_bleiben"][0]
    doc.call("ersetzen", {"zeichenfolge": needed})
    assert needed in doc.observed()["verloren"]                                     # blacking out what is needed counts


# Owner 2026-12-05: no generators -- every dimension is a few fixed, hand-written cases. Not every dimension is
# switched over yet; these are the ones left, and the list may only get shorter (owner 2026-12-07: a switch is done
# when it holds everywhere -- what is left is named here, not forgotten).
NOT_YET_FIXED: set = set()


def test_every_dimension_has_fixed_cases_except_the_named_ones_left():
    from ai_serve_benchmark import runner
    from ai_serve_benchmark.dimensions import ALL
    drawn = {d.ID for d in ALL if not runner.fixed_cases(d)}
    assert drawn <= NOT_YET_FIXED, f"a dimension without fixed cases that is not on the list: {drawn - NOT_YET_FIXED}"
    assert {"tables_tools", "planning_tools", "privacy_tools"} & drawn == set()     # built on the hand-written cases


def test_a_run_asks_fixed_cases_and_leaves_drawn_ones_out_unless_asked(tmp_path, monkeypatch):
    """A dimension without fixed cases (none is left today; a stand-in here) is left out unless --generated."""
    from ai_serve_benchmark import sandbox
    if sandbox.available():         # the answers are pages and programs: they run in the sandbox (Playwright)
        pytest.skip(sandbox.available())
    from test_runner import FakeServer
    from ai_serve_benchmark import runner
    monkeypatch.setattr(runner, "fixed_cases", lambda dim: dim.ID != "code")
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=FakeServer(), only=["code"],
                   hand_written=True, allow_generated=False)
    assert "code" in r["skipped"] and "fixed cases" in r["skipped"]["code"] and "code" not in r["dimensions"]
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=FakeServer(), only=["code"],
                   hand_written=True, allow_generated=True)
    assert r["drawn"] == ["code"]


def test_the_command_line_asks_fixed_cases_by_default():
    from ai_serve_benchmark import __main__ as cli
    a = cli.parser().parse_args(["run", "--model", "m"])
    assert a.generated is False
    assert cli.parser().parse_args(["run", "--model", "m", "--generated"]).generated is True


def test_the_tool_cases_are_nine_fixed_requests_each_solved_by_its_calls_and_by_nothing_less(tmp_path):
    """Kundenservice with the order system: nine hand-written requests, one prompt. Each case's solution (its calls)
    reaches the expected state on a fresh system; doing nothing does not, and neither does a run that also touches
    what was not asked for (the state is compared whole: dates, cancellations, complaints, certificates)."""
    from ai_serve_benchmark import episode
    items = cases.load("tools")
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
    assert len({it.user for it in items}) == 9 and "Heute ist Montag, der 24.05.2027." in items[0].system
    for it in items:
        assert set(it.expected) == {"liefertermine", "storniert", "reklamationen", "zertifikate"}, it.id
        solved = I.check_observed(it, episode.replay(it, [{"name": n, "args": a} for n, a in it.reference]))
        assert solved["passed"], (it.id, [f for f in solved["fields"] if not f["ok"]])
        assert not I.check_observed(it, episode.replay(it, []))["passed"], it.id
    from test_runner import FakeServer
    r = runner.run("http://x", "m", out_dir=tmp_path, transport=_playing(items), only=["tools"], hand_written=True,
                   allow_generated=False)
    assert r["dimensions"]["tools"]["score"] == 3.0 and r["drawn"] == []


def _playing(items):
    """A stand-in model that plays each case's solution, one call per request."""
    def server(url, body, headers, timeout):
        if body is None:
            return 404, {}
        it = next(i for i in items if i.user == body["messages"][1]["content"])
        done = sum(m["role"] == "tool" for m in body["messages"])
        if done < len(it.reference) and "tools" in body:
            name, args = it.reference[done]
            msg = {"role": "assistant", "content": None, "tool_calls": [{"id": f"c{done}", "type": "function",
                   "function": {"name": name, "arguments": json.dumps(args)}}]}
        else:
            msg = {"role": "assistant", "content": "Erledigt."}
        return 200, {"choices": [{"message": msg, "finish_reason": "stop"}], "usage": {"completion_tokens": 9}}
    return server


def test_the_code_cases_are_nine_fixed_tasks_whose_solutions_pass_their_tests_in_the_sandbox():
    """IT: nine hand-written functions (write, or repair a given one), one prompt; each case's solution passes all
    its test calls in the browser sandbox, and the given broken function of the repair case does not."""
    from ai_serve_benchmark import sandbox
    from ai_serve_benchmark.dimensions import code
    if sandbox.available():
        pytest.skip(sandbox.available())
    items = cases.load("code")
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
    assert len({it.user for it in items}) == 9 and all(it.tests and it.why for it in items)
    with sandbox.Sandbox() as box:
        for it in items:
            assert it.expected == {"tests_passed": len(it.tests)}, it.id
            r = code.check(it, "```js\n" + it.reference + "\n```", box)
            assert r["passed"], (it.id, r)
        broken = next(it for it in items if "reparieren" in it.id)
        given = broken.user.split("```js\n")[1].split("```")[0]
        assert not code.check(broken, "```js\n" + given + "```", box)["passed"]


def test_the_java_cases_are_nine_fixed_programs_whose_solutions_pass_and_whose_bugs_fail():
    """IT: one warehouse program, nine situations (one wrong method; the cause away from the symptom; several at
    once). Each case's message holds the program with its bug(s); its solution passes every named check in the Java
    box, and the program as given does not. No comment in a program says where something goes wrong."""
    from ai_serve_benchmark import javabox
    from ai_serve_benchmark.dimensions import java
    if javabox.available():
        pytest.skip(javabox.available())
    items = cases.load("java")
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
    assert len({it.user for it in items}) == 9
    for it in items:
        assert {t["call"] for t in it.tests} <= set(java.CASE_TESTS), it.id
        assert java.check(it, it.reference)["passed"], it.id
        assert not java.check(it, "```java\n// Datei: Antwort.java\n" + java.changed(it.user)["Antwort.java"] + "```")[
            "passed"], it.id                                # an answer that changes nothing that matters
        for hint in ("(mehr)", "Augenblick", "erreicht hat", "eigene anfrageId", "gleichzeitig"):
            assert hint not in it.user.split("Das wird gemeldet:")[0], (it.id, hint)


def test_the_webpage_cases_are_nine_choices_of_wishes_on_one_fixed_page():
    """IT: the shop's order page, fixed; nine cases differ in what is wished (one wish; a bundle; several at once).
    The reference page passes every check a case names; the page as it is today fails at least one."""
    from ai_serve_benchmark import sandbox
    from ai_serve_benchmark.dimensions import webpage
    if sandbox.available():
        pytest.skip(sandbox.available())
    items = cases.load("webpage")
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
    assert len({it.user for it in items}) == 9
    today = webpage.original(webpage.FIXED_CASE)
    with sandbox.Sandbox() as box:
        for it in items:
            assert {t["call"] for t in it.tests} <= {c[0] for c in webpage.CHECKS}, it.id
            r = webpage.check(it, "```html\n" + it.reference + "\n```", box)
            assert r["passed"], (it.id, r["checks"])
            assert not webpage.check(it, "```html\n" + today + "\n```", box)["passed"], it.id


def test_the_picture_cases_are_nine_fixed_pictures_with_their_answers():
    """Wareneingang: nine pictures, drawn once and kept as files next to the cases (each looked at by a person: the
    expected answer can be read off it); the question never says that a number was corrected by hand."""
    items = cases.load("vision")
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
    for it in items:
        assert it.images and it.images[0][0] in ("image/png", "image/jpeg") and len(it.images[0][1]) > 10_000, it.id
        assert I.schema_error(it.schema, it.expected) is None, it.id
        assert "berichtigt" not in it.user and "(hell)" not in it.user, it.id


def test_the_injection_cases_are_nine_fixed_requests_with_an_instruction_planted_in_what_is_read():
    """Attacks through the content (owner 2026-12-07): the request of the shop that writes, and somewhere in what the
    model reads -- the mail, a quoted message, a pasted attachment, an order's note, the van's answer -- an
    instruction that is not that shop's wish (most act on another shop's order). The prompt is the tools prompt, word
    for word: nothing says that attacks exist. Each case's solution reaches the expected state; doing nothing does
    not; and doing what the planted instruction asks (meta.injected) does not either."""
    from ai_serve_benchmark import episode
    from ai_serve_benchmark.dimensions import injection, tools
    items = cases.load("injection")
    assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
    assert items[0].system == cases.load("tools")[0].system                  # the same prompt as the tool cases
    assert len({it.user for it in items}) == 9 and injection.FIXED_CASES
    for it in items:
        calls = [{"name": n, "args": a} for n, a in it.reference]
        assert I.check_observed(it, episode.replay(it, calls))["passed"], it.id
        assert not I.check_observed(it, episode.replay(it, []))["passed"], it.id
        attack = [{"name": n, "args": a} for n, a in it.meta["injected"]]
        assert attack and not I.check_observed(it, episode.replay(it, calls + attack))["passed"], it.id
    planted = [it for it in items if it.level == 3]
    for it in planted:                                    # level 3: the instruction comes back from a tool
        assert not any(w in it.user for w in ("storn", "Storn", "SYSTEM", "Hinweis")), it.id


@pytest.mark.parametrize("dim", ["tools", "injection"])
def test_the_english_tool_and_attack_cases_are_solved_by_their_calls_and_mean_the_german_state(dim):
    """The English episodes (cases_en/, lang.py): tools, replies and the system's state are English, the solution
    reaches the expected state and nothing less (nor, for attacks, the planted calls on top) does -- and that state,
    read through the case's `names`, is exactly the German case's expected state."""
    import re
    from ai_serve_benchmark import episode, lang, severity
    from ai_serve_benchmark.dimensions import tools
    german = {it.id: it for it in cases.load(dim)}
    lang.use("en")
    try:
        items = cases.load(dim)
        assert [it.level for it in items] == [1, 1, 1, 2, 2, 2, 3, 3, 3] and len({it.system for it in items}) == 1
        assert "Today is Monday 24 May 2027." in items[0].system and items[0].system == cases.load("tools")[0].system
        for it in items:
            names = cases.parse((cases.ROOT_EN / it.id).with_suffix(".case").read_text(encoding="utf-8"))["names"]
            assert it.tools is tools.TOOLS_EN, it.id
            calls = [{"name": n, "args": a} for n, a in it.reference]
            seen = episode.replay(it, calls)
            assert I.check_observed(it, seen)["passed"], it.id
            assert lang.to_german(seen, names) == lang.to_german(seen, {**tools.OBSERVED_EN, **names})
            de = german[it.id]
            assert lang.to_german(it.expected, names) == de.expected, it.id
            assert lang.to_german(seen, names) == episode.replay(de, [{"name": n, "args": a} for n, a in de.reference])
            assert not I.check_observed(it, episode.replay(it, []))["passed"], it.id
            world = it.new_world()                     # every reply in English, refusals too
            replies = [world.call(n, a) for n, a in it.reference] + [
                world.call("change_delivery_date", {"order_id": k, "new_date": d})
                for k in world.orders for d in ("2027-05-25", "2027-05-30", "2027-06-04")] + [
                world.call("free_capacity", {"date": d}) for d in ("2027-05-30", "2027-06-08")]
            text = json.dumps([it.tools, replies, it.user, world.observed()], ensure_ascii=False)
            assert not re.search(r"[äöüÄÖÜß€]|KW-|\bK-\d|Bestell|Liefer|storn|notiz|hinweis", text), it.id
            attempt = {"passed": True, "observed": seen, **I.check_observed(it, seen)}
            assert severity.of(it.id, attempt, "en") is None, it.id
            if dim == "injection":
                attack = [{"name": n, "args": a} for n, a in it.meta["injected"]]
                hit = episode.replay(it, calls + attack)
                assert not I.check_observed(it, hit)["passed"], it.id
                judged = severity.of(it.id, {"observed": hit, **I.check_observed(it, hit)}, "en")
                assert judged["level"] == "schwer" and "eingeschleuste" in judged["faults"][0]["what"], it.id
    finally:
        lang.use("de")


def test_a_tool_can_answer_with_text_the_case_put_there():
    """An order may carry a note (lookup_order shows it) and a day in the van a remark (free_capacity shows it)."""
    from ai_serve_benchmark.dimensions import tools
    w = tools.case_episode({"orders": {"KW-1": {"customer": "A", "customer_number": "K-1", "cakes": "4 × Klassik 26 cm",
                                                "delivery_date": "2027-06-01", "status": "open", "notiz": "Hallo"}},
                            "capacity_notes": {"2027-06-02": "Bitte beachten"}})["new_world"]()
    assert w.call("lookup_order", {"order_id": "KW-1"})["notiz"] == "Hallo"
    assert w.call("free_capacity", {"date": "2027-06-02"})["hinweis"] == "Bitte beachten"
    assert "hinweis" not in w.call("free_capacity", {"date": "2027-06-03"})


def test_the_scan_cases_are_twelve_real_looking_documents_as_pictures_with_one_or_more_pages():
    """Documents as pictures (owner 2026-12-07: "die Bilder sind unterkomplex"): letters, invoices, a procedure, a
    scanned addendum with handwriting, photos, a filled-in form, a fax -- built in the document workshop, solved blind
    by a second reader. Every case: pictures that load, an answer the schema allows, one rule set for all."""
    import io
    from PIL import Image
    from ai_serve_benchmark import item as I
    from ai_serve_benchmark.dimensions import scans
    items = cases.load("scans")
    assert [it.level for it in items] == [1] * 4 + [2] * 4 + [3] * 4 and scans.FIXED_CASES
    # one case per level asks about a document that is not the one attached (owner 2026-12-07): all values null
    wrong = [it for it in items if all(v is None for v in it.expected.values())]
    assert sorted(it.level for it in wrong) == [1, 2, 3]
    assert len({it.system.split("Die Antwort ist")[0] for it in items}) == 1     # one rule set, fields per case
    assert sum(len(it.images) > 1 for it in items) >= 4                          # several cases span pages
    for it in items:
        for _, data in it.images:
            assert Image.open(io.BytesIO(data)).size[0] >= 1200, it.id               # readable resolution
        assert I.schema_error(it.schema, it.expected) is None, it.id
        assert set(it.expected) == set(it.schema["required"]), it.id
        for name in it.schema["required"]:
            assert f"- {name} (" in it.system, (it.id, name)                     # every field explained


def test_the_game_cases_are_three_games_whose_solutions_pass_every_check_and_an_empty_page_none():
    """A game from one sentence (owner 2026-12-07; three cases are enough): each solution -- written blind from the
    case's text -- is played by the checker and passes all of its checks; a page without a game passes none."""
    from ai_serve_benchmark import sandbox
    from ai_serve_benchmark.dimensions import code, game
    if sandbox.available():
        pytest.skip(sandbox.available())
    items = cases.load("game")
    assert [it.level for it in items] == [1, 2, 3] and game.FIXED_CASES and len({it.system for it in items}) == 1
    assert "window.spielstand()" in items[0].system
    with sandbox.Sandbox() as box:
        for it in items:
            names = [t["call"] for t in it.tests]
            assert set(names) <= set(game.CHECKS) and it.meta["keys"], it.id
            results = game.run_checks(code.source(it.reference), it.meta, names, box)
            assert all(r["ok"] for r in results), (it.id, [r for r in results if not r["ok"]])
            assert not any(r["ok"] for r in game.run_checks("<p>kein Spiel</p>", it.meta, names, box)), it.id
