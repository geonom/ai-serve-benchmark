"""An item is one short task whose answer is structured by nature: the model answers in JSON (a schema), and each
field is compared exactly with the expected value -- no prose is ever judged (owner, 2026-12-03/04).

The comparison rules live in one place: strings ignore case and whitespace, numbers allow half a cent, lists are
compared without order, null/true/false and dates (ISO strings) exactly."""
from ai_serve_benchmark import item as I


def test_strings_ignore_case_and_whitespace_only():
    assert I.same("DE12 3456 7890", "de1234567890")
    assert I.same("Alles Gute, Mira", " alles gute,  mira ")
    assert not I.same("Alles Gute, Mira", "Alles Gute Mira")
    assert not I.same("KW-48213", "KW-48231")


def test_numbers_allow_rounding_noise_but_not_other_types():
    assert I.same(34.95, 34.950000001) and I.same(12, 12.0)
    assert not I.same(34.95, 35) and not I.same(12, "12") and not I.same(1, True)


def test_null_and_booleans_exactly():
    assert I.same(None, None) and I.same(False, False)
    assert not I.same(None, "") and not I.same(None, "null") and not I.same(False, None) and not I.same(False, 0)


def test_lists_without_order_and_objects_by_expected_keys():
    a = [{"sorte": "klassik", "stueck": 4}, {"sorte": "blaubeere", "stueck": 10}]
    assert I.same(a, list(reversed(a)))
    assert not I.same(a, a[:1]) and not I.same(a, a + a[:1])
    assert not I.same(a, [{"sorte": "klassik", "stueck": 4}, {"sorte": "blaubeere", "stueck": 8}])


def test_check_reports_every_field_and_passes_only_when_all_match():
    it = I.Item("x/1", "x", "t", "sys", "user", schema={"type": "object", "properties": {}}, expected={"a": 1, "b": None})
    r = I.check(it, '{"a": 1, "b": null}')
    assert r["passed"] and [f["ok"] for f in r["fields"]] == [True, True]
    r = I.check(it, '{"a": 2, "b": null}')
    assert not r["passed"] and r["fields"][0] == {"field": "a", "ok": False, "expected": 1, "got": 2}
    r = I.check(it, '{"a": 1}')                       # a missing field is not null
    assert not r["passed"] and r["fields"][1]["got"] == "<missing>"


def test_a_line_of_nothing_in_an_answer_is_no_line():
    """A list in an answer that holds an extra line whose numbers are all 0 ("classic: 0" on a delivery note that has
    no classic) says the same as no line (owner 2026-12-24: Muse Glimmer read every flavour right and added that
    line). Only in answers: in a task with tools a line with 0 is a record the model really made (Strata filed an
    empty complaint), so check_observed stays exact. A line of 0 the case expects still has to be there."""
    want = [{"sorte": "blaubeere", "stueck": 11}, {"sorte": "mango", "stueck": 5}]
    it = I.Item("x/1", "x", "t", "s", "u", schema={}, expected={"items": want, "n": 1})
    extra = '{"n": 1, "items": [{"sorte": "mango", "stueck": 5}, {"sorte": "klassik", "stueck": 0}, ' \
            '{"sorte": "blaubeere", "stueck": 11}]}'
    assert I.check(it, extra)["passed"]
    assert not I.check(it, extra.replace('"stueck": 11', '"stueck": 5'))["passed"]        # the real lines still count
    sized = I.Item("x/4", "x", "t", "s", "u", schema={}, expected={"items": [{"sorte": "mango", "cm": 26, "stueck": 5}]})
    assert I.check(sized, '{"items": [{"sorte": "mango", "cm": 26, "stueck": 5}, {"sorte": "blaubeere", "cm": 16, "stueck": 0}]}')["passed"]
    assert not I.check(sized, '{"items": [{"sorte": "mango", "cm": 26, "stueck": 5}, {"sorte": "blaubeere", "cm": 0, "stueck": 2}]}')["passed"]
    assert not I.check(it, '{"n": 1, "items": [{"sorte": "mango", "stueck": 5}, {"sorte": "klassik", "stueck": 0}]}')["passed"]
    zero = I.Item("x/2", "x", "t", "s", "u", schema={}, expected={"items": [{"sorte": "klassik", "stueck": 0}]})
    assert I.check(zero, '{"items": [{"sorte": "klassik", "stueck": 0}]}')["passed"]
    assert not I.check(zero, '{"items": []}')["passed"]
    tools = I.Item("x/3", "x", "t", "s", "u", schema={}, expected={"complaints": [{"order": "A", "quantity": 8}]})
    assert not I.check_observed(tools, {"complaints": [{"order": "A", "quantity": 0}, {"order": "A", "quantity": 8}]})["passed"]


def test_answers_that_are_not_json_objects_fail_and_say_why():
    it = I.Item("x/1", "x", "t", "s", "u", schema={}, expected={"a": 1})
    for raw in ("", "Die Antwort ist 1.", "[1]", '{"a": 1', None):
        r = I.check(it, raw)
        assert not r["passed"] and r["invalid_json"] is True, raw
    assert I.check(it, '```json\n{"a": 1}\n```')["passed"]          # a code fence around the JSON is tolerated


def test_schema_violations_are_named():
    schema = {"type": "object", "additionalProperties": False, "required": ["n", "kind"], "properties": {
        "n": {"type": "integer"}, "kind": {"type": "string", "enum": ["a", "b"]},
        "note": {"type": ["string", "null"]},
        "rows": {"type": "array", "items": {"type": "object", "required": ["q"], "properties": {
            "q": {"type": "number"}}}}}}
    assert I.schema_error(schema, {"n": 1, "kind": "a", "note": None, "rows": [{"q": 1.5}]}) is None
    assert "kind" in I.schema_error(schema, {"n": 1, "kind": "c"})
    assert "n" in I.schema_error(schema, {"n": "1", "kind": "a"})
    assert "required" in I.schema_error(schema, {"n": 1})
    assert "extra" in I.schema_error(schema, {"n": 1, "kind": "a", "extra": 1})
    assert "q" in I.schema_error(schema, {"n": 1, "kind": "a", "rows": [{"q": "x"}]})


# --- found by an independent audit (2026-12-04): a second agent solved all items blind, then reviewed the code ---

def test_lists_match_even_when_the_first_fit_is_the_wrong_partner():
    assert I.same([{"a": 1}, {"a": 1, "b": 2}], [{"a": 1, "b": 2}, {"a": 1}])
    assert I.same([1.0, 1.008], [1.004, 1.0])


def test_quotation_marks_around_a_text_are_not_part_of_it():
    assert I.same("Alles Gute, Mira!", "„Alles Gute, Mira!“") and I.same("Alles Gute, Mira!", '"Alles Gute, Mira!"')
    assert not I.same("Alles Gute, Mira!", "Alles Gute Mira")


def test_an_upper_case_fence_and_whole_number_floats():
    it = I.Item("x/1", "x", "t", "s", "u", schema={}, expected={"a": 1})
    assert I.check(it, '```JSON\n{"a": 1}\n```')["passed"]
    schema = {"type": "object", "properties": {"n": {"type": "integer"}}}
    assert I.schema_error(schema, {"n": 3.0}) is None and "n" in I.schema_error(schema, {"n": 3.5})
