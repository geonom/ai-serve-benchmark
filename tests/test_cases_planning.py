"""The hand-written planning cases: any plan that breaks no condition is right, so every case carries its
conditions as `check`, and planning.case_derive lists what an answer's plan breaks."""
import json

import pytest

from ai_serve_benchmark import cases, item as I
from ai_serve_benchmark.dimensions import planning

ITEMS = cases.load("planning")
CHECKS = {p.stem: cases.parse(p.read_text(encoding="utf-8"), p.name)["check"]
          for p in (cases.ROOT / "planning").glob("*.case")}


def broken(check, **plan):
    return planning.case_derive(check)({"plan": [{"posten": t, "platz": s} for t, s in plan.items()]})["verstoesse"]


def test_twelve_cases_four_per_level_with_one_prompt_and_one_schema():
    assert [it.level for it in ITEMS] == [1] * 3 + [2] * 3 + [3] * 3 and cases.has("planning")
    assert len({it.system for it in ITEMS}) == 1 and len({json.dumps(it.schema) for it in ITEMS}) == 1
    assert len({it.user for it in ITEMS}) == 9 and len({it.title for it in ITEMS}) == 9
    for it in ITEMS:
        assert "Heute ist Montag, der 24.05.2027." in it.system and it.why and it.derive
        assert it.expected == {"verstoesse": []}
        assert list(it.schema["properties"]) == ["ueberlegung", "plan"]
        for name in ("ueberlegung", "plan", "posten", "platz"):
            assert f"- {name} (" in it.system


@pytest.mark.parametrize("it", ITEMS, ids=lambda it: it.id)
def test_the_plan_in_solution_passes(it):
    answer = json.loads(it.reference)
    assert I.schema_error(it.schema, answer) is None
    assert it.derive(answer) == {"verstoesse": []}
    assert I.check(it, json.dumps(answer))["passed"]
    shouting = {"plan": [{"posten": f" {e['posten'].upper()} ", "platz": e["platz"].upper()} for e in answer["plan"]]}
    assert it.derive(shouting) == {"verstoesse": []}                    # case and outer blanks do not count


@pytest.mark.parametrize("it", ITEMS, ids=lambda it: it.id)
def test_an_empty_plan_fails_and_so_does_everything_in_the_first_slot(it):
    check = CHECKS[it.id.split("/")[1]]
    things = list(check["things"])
    missing = it.derive({"ueberlegung": "", "plan": []})["verstoesse"]
    assert len(missing) == len(things) and all("fehlt im Plan" in v for v in missing)
    assert not I.check(it, json.dumps({"ueberlegung": "", "plan": []}))["passed"]
    assert it.derive({})["verstoesse"] and it.derive({"plan": None})["verstoesse"]
    if it.level > 1:
        first = {"ueberlegung": "", "plan": [{"posten": t, "platz": check["slots"][0]} for t in things]}
        assert it.derive(first)["verstoesse"]
        assert not I.check(it, json.dumps(first))["passed"]


@pytest.mark.parametrize("it", ITEMS, ids=lambda it: it.id)
def test_the_request_names_every_id_of_its_check(it):
    check = CHECKS[it.id.split("/")[1]]
    last = it.user.strip().splitlines()[-1]
    assert last.startswith("Kennungen für den Plan")
    assert all(slot in last for slot in check["slots"])
    assert all(thing in it.user for thing in check["things"])
    known = set(check) - {"things", "slots"}
    assert known and known <= {"allowed", "closed", "capacity", "same", "apart", "after", "not_after"}
    if it.level == 1:
        assert len(known) == 1                                           # leicht: one kind of condition
    else:
        assert len(known) >= 2


BASE = {"things": ["a", "b", "c"], "slots": ["eins", "zwei", "drei"]}


def test_a_thing_missing_twice_unknown_or_in_an_unknown_slot_is_a_violation():
    assert broken(BASE, a="eins", b="eins", c="drei") == []
    assert broken(BASE, a="eins", b="eins") == ["c fehlt im Plan"]
    assert broken(BASE, a="eins", b="eins", c="vier") == ["c: den Platz vier gibt es nicht"]
    assert broken(BASE, a="eins", b="eins", c="drei", d="eins") == ["d ist kein Posten der Anfrage"]
    derive = planning.case_derive(BASE)
    twice = [{"posten": "a", "platz": "eins"}, {"posten": "A", "platz": "zwei"}, {"posten": "b", "platz": "eins"},
             {"posten": "c", "platz": "eins"}, "kein Eintrag", {"posten": "b"}]
    assert sorted(derive({"plan": twice})["verstoesse"]) == ["a steht 2-mal im Plan", "b steht 2-mal im Plan",
                                                              "b: den Platz (leer) gibt es nicht"]


def test_allowed_and_closed_slots():
    check = dict(BASE, allowed={"a": ["zwei", "drei"]}, closed=[{"things": ["b", "c"], "slots": ["eins"]}])
    assert broken(check, a="zwei", b="zwei", c="drei") == []
    assert broken(check, a="eins", b="zwei", c="drei") == ["a auf eins: dort nicht möglich"]
    assert broken(check, a="zwei", b="eins", c="drei") == ["b auf eins: dort ausgeschlossen"]


def test_capacity_counts_sizes_per_slot_and_can_be_limited_to_slots_and_things():
    check = {"things": {"a": 5, "b": 4, "c": 2}, "slots": ["eins", "zwei"],
             "capacity": [{"max": 9}, {"slots": ["zwei"], "max": 5}]}
    assert broken(check, a="eins", b="eins", c="zwei") == []
    assert broken(check, a="eins", b="eins", c="eins") == ["eins: 11 belegt, höchstens 9"]
    assert broken(check, a="zwei", b="eins", c="zwei") == ["zwei: 7 belegt, höchstens 5"]
    only = dict(BASE, capacity=[{"things": ["a", "b"], "max": 1}])        # sizes default to 1
    assert broken(only, a="eins", b="zwei", c="eins") == []
    assert broken(only, a="eins", b="eins", c="eins") == ["eins: 2 belegt, höchstens 1"]


def test_same_apart_and_after():
    assert broken(dict(BASE, same=[["a", "b"]]), a="eins", b="zwei", c="eins") == [
        "a und b liegen nicht auf demselben Platz"]
    assert broken(dict(BASE, same=[["a", "b"]]), a="zwei", b="zwei", c="eins") == []
    apart = dict(BASE, apart=[["a", "b", "c"]])
    assert broken(apart, a="eins", b="zwei", c="drei") == []
    assert broken(apart, a="eins", b="zwei", c="eins") == ["a und c liegen beide auf eins"]
    groups = dict(BASE, apart=[[["a", "b"], "c"]])                       # a and b may meet, neither meets c
    assert broken(groups, a="eins", b="eins", c="zwei") == []
    assert broken(groups, a="eins", b="zwei", c="zwei") == ["b und c liegen beide auf zwei"]
    after = dict(BASE, after=[["a", "b"]])
    assert broken(after, a="zwei", b="eins", c="eins") == []
    assert broken(after, a="eins", b="eins", c="eins") == ["a liegt nicht nach b"]       # strictly later
    assert broken(after, a="eins", b="zwei", c="eins") == ["a liegt nicht nach b"]


def test_not_after_unless_something_lies_between():
    check = dict(BASE, not_after=[{"things": ["a"], "after": ["b"], "unless_between": "c"}])
    assert broken(check, a="eins", b="zwei", c="drei") == []             # a before b
    assert broken(check, a="drei", b="eins", c="zwei") == []             # c between them
    assert broken(check, a="zwei", b="eins", c="drei") == ["a liegt nicht vor b, und c liegt nicht dazwischen"]
    assert broken(check, a="eins", b="eins", c="zwei")                   # the same slot counts as after
    assert broken(check, a="drei", b="zwei", c="eins")                   # c before both does not help
    never = dict(BASE, not_after=[{"things": ["a"], "after": ["b"]}])
    assert broken(never, a="drei", b="eins", c="zwei") == ["a liegt nicht vor b"]
