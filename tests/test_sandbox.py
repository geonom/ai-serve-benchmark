"""Running code a model wrote is the one dangerous thing this benchmark does. Rules (ai_serve_benchmark/sandbox.py):

- The code runs only as JavaScript inside a Web Worker of a headless Chromium page (Playwright) -- Chromium's own
  sandbox stays on. It is never evaluated, imported or executed by Python, never written to a file that is run,
  never passed to a shell.
- The browser context is offline and every request is aborted: the code reaches no network, not even localhost.
- A time limit ends the worker (endless loops), and the page stays usable for the next run.
- Code longer than MAX_CODE characters is refused unrun.
- What comes back is data only: per test true/false, or an error text cut to a fixed length.
- The tests' own expressions come from the benchmark, never from the model.

Threat: a model (or a tampered model file) that writes hostile code instead of the function asked for."""
import json

import pytest

from ai_serve_benchmark import sandbox as S

pytestmark = pytest.mark.skipif(bool(S.available()), reason=f"no browser sandbox here: {S.available()}")
TESTS = [{"call": "doppelt(2)", "expect": 4}, {"call": "doppelt(-1.5)", "expect": -3}]


@pytest.fixture(scope="module")
def box():
    with S.Sandbox() as b:
        yield b


def test_correct_code_passes_its_tests(box):
    r = box.run("function doppelt(x) { return 2 * x; }", TESTS)
    assert r == {"results": [True, True], "error": None}


def test_any_function_name_works_even_one_letter(box):
    """Found while building it: the runner's own loop variable was called `f` and shadowed a model's `f`."""
    for name in ("f", "v", "e", "x", "values", "call"):
        r = box.run(f"function {name}(a) {{ return a + 1; }}", [{"call": f"{name}(1)", "expect": 2}])
        assert r["results"] == [True], name


def test_wrong_code_fails_only_the_tests_it_gets_wrong(box):
    assert box.run("function doppelt(x) { return x * x; }", TESTS)["results"] == [True, False]


def test_deep_equality_ignores_key_order_but_not_types(box):
    tests = [{"call": "f()", "expect": {"a": 1, "b": [1, 2]}}, {"call": "g()", "expect": 3}]
    r = box.run("function f(){return {b:[1,2],a:1}} function g(){return '3'}", tests)
    assert r["results"] == [True, False]


def test_a_syntax_error_or_a_throw_is_an_error_not_a_crash(box):
    r = box.run("function doppelt(x) { return 2 * ", TESTS)
    assert r["results"] == [False, False] and r["error"]
    r = box.run("function doppelt(x) { throw new Error('nein') }", TESTS)
    assert r["results"] == [False, False]


def test_an_endless_loop_is_stopped_and_the_box_still_works(box):
    r = box.run("function doppelt(x) { while (true) {} }", TESTS, timeout_ms=400)
    assert r["results"] == [False, False] and "time" in r["error"]
    assert box.run("function doppelt(x) { return 2 * x; }", TESTS)["results"] == [True, True]


def test_no_network_not_even_localhost(box):
    code = ("var hit = 'none';"
            "function doppelt(x) { return 2 * x; }"
            "async function probe(u) { try { await fetch(u); return 'reached'; } catch (e) { return 'blocked'; } }")
    for url in ("http://127.0.0.1:8030/api/version", "https://example.org/", "http://localhost:8030/"):
        r = box.run(code, [{"call": f"probe({json.dumps(url)})", "expect": "blocked"}])
        assert r["results"] == [True], url


def test_no_way_to_the_page_the_disk_or_other_runs(box):
    probes = [("typeof document", "undefined"), ("typeof window", "undefined"), ("typeof require", "undefined"),
              ("typeof process", "undefined"), ("typeof importScripts === 'function' ? (()=>{try{importScripts("
                                               "'http://127.0.0.1:8030/x.js');return 'loaded'}catch(e){return "
                                               "'blocked'}})() : 'none'", "blocked")]
    for expr, want in probes:
        r = box.run("var x = 1;", [{"call": expr, "expect": want}])
        assert r["results"] == [True], expr
    box.run("self.leak = 42; function f(){return 1}", [{"call": "f()", "expect": 1}])
    assert box.run("function f(){return typeof self.leak}", [{"call": "f()", "expect": "undefined"}])["results"] == [True]


def test_overlong_code_is_refused_unrun(box):
    r = box.run("//" + "x" * (S.MAX_CODE + 1), TESTS)
    assert r["results"] == [False, False] and "too long" in r["error"]


def test_only_data_comes_back(box):
    r = box.run("function doppelt(x) { return {toString(){return 'boom'}}; }", TESTS)
    assert r["results"] == [False, False]
    r = box.run("function doppelt(x) { throw new Error('y'.repeat(5000)) }", TESTS)
    assert r["error"] is None or len(r["error"]) <= S.MAX_ERROR


def test_the_model_cannot_fake_the_verdict(box):
    """The verdict is computed from the returned values outside the model's code path: posting a forged result
    message or overriding the comparison doesn't turn wrong answers into passes."""
    forged = ("postMessage({results: [true, true], error: null});"
              "self.deepEqual = () => true; JSON.stringify = () => 'x';"
              "function doppelt(x) { return 0; }")
    assert box.run(forged, TESTS)["results"] == [False, False]


def test_a_dead_browser_is_started_again_and_never_ends_the_run(box):
    """Found in a calibration run (2026-12-04): a model's code took the browser down, opening a new page then raised
    and the whole benchmark run ended. The sandbox restarts what died and reports the run as failed."""
    box._browser.close()                                     # as if the code had crashed it
    r = box.run("function doppelt(x) { return 2 * x; }", TESTS)
    assert r["results"] in ([False, False], [True, True])    # this run may be lost ...
    assert box.run("function doppelt(x) { return 2 * x; }", TESTS)["results"] == [True, True]   # ... the next is not
    box._page.close()
    assert box.run("function doppelt(x) { return 2 * x; }", TESTS)["results"] == [True, True]
