"""Code items: every reference solution passes its test calls in the browser sandbox; a function that returns
nothing fails; the function handed out for repair really is broken; and the answer's JSON wrapper is handled."""
import json
import re

import pytest

from ai_serve_benchmark import sandbox as S
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import code as C

pytestmark = pytest.mark.skipif(bool(S.available()), reason=f"no browser sandbox here: {S.available()}")
ITEMS = C.build(W.World(1)) if not S.available() else []


@pytest.fixture(scope="module")
def box():
    with S.Sandbox() as b:
        yield b


@pytest.mark.parametrize("it", ITEMS, ids=lambda it: it.id)
def test_the_reference_passes_and_an_empty_function_fails(it, box):
    good = C.check(it, json.dumps({"code": it.reference}), box)
    assert good["passed"], good
    name = re.search(r"function (\w+)", it.reference).group(1)
    stub = C.check(it, json.dumps({"code": f"function {name}() {{ return null; }}"}), box)
    assert not stub["passed"] and stub["fields"][0]["expected"] == len(it.tests)


def test_the_function_given_for_repair_is_really_broken(box):
    it = next(i for i in ITEMS if i.id.endswith("/fix_delivery_day"))
    broken = re.search(r"```js\n(.*?)```", it.user, re.DOTALL).group(1)
    r = C.check(it, json.dumps({"code": broken}), box)
    assert not r["passed"] and 0 < r["fields"][0]["got"] < len(it.tests)      # right on easy days, wrong on others


def test_dates_do_not_depend_on_this_machines_time_zone(box):
    """The sandbox pins Europe/Berlin: a solution using local time gives the same result everywhere -- and the
    summer-time change on 2027-03-28 catches the classic off-by-one."""
    it = next(i for i in ITEMS if i.id.endswith("/shelf_life_date"))
    local = ("function letzterTag(iso, tage) { const d = new Date(iso + 'T00:00:00');"
             " d.setTime(d.getTime() + (tage - 1) * 86400000);"
             " return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-'"
             " + String(d.getDate()).padStart(2, '0'); }")
    r = C.check(it, json.dumps({"code": local}), box)
    assert not r["passed"] and r["fields"][0]["got"] >= 1


def test_answers_without_code_are_invalid_not_run(box):
    it = ITEMS[0]
    for raw in ("function gesamtpreis(){}", "{}", json.dumps({"code": 5}), None):
        assert C.check(it, raw, box)["invalid_json"] is True
