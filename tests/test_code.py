"""Code items: every reference solution passes its test calls in the browser sandbox; a function that returns
nothing fails; the function handed out for repair really is broken; and the answer's JSON wrapper is handled."""
import json
import re

import pytest

from ai_serve_benchmark import item as I
from ai_serve_benchmark import sandbox as S
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import code as C

pytestmark = pytest.mark.skipif(bool(S.available()), reason=f"no browser sandbox here: {S.available()}")
ITEMS = C.build_all(W.World(1)) if not S.available() else []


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
    for raw in ("", "   ", "{}", json.dumps({"code": 5}), "```js\n```", None):
        assert C.check(it, raw, box)["invalid_json"] is True


def test_the_answer_is_source_text_in_a_block_or_bare_and_the_old_form_still_reads(box):
    """Audit 2026-12-04: as `{"code": "..."}` many answers lost the function's closing brace in the JSON quoting
    -- broken wrapping, not wrong code."""
    it = ITEMS[0]
    ref = it.reference
    for raw in (f"```js\n{ref}\n```", f"```javascript\n{ref}\n```", f"```\n{ref}\n```", ref,
                f"Hier ist die Funktion:\n\n```js\n{ref}\n```\n\nSie rechnet in Cent.",
                f"```js\n{ref}\n",                                        # cut off after the code, block never closed
                json.dumps({"code": ref}), "```json\n" + json.dumps({"code": ref}) + "\n```"):
        assert C.check(it, raw, box)["passed"], raw
    assert C.source("```js\nfunction a(){ return '}' }\n```\n```js\nfunction b(){}\n```") == "function a(){ return '}' }\n"
    assert not it.schema and "Codeblock" in it.system and "JSON" not in it.system and C.MAX_TOKENS >= 3000


def test_the_invoice_rounds_per_tax_rate_and_the_delivery_days_skip_holidays(box):
    """Plausible wrong solutions must fail: tax on the whole sum at once; holidays ignored; Sundays not skipped."""
    inv = next(i for i in ITEMS if i.id.endswith("/invoice"))
    at_once = ("function rechnung(p, r) { let n7 = 0, n19 = 0; for (const x of p) { const v = x.stueck * x.preisCent;"
               " if (x.steuersatz === 7) n7 += v; else n19 += v; } const netto = Math.round((n7 + n19) * (100 - r) / 100);"
               " const steuer = Math.round((n7 * 7 + n19 * 19) * (100 - r) / 10000);"
               " return {netto, steuer, brutto: netto + steuer}; }")
    r = C.check(inv, json.dumps({"code": at_once}), box)
    assert not r["passed"] and r["fields"][0]["got"] >= 2
    no_discount = inv.reference.replace("n -= hu(n, r);", "")
    assert not C.check(inv, json.dumps({"code": no_discount}), box)["passed"]
    days = next(i for i in ITEMS if i.id.endswith("/delivery_days"))
    no_holidays = days.reference.replace(" && !frei.includes(s)", "")
    r = C.check(days, json.dumps({"code": no_holidays}), box)
    assert not r["passed"] and r["fields"][0]["got"] >= 2
    with_sundays = days.reference.replace("x.getUTCDay() !== 0 && ", "")
    assert not C.check(days, json.dumps({"code": with_sundays}), box)["passed"]


# --- the run's task: the order total, a rule more on every depth -----------------------------------------------------

def test_the_order_total_grows_by_one_rule_per_depth(box):
    """Each depth's reference passes its own calls; the reference of the depth below fails them (so every added
    rule is really tested); the Python mirror and the JavaScript reference agree."""
    if C.available():
        pytest.skip(C.available())
    w = W.World(1)
    levels = C.build(w)
    assert [it.level for it in levels] == [1, 2, 3] and len(C.DEPTHS) == len(C.STEPS) == 3
    sb = box
    if True:
        for seed in (1, 2, 3, 7):
            below = None
            for depth in range(1, 7):
                case, calls = C._bill_case(w, seed), C._bill_calls(w, seed, depth)
                tests = [{"call": f"rechnung({C._js(c)})", "expect": C._bill(case, depth, c)} for c in calls]
                assert all(sb.run(C._bill_solution(case, depth), tests)["results"]), (seed, depth)
                if below:
                    assert not all(sb.run(below, tests)["results"]), (seed, depth)
                below = C._bill_solution(case, depth)
                task = C._bill_task(case, depth, calls[1])
                assert ("Fracht" in task) == (depth >= 5) and ("rabatt_prozent" in task) == (depth >= 6)
    texts = {I.for_run(levels[2], s).user for s in range(1, 13)}
    assert len(texts) >= 6                                   # the runs draw their own prices and thresholds
