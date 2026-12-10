"""The general tools and the tool variants in an English run (lang.py): English tool names, descriptions,
parameters, messages and result keys; scoring unchanged; a German run untouched. Uses small English cases written
into a tmp folder, so it runs before (and independent of) the translated cases."""
import json
import re

import pytest

from ai_serve_benchmark import cases, episode, item as I, lang, toolkit
from ai_serve_benchmark.dimensions import (planning_tools, planning_tools_fast, privacy_tools, privacy_tools_long,
                                           privacy_tools_plain, privacy_tools_shown, tables_tools, tables_tools_fast)
from ai_serve_benchmark.world import World

VARIANTS = (tables_tools, tables_tools_fast, planning_tools, planning_tools_fast, privacy_tools, privacy_tools_plain,
            privacy_tools_shown, privacy_tools_long)
# words that would only be there if a German text slipped through
GERMAN = re.compile(r"[äöüßÄÖÜ€]|\b(und|oder|der|die|das|nicht|Runden?|Posten|Platz|plaetze|Zeichenfolge|suchen|"
                    r"ersetzen|rechnen|pruefen|abgeben|bedingungen|fehler|treffer|zeilen|Rechner|Prüfer|du|dich)\b")

TABLE = """title: Flour for a batch
why: A small sum.
=== system
You work in accounts at Whitecrumb Ltd. Today is Monday 24 May 2027.

Work out what the flour costs.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- working (text): your working
- total_gbp (number): the cost in pounds
=== user
3 sacks at £12.50.
=== schema
{"type": "object", "additionalProperties": false, "required": ["working", "total_gbp"],
 "properties": {"working": {"type": "string"}, "total_gbp": {"type": "number"}}}
=== expected
{"total_gbp": 37.5}
=== solution
{"working": "3 * 12.50", "total_gbp": 37.5}
=== names
{"working": "rechenweg", "total_gbp": "summe_eur"}
"""

PLAN = """title: Two meetings
why: Two things apart.
=== system
You work in planning at Whitecrumb Ltd. Today is Monday 24 May 2027.

What is planned is called an item here; where it goes is called a slot. Make the plan.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- reasoning (text): your reasoning
- plan (list): one entry per item
  - item (text): the item's id
  - slot (text): the slot's id
=== user
Put recipe and purchasing at different times: 09:00 or 10:00.
=== schema
{"type": "object", "additionalProperties": false, "required": ["reasoning", "plan"],
 "properties": {"reasoning": {"type": "string"}, "plan": {"type": "array", "items": {"type": "object",
  "additionalProperties": false, "required": ["item", "slot"],
  "properties": {"item": {"type": "string"}, "slot": {"type": "string"}}}}}}
=== expected
{"verstoesse": []}
=== check
{"things": ["recipe", "purchasing"], "slots": ["09:00", "10:00"], "apart": [["recipe", "purchasing"]]}
=== solution
{"reasoning": "apart", "plan": [{"item": "recipe", "slot": "09:00"}, {"item": "purchasing", "slot": "10:00"}]}
=== names
{"reasoning": "ueberlegung", "item": "posten", "slot": "platz"}
"""

PRIVACY = """title: A review
why: A name in a review.
=== system
You prepare texts for passing on at Whitecrumb Ltd. Today is Monday 24 May 2027.

The receiving department should be able to work on the matter without learning who it is about. """ \
    + privacy_tools.SAID_EN + """

Rules:
1. Black out names.
2. Black out what identifies a person with other details.
3. Keep what the receiving department needs.
4. Give each passage word for word, at least three characters long.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- redact (list): every passage to black out
=== user
Passed on to: Marketing

Lovely cakes. Thanks to your driver, Mr Dobson.
=== schema
{"type": "object", "additionalProperties": false, "required": ["redact"],
 "properties": {"redact": {"type": "array", "items": {"type": "string"}}}}
=== check
{"text": "Passed on to: Marketing\\n\\nLovely cakes. Thanks to your driver, Mr Dobson.",
 "muss_weg": ["Dobson"], "muss_bleiben": ["Lovely cakes"]}
=== expected
{"noch_lesbar": [], "verloren": []}
=== solution
{"redact": ["Dobson"]}
=== names
{"redact": "schwaerzen"}
"""


@pytest.fixture
def english(tmp_path, monkeypatch):
    for dim, slug, text in (("tables", "leicht-flour", TABLE), ("planning", "leicht-meetings", PLAN),
                            ("privacy", "leicht-review", PRIVACY)):
        (tmp_path / dim).mkdir()
        (tmp_path / dim / f"{slug}.case").write_text(text, encoding="utf-8")
    monkeypatch.setattr(cases, "ROOT_EN", tmp_path)
    lang.use("en")
    yield tmp_path
    lang.use("de")


def _built(dim):
    return [(it.id, it.system, it.answer_form, json.dumps(it.tools, ensure_ascii=False), repr(it.reference))
            for it in dim.build(World(1))]


def test_every_variant_in_english_shows_no_german(english):
    for dim in VARIANTS:
        items = dim.build(World(1))
        assert items, dim.ID
        for it in items:
            seen = it.system + "\n" + json.dumps(it.tools, ensure_ascii=False)
            assert not GERMAN.search(seen), (it.id, GERMAN.search(seen).group(0))
            assert "JSON" not in it.system or dim in (tables_tools_fast, planning_tools_fast), it.id
    work = tables_tools.build(World(1))[0]
    assert work.answer_form.startswith(toolkit.FORM_START_EN) and work.system.endswith(tables_tools.HOW_EN)


def test_split_form_cuts_an_english_prompt_at_its_form(english):
    assert toolkit.split_form("Work.\n\nAnswer only with the JSON object.\n\nFields.") == (
        "Work.", "Answer only with the JSON object.\n\nFields.")
    with pytest.raises(ValueError):          # an English run does not look for the German line
        toolkit.split_form("Arbeit.\n\nAntworte nur mit dem JSON-Objekt.\n\nFelder.")


def test_the_calculator_speaks_english(english):
    calc = toolkit.Calculator()
    assert calc.call("calculate", {"expression": "round_up(250 / 12) + round(2.675, 2) + round_down(1.9)"}) == {
        "result": 21 + 2.68 + 1}
    assert calc.call("calculate", {"expression": "1 / 0"}) == {"error": "division by zero"}
    assert calc.call("calculate", {"expression": "aufrunden(1.5)"})["error"].startswith("only numbers")
    got = calc.call("calculate", {"expressions": ["2 + 3", "(", "2 ** 100"]})["results"]
    assert got[0] == {"expression": "2 + 3", "result": 5}
    assert got[1]["error"] == "not a valid arithmetic expression" and got[2]["error"] == "the power is too large"
    assert toolkit.calc_tools()[0]["function"]["name"] == "calculate"


def test_the_text_search_speaks_english(english):
    s = toolkit.TextSearch("alpha\nbeta\nalphabet")
    assert s.call("search", {"string": "ALPHA"}) == {"hits": 2, "lines": [{"line": 1, "text": "alpha"},
                                                                          {"line": 3, "text": "alphabet"}]}
    assert s.call("search", {"string": "a"}) == {"error": "at least two characters"}
    assert s.call("read", {"from": 2, "to": 9}) == {"lines_in_text": 3, "lines": [{"line": 2, "text": "beta"},
                                                                                  {"line": 3, "text": "alphabet"}]}
    assert [t["function"]["name"] for t in toolkit.search_tools()] == ["search", "read"]


PLAN_EN = [{"item": "a", "slot": "mo"}, {"item": "b", "slot": "mo"}, {"item": "c", "slot": "tu"}]


def _check(conditions, **more):
    return toolkit.PlanChecker().call("check", {"plan": PLAN_EN, "slots": ["mo", "tu", "we"],
                                                "conditions": conditions, **more})


def test_the_plan_checker_takes_english_and_answers_in_english(english):
    assert _check([{"kind": "at_most", "count": 1}]) == {"violations": ["mo: 2 taken, at most 1"]}
    assert _check([{"kind": "apart", "items": ["a", "b"]}]) == {"violations": ["a and b are both in mo"]}
    assert _check([{"kind": "together", "items": ["a", "b", "c"]}]) == {
        "violations": ["a and b and c are not in the same slot"]}
    assert _check([{"kind": "only_in", "items": ["a"], "slots": ["tu"]}]) == {"violations": ["a in mo: not possible there"]}
    assert _check([{"kind": "not_in", "items": ["c"], "slots": ["tu"]}]) == {"violations": ["c in tu: excluded there"]}
    assert _check([{"kind": "later_than", "items": ["a"], "reference": "c"}]) == {"violations": ["a is not after c"]}
    assert _check([{"kind": "at_most", "count": 2, "items": ["a", "b"]}], sizes={"a": 2}) == {
        "violations": ["mo: 3 taken, at most 2"]}
    assert _check([{"kind": "apart", "items": ["a", "c"]}]) == {"violations": []}
    assert _check([{"kind": "at_most"}]) == {"error": "Condition 1: at_most needs count"}
    assert _check([{"kind": "only_in", "items": ["a"]}]) == {"error": "Condition 1: only_in needs items and slots"}
    assert _check([{"kind": "apart", "items": ["a"]}]) == {"error": "Condition 1: apart needs at least two items"}
    assert _check([{"kind": "later_than", "items": ["a"]}])["error"].startswith("Condition 1: later_than needs")
    assert _check([{"kind": "apart", "items": ["a", "zz"]}])["error"].startswith("Condition 1: unknown (neither")
    assert toolkit.PlanChecker().call("check", {"plan": [], "slots": [], "conditions": []}) == {
        "error": "plan and slots must not be empty"}
    assert toolkit.PlanChecker().call("check", {"plan": [{"slot": "mo"}], "slots": ["mo"], "conditions": []}) == {
        "error": "cannot be checked: 'item'"}
    odd = toolkit.PlanChecker().call("check", {"plan": PLAN_EN + [{"item": "a", "slot": "xx"}, {"item": "d", "slot": ""}],
                                               "slots": ["mo", "tu"], "conditions": []})
    assert odd == {"violations": ["a appears 2 times in the plan", "a: there is no slot xx",
                                  "d: there is no slot (empty)"]}


def test_every_checker_message_has_an_english_form():
    # the not_after messages too, which only cases' checks produce
    assert toolkit._violation_en("x liegt nicht vor y") == "x is not before y"
    assert toolkit._violation_en("x liegt nicht vor y, und z liegt nicht dazwischen") == (
        "x is not before y, and z is not in between")
    assert toolkit._violation_en("p fehlt im Plan") == "p is missing from the plan"


def test_the_plan_book_speaks_english_and_hands_in_in_the_cases_names(english):
    book = toolkit.PlanBook({"ueberlegung": "reasoning", "posten": "item", "platz": "slot"})
    assert book.call("check", {"plan": PLAN_EN}) == {"error": "call set_conditions first"}
    assert book.call("hand_in", {}) == {"error": "no plan checked yet"}
    assert book.call("set_conditions", {"slots": ["mo", "tu"], "conditions": [
        {"kind": "apart", "items": ["a", "b"]}]}) == {"set": 1}
    assert book.call("check", {"plan": PLAN_EN}) == {"violations": ["a and b are both in mo"]}
    assert book.call("hand_in", {}) == {"handed_in": True}
    assert book.answer() == {"reasoning": "", "plan": PLAN_EN}


def test_a_plan_handed_in_in_english_fits_the_english_cases_schema(english):
    p = planning_tools_fast.build(World(1))[0]
    plan = [{"item": "recipe", "slot": "09:00"}, {"item": "purchasing", "slot": "10:00"}]
    calls = [("set_conditions", {"slots": ["09:00", "10:00"], "conditions": [
        {"kind": "apart", "items": ["recipe", "purchasing"]}]}), ("check", {"plan": plan}), ("hand_in", {})]
    said = iter([{"content": None, "tool_calls": [{"id": str(n), "function": {"name": c, "arguments": json.dumps(a)}}]}
                 for n, (c, a) in enumerate(calls)] + [{"content": "done"}])
    played = episode.play(p, lambda m, tools: next(said), lambda m: {"content": "{}"})
    assert played["stats"]["answer"] == "from_tool" and [c["result"] for c in played["calls"]][1] == {"violations": []}
    assert I.schema_error(p.schema, json.loads(played["final"])) is None
    assert json.loads(played["final"])["plan"] == plan


def test_blacking_out_in_english_scores_as_in_german(english):
    for dim, shown in ((privacy_tools, False), (privacy_tools_shown, True), (privacy_tools_plain, False)):
        it = dim.build(World(1))[0]
        assert privacy_tools.DONE_EN in it.system and privacy_tools.RULE_4_EN in it.system
        assert it.reference == [("replace", {"string": "Dobson"})]
        doc = it.new_world()
        found = doc.call("search", {"string": "dobson" if dim is not privacy_tools_plain else "Dobson"})
        assert found["hits"] == 1 and ("places" in found) == (dim is not privacy_tools_plain)
        done = doc.call("replace", {"string": "Dobson"})
        assert done["blacked_out"] == 1 and ("text_now" in done) == shown
        assert doc.observed() == it.expected == {"noch_lesbar": [], "verloren": []}       # scored as before
    assert "24 rounds" in privacy_tools_long.build(World(1))[0].system
    assert "six rounds" in privacy_tools_plain.build(World(1))[0].system
    assert "search counts how often" in privacy_tools_plain.build(World(1))[0].system


def test_an_english_run_leaves_the_german_one_as_it_was(tmp_path, monkeypatch):
    before = {dim.ID: _built(dim) for dim in VARIANTS}
    monkeypatch.setattr(cases, "ROOT_EN", tmp_path)
    for dim, slug, text in (("tables", "leicht-flour", TABLE), ("planning", "leicht-meetings", PLAN),
                            ("privacy", "leicht-review", PRIVACY)):
        (tmp_path / dim).mkdir()
        (tmp_path / dim / f"{slug}.case").write_text(text, encoding="utf-8")
    lang.use("en")
    try:
        for dim in VARIANTS:
            dim.build(World(1))
    finally:
        lang.use("de")
    assert {dim.ID: _built(dim) for dim in VARIANTS} == before
    assert tables_tools.build(World(1))[0].tools is toolkit.CALC_TOOLS
    assert planning_tools_fast.build(World(1))[0].new_world is toolkit.PlanBook
