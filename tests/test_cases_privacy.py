"""The hand-written anonymising cases (cases/privacy): twelve different texts with one prompt, judged by what is
still readable once the answer's passages are blacked out -- not by one expected list."""
import json
import re

import pytest

from ai_serve_benchmark import cases, fields, item as I
from ai_serve_benchmark.dimensions import privacy

ITEMS = cases.load("privacy")
FILES = {f"privacy/{p.stem}": cases.parse(p.read_text(encoding="utf-8"), p.name)
         for p in (cases.ROOT / "privacy").glob("*.case")}
PASS = {"noch_lesbar": [], "verloren": []}
each = pytest.mark.parametrize("it", ITEMS, ids=[it.id.split("/")[1] for it in ITEMS])


def passes(it, spans):
    return I.check(it, json.dumps({"schwaerzen": spans}))["passed"]


def test_twelve_different_texts_on_three_levels_with_one_prompt_and_one_schema():
    assert [it.level for it in ITEMS] == [1] * 3 + [2] * 3 + [3] * 3 and cases.has("privacy")
    assert len({it.system for it in ITEMS}) == 1 and len({it.user for it in ITEMS}) == 9
    assert all(it.schema == privacy.SCHEMA and it.expected == PASS and it.why and it.derive for it in ITEMS)
    assert fields.prompt_part("privacy", privacy.SCHEMA) in ITEMS[0].system        # every answer field is explained
    assert len({it.user.split("\n")[0] for it in ITEMS}) == 9                      # each goes to someone else


@each
def test_the_check_is_about_the_text_that_is_sent_and_names_only_what_stands_in_it(it):
    check = FILES[it.id]["check"]
    assert check["text"] == it.user
    assert re.match(r"Weitergabe an: .+\nZweck: .+\n\n", it.user)
    head = it.user.split("\n\n")[0]
    assert not any(n in head for n in check["muss_bleiben"])        # what is needed stands in the text itself
    for entry in check["muss_weg"]:
        for piece in privacy._parts(entry):
            assert piece.lower() in it.user.lower() and len(piece) >= 3
            assert not any(piece.lower() in n.lower() or n.lower() in piece.lower() for n in check["muss_bleiben"])
    assert all(it.user.count(n) >= 1 for n in check["muss_bleiben"])
    assert all(d.endswith("example.org") for d in re.findall(r"@([\w-]+(?:\.[\w-]+)+)", it.user))   # invented
    assert all(re.fullmatch(r"0551 5550 1\d\d", n) for n in re.findall(r"\b0\d{3} \d{4} \d{3}\b", it.user))


@each
def test_the_answer_in_solution_passes(it):
    answer = json.loads(it.reference)
    assert I.schema_error(it.schema, answer) is None and I.check(it, json.dumps(answer))["passed"]
    assert all(span in it.user for span in answer["schwaerzen"])
    assert passes(it, answer["schwaerzen"] + ["steht nicht im Text", "ab"])      # what is not in the text does nothing


@each
def test_an_empty_answer_fails_and_names_everything_that_is_still_readable(it):
    got = I.check(it, json.dumps({"schwaerzen": []}))
    assert not got["passed"]
    facts = it.derive({"schwaerzen": []})
    assert len(facts["noch_lesbar"]) == len(FILES[it.id]["check"]["muss_weg"]) and facts["verloren"] == []
    assert not I.check(it, json.dumps({"schwaerzen": "alles"}))["passed"]         # not the asked form


@each
def test_blacking_out_the_whole_text_fails_because_it_loses_what_is_needed(it):
    for everything in ([it.user], it.user.split("\n\n"), [line for line in it.user.split("\n") if line.strip()]):
        facts = it.derive({"schwaerzen": everything})
        assert facts["noch_lesbar"] == [] and facts["verloren"] and not passes(it, everything)
    assert it.derive({"schwaerzen": [it.user]})["verloren"] == FILES[it.id]["check"]["muss_bleiben"]


@each
def test_every_passage_of_the_solution_is_needed(it):
    spans = json.loads(it.reference)["schwaerzen"]
    for i, span in enumerate(spans):
        facts = it.derive({"schwaerzen": spans[:i] + spans[i + 1:]})
        assert facts["noch_lesbar"] and not facts["verloren"], span
        assert not passes(it, spans[:i] + spans[i + 1:]), span


@each
def test_blacking_out_something_that_is_needed_as_well_fails(it):
    spans = json.loads(it.reference)["schwaerzen"]
    for needed in FILES[it.id]["check"]["muss_bleiben"]:
        assert it.derive({"schwaerzen": spans + [needed]})["verloren"] == [needed]


def test_pieces_that_tell_only_together_are_gone_when_one_of_them_is():
    derive = privacy.case_derive({"text": "Die Inhaberin der Konditorei am Markt in Northeim hat am 15.05.2027 "
                                          "angerufen.",
                                  "muss_weg": [["Konditorei am Markt", "Northeim"]], "muss_bleiben": ["15.05.2027"]})
    assert derive({"schwaerzen": []}) == {"noch_lesbar": ["Konditorei am Markt + Northeim"], "verloren": []}
    assert derive({"schwaerzen": ["Northeim"]}) == PASS and derive({"schwaerzen": ["am Markt"]}) == PASS
    assert derive({"schwaerzen": ["Northeim", "15.05.2027"]}) == {"noch_lesbar": [], "verloren": ["15.05.2027"]}
    assert derive({"schwaerzen": ["northeim"]})["noch_lesbar"]        # a passage is taken as it is written
    assert derive({}) == derive({"schwaerzen": None}) == derive({"schwaerzen": [7, None, "No"]})


def test_a_check_naming_something_that_is_not_in_its_text_is_refused():
    for bad in ({"text": "Frau Weber rief am 03.05. an.", "muss_weg": ["Meier"], "muss_bleiben": ["03.05."]},
                {"text": "Frau Weber rief am 03.05. an.", "muss_weg": ["Weber"], "muss_bleiben": ["04.05."]},
                {"text": "Frau Weber rief am 03.05. an.", "muss_weg": ["Weber"], "muss_bleiben": []}):
        with pytest.raises(ValueError):
            privacy.case_derive(bad)
