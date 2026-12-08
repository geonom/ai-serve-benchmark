"""General tools beside a task: they know nothing about a case, and they refuse what they are not for."""
import json

import pytest

from ai_serve_benchmark import cases, episode, toolkit
from ai_serve_benchmark import item as I
from ai_serve_benchmark.dimensions import planning_tools, tables_tools
from ai_serve_benchmark.world import World


def test_the_calculator_works_out_arithmetic_and_nothing_else():
    assert toolkit.calculate("3 * (4 + 5)") == 27 and toolkit.calculate("0.1 + 0.2") == 0.3
    assert toolkit.calculate("aufrunden(250 / 12)") == 21 and toolkit.calculate("abrunden(7.9)") == 7
    assert toolkit.calculate("runden(2.345, 2) + max(1, 2) - min(3, 4) + abs(-1)") == pytest.approx(2.35 + 2 - 3 + 1)
    assert toolkit.calculate("17 // 5") == 3 and toolkit.calculate("17 % 5") == 2 and toolkit.calculate("2 ** 10") == 1024
    for bad in ("__import__('os').system('true')", "open('/etc/passwd')", "x + 1", "'a' * 3", "(1).real", "1 if 1 else 2",
                "[1, 2]", "9 ** 9 ** 9", "1 / 0", "runden(stellen=2)", "1 +", "lambda: 1", "9" * 500):
        with pytest.raises(ValueError):
            toolkit.calculate(bad)
    calc = toolkit.Calculator()
    assert calc.call("rechnen", {"ausdruck": "12 * 12"}) == {"ergebnis": 144}
    assert "fehler" in calc.call("rechnen", {"ausdruck": "zwölf mal zwölf"}) and calc.observed() == {}


def test_the_search_finds_lines_whatever_the_text_is():
    text = "\n".join(f"Zeile {n}: {'Apfel' if n % 10 == 0 else 'Birne'} {n}" for n in range(1, 201))
    s = toolkit.TextSearch(text)
    found = s.call("suchen", {"zeichenfolge": "APFEL"})
    assert found["treffer"] == 20 and found["zeilen"][0] == {"zeile": 10, "text": "Zeile 10: Apfel 10"}
    many = s.call("suchen", {"zeichenfolge": "birne"})
    assert many["treffer"] == 180 and len(many["zeilen"]) == toolkit.SEARCH_SHOWN      # says how many, shows a part
    assert s.call("suchen", {"zeichenfolge": "Kirsche"}) == {"treffer": 0, "zeilen": []}
    assert "fehler" in s.call("suchen", {"zeichenfolge": "e"})
    read = s.call("lesen", {"von": 199, "bis": 400})
    assert [z["zeile"] for z in read["zeilen"]] == [199, 200] and read["zeilen_im_text"] == 200
    assert len(s.call("lesen", {"von": -5, "bis": 500})["zeilen"]) == toolkit.READ_SHOWN


PLAN = [{"posten": "a", "platz": "mo"}, {"posten": "b", "platz": "mo"}, {"posten": "c", "platz": "di"}]


def _check(conditions, plan=PLAN, **more):
    return toolkit.check_plan({"plan": plan, "plaetze": ["mo", "di", "mi"], "bedingungen": conditions, **more})


def test_the_checker_names_what_a_plan_breaks_of_the_conditions_it_is_given():
    assert _check([]) == {"verstoesse": []}                                         # no conditions: nothing broken
    assert _check([{"art": "hoechstens", "anzahl": 2}]) == {"verstoesse": []}
    assert len(_check([{"art": "hoechstens", "anzahl": 1}])["verstoesse"]) == 1
    assert _check([{"art": "hoechstens", "anzahl": 1, "plaetze": ["di"]}]) == {"verstoesse": []}
    assert len(_check([{"art": "hoechstens", "anzahl": 3}], groessen={"a": 3, "b": 1})["verstoesse"]) == 1   # sizes count
    assert len(_check([{"art": "nur_an", "posten": ["c"], "plaetze": ["mo", "mi"]}])["verstoesse"]) == 1
    assert _check([{"art": "nur_an", "posten": ["c"], "plaetze": ["di"]}]) == {"verstoesse": []}
    assert len(_check([{"art": "nicht_an", "posten": ["a", "c"], "plaetze": ["mo"]}])["verstoesse"]) == 1
    assert len(_check([{"art": "getrennt", "posten": ["a", "b", "c"]}])["verstoesse"]) == 1
    assert len(_check([{"art": "zusammen", "posten": ["a", "c"]}])["verstoesse"]) == 1
    assert _check([{"art": "spaeter_als", "posten": ["c"], "bezug": "a"}]) == {"verstoesse": []}
    assert len(_check([{"art": "spaeter_als", "posten": ["b"], "bezug": "a"}])["verstoesse"]) == 1          # same slot
    assert len(_check([], plan=PLAN + [{"posten": "d", "platz": "so"}])["verstoesse"]) == 1                 # no such slot
    for incomplete in ([{"art": "hoechstens"}], [{"art": "nur_an", "posten": ["a"]}], [{"art": "getrennt", "posten": ["a"]}],
                       [{"art": "spaeter_als", "posten": ["a"]}], [{"art": "nicht_an", "posten": ["x"], "plaetze": ["mo"]}],
                       [{"art": "nur_an", "posten": ["a"], "plaetze": ["so"]}]):
        assert "fehler" in _check(incomplete), incomplete
    assert "fehler" in toolkit.PlanChecker().call("pruefen", {"plan": [], "plaetze": [], "bedingungen": []})


def test_no_tool_is_told_anything_about_a_case():
    """The worlds are made without the case: the same calculator and checker for every item."""
    for dim in (tables_tools, planning_tools):
        items = dim.build(World(1))
        assert len(items) == 9 and all(it.new_world is dim.MAKE and it.max_rounds == 6 for it in items)
        plain = {it.id.split("/", 1)[1]: it for it in cases.load(dim.OF)}
        for it in items:
            base = plain[it.id.split("/", 1)[1]]
            assert (it.user, it.schema, it.expected, it.level) == (base.user, base.schema, base.expected, base.level)
            work = it.system[:-len(dim.HOW)].rstrip()      # the case's text without its answer form, then the tools
            assert it.system.endswith(dim.HOW) and "sechs Runden" in it.system
            assert work + "\n\n" + it.answer_form == base.system.rstrip()
            assert (it.derive is None) == (base.derive is None)                 # scored as without the tool


def test_an_episode_with_a_schema_ends_with_the_answer_in_that_form():
    import json
    it = tables_tools.build(World(1))[0]
    right = json.dumps({"rechenweg": "…", **it.expected})
    said = iter([{"content": None, "tool_calls": [{"id": "1", "function": {"name": "rechnen",
                                                                            "arguments": '{"ausdruck": "6 * 7"}'}}]},
                 {"content": "Ich bin fertig."}])
    seen = {}

    def close(messages):
        seen["messages"] = messages
        return {"content": right}
    played = episode.play(it, lambda messages, tools: next(said), close)
    assert played["calls"] == [{"name": "rechnen", "args": {"ausdruck": "6 * 7"}, "result": {"ergebnis": 42}}]
    # the form comes as a message of its own, so the chatter stays and the turns alternate (Mistral's template)
    assert seen["messages"][-1] == {"role": "assistant", "content": "Ich bin fertig."} and played["final"] == right
    assert I.check(it, played["final"])["passed"]
    never = episode.play(it, lambda messages, tools: {"content": None, "tool_calls": [
        {"id": "1", "function": {"name": "rechnen", "arguments": '{"ausdruck": "1+1"}'}}]}, close)
    assert len(never["calls"]) == 6 and never["stats"]["loops_stopped"] == 1 and never["final"] == right


def test_the_time_saving_tools_take_lists_keep_conditions_and_hand_in_the_last_plan():
    calc = toolkit.Calculator()
    got = calc.call("rechnen", {"ausdruecke": ["2 + 3", "x", "aufrunden(7 / 2)"]})["ergebnisse"]
    assert [g.get("ergebnis") for g in got] == [5, None, 4] and "fehler" in got[1]
    book = toolkit.PlanBook()
    assert "fehler" in book.call("pruefen", {"plan": PLAN}) and "fehler" in book.call("abgeben", {})
    assert book.call("bedingungen_festlegen", {"plaetze": ["mo", "di", "mi"], "bedingungen": [
        {"art": "hoechstens", "anzahl": 1}]}) == {"festgelegt": 1}
    assert len(book.call("pruefen", {"plan": PLAN})["verstoesse"]) == 1          # a and b share mo
    better = [{"posten": "a", "platz": "mo"}, {"posten": "b", "platz": "mi"}, {"posten": "c", "platz": "di"}]
    assert book.call("pruefen", {"plan": better}) == {"verstoesse": []}
    assert book.answer() is None and book.call("abgeben", {}) == {"abgegeben": True}
    assert book.answer() == {"ueberlegung": "", "plan": better}


def test_an_answer_given_in_form_or_handed_in_by_a_tool_needs_no_further_request():
    from ai_serve_benchmark.dimensions import planning_tools_fast, tables_tools_fast
    t = tables_tools_fast.build(World(1))[0]
    right = json.dumps({"rechenweg": "…", **t.expected})
    asked = []
    said = iter([{"content": None, "tool_calls": [{"id": "1", "function": {
        "name": "rechnen", "arguments": json.dumps({"ausdruecke": ["283 - 241"]})}}]}, {"content": right}])
    played = episode.play(t, lambda m, tools: next(said), lambda m: asked.append(1) or {"content": "{}"})
    assert played["final"] == right and played["stats"]["answer"] == "in_turn" and not asked
    p = next(it for it in planning_tools_fast.build(World(1)) if it.level == 1)
    plan = json.loads(cases.load("planning")[0].reference)["plan"] if p.id.endswith(cases.load("planning")[0].id.split("/")[1]) else []
    calls = [("bedingungen_festlegen", {"plaetze": ["x"], "bedingungen": []}), ("pruefen", {"plan": plan}), ("abgeben", {})]
    said = iter([{"content": None, "tool_calls": [{"id": str(n), "function": {"name": c, "arguments": json.dumps(a)}}]}
                 for n, (c, a) in enumerate(calls)] + [{"content": "fertig"}])
    played = episode.play(p, lambda m, tools: next(said), lambda m: asked.append(1) or {"content": "{}"})
    assert played["stats"]["answer"] == "from_tool" and json.loads(played["final"])["plan"] == plan and not asked
    if plan:
        assert I.check(p, played["final"])["passed"]


def test_tool_variants_with_a_schema_get_the_answer_form_only_at_the_end():
    from ai_serve_benchmark.dimensions import planning_tools, tables_tools
    from ai_serve_benchmark.world import World
    for dim in (tables_tools, planning_tools):
        for it in dim.build(World(1)):
            assert "JSON" not in it.system and "genau diesen Feldern" not in it.system, it.id
            assert it.system.endswith(dim.HOW)
            assert it.answer_form.startswith("Antworte nur mit dem JSON-Objekt.")
            assert "genau diesen Feldern" in it.answer_form


def test_the_calculator_rounds_as_a_merchant_and_reads_binary_noise_away():
    from ai_serve_benchmark.toolkit import calculate
    assert calculate("runden(2.675, 2)") == 2.68 and calculate("runden(0.125, 2)") == 0.13
    assert calculate("runden(-2.5)") == -3 and calculate("runden(2.4)") == 2
    assert calculate("aufrunden(0.07*100)") == 7 and calculate("abrunden(0.29*100)") == 29


def test_every_privacy_tool_variant_says_what_its_tools_do():
    from ai_serve_benchmark.dimensions import privacy_tools
    from ai_serve_benchmark.world import World
    plain = privacy_tools.build(World(1), plain=True)[0]
    assert "suchen zählt, wie oft" in plain.system and "zeigt, wo" not in plain.system
    shown = privacy_tools.build(World(1), shown=True)[0]
    assert "zeigt den Text danach" in shown.tools[1]["function"]["description"]


def test_an_answer_without_any_tool_call_keeps_the_roles_alternating():
    # Mistral's template refuses two user messages in a row (2026-12-07, Ministral 14B): when the model answers at
    # once without a tool, its words stay, so the request for the form follows an assistant message
    import json
    it = tables_tools.build(World(1))[0]
    seen = {}

    def close(messages):
        seen["roles"] = [m["role"] for m in messages]
        return {"content": json.dumps({"rechenweg": "…", **it.expected})}
    episode.play(it, lambda messages, tools: {"content": "Das sind 42."}, close)
    assert seen["roles"] == ["system", "user", "assistant"]


def _mistral_ok(messages):
    """Mistral's chat template: after the system message, user messages and assistant answers without tool calls
    must alternate, starting with the user; tool calls and their results do not count."""
    turns = [m["role"] for m in messages if m["role"] == "user" or (m["role"] == "assistant" and not m.get("tool_calls"))]
    return all(r == ("user" if i % 2 == 0 else "assistant") for i, r in enumerate(turns))


def test_asking_for_the_form_after_tool_rounds_keeps_the_turns_alternating():
    import json
    it = tables_tools.build(World(1))[0]
    assert it.answer_form
    call = {"content": None, "tool_calls": [{"id": "1", "function": {"name": "rechnen", "arguments": '{"ausdruck": "6 * 7"}'}}]}
    seen = {}

    def close(messages):          # what the runner sends: the form as a message of its own
        if episode.last_turn(messages) == "user":
            messages = messages + [{"role": "assistant", "content": ""}]
        seen["m"] = messages + [{"role": "user", "content": it.answer_form}]
        return {"content": json.dumps({"rechenweg": "…", **it.expected})}
    said = iter([call, {"content": "Fertig."}])
    episode.play(it, lambda m, tools: next(said), close)
    assert _mistral_ok(seen["m"]) and seen["m"][-2]["content"] == "Fertig."
    episode.play(it, lambda m, tools: call, close)                       # rounds used up, no answer at all
    assert _mistral_ok(seen["m"])
