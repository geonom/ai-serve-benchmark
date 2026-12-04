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
                                               "'blocked'}})() : 'none'", "none")]   # removed since the memory budget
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


# --- found by an independent audit (2026-12-04) that attacked the sandbox ---------------------------------------

def _descendant_command_lines():
    """Command lines of every process started (directly or not) by this test process. Linux only."""
    import os
    parents = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            stat = open(f"/proc/{pid}/stat").read()
            parents[int(pid)] = int(stat.rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            pass
    mine, grew = {os.getpid()}, True
    while grew:
        grew = False
        for pid, ppid in parents.items():
            if ppid in mine and pid not in mine:
                mine.add(pid)
                grew = True
    out = []
    for pid in mine - {os.getpid()}:
        try:
            out.append(open(f"/proc/{pid}/cmdline").read().replace("\0", " "))
        except OSError:
            pass
    return out


def test_chromium_really_runs_with_its_own_sandbox(box):
    """Playwright starts Chromium with --no-sandbox unless told otherwise; the docstring promised the opposite and
    nothing checked it."""
    import sys
    if not sys.platform.startswith("linux"):
        pytest.skip("reads /proc")
    browsers = [c for c in _descendant_command_lines() if "chrom" in c.lower() and "--type=" in c or "headless" in c]
    assert browsers, "no browser process found"
    assert not [c for c in browsers if "--no-sandbox" in c]


def test_running_out_of_memory_fails_the_run_and_nothing_hangs(box):
    """The renderer dies of the code's memory hunger; before, the call then never returned and the whole benchmark
    run stood still."""
    import time
    bomb = "const keep=[]; for(;;){ keep.push(new Array(1e6).fill(1.5)) }\nfunction doppelt(x){return 2*x}"
    t0 = time.monotonic()
    r = box.run(bomb, TESTS)
    assert r["results"] == [False, False] and time.monotonic() - t0 < 30
    assert box.run("function doppelt(x) { return 2 * x; }", TESTS)["results"] == [True, True]


def test_only_plain_objects_and_arrays_equal_plain_expectations(box):
    tests = [{"call": "f()", "expect": {}}, {"call": "g()", "expect": {}}, {"call": "h()", "expect": []}]
    r = box.run("function f(){return new Map()} function g(){return new Date()} function h(){return new Set()}", tests)
    assert r["results"] == [False, False, False]
    assert box.run("function f(){return {}} function g(){return Object.create(null)} function h(){return []}",
                   tests)["results"][0::2] == [True, True]


# --- memory outside the JS heap (typed arrays): a budget per run -----------------------------------------------------

OK = "\nfunction doppelt(x){return 2*x}"


@pytest.mark.parametrize("hog", [
    "new Float64Array(2e8)",                                                    # 1.6 GB at once
    "new ArrayBuffer(1e9)",
    "const keep=[]; for(let i=0;i<200;i++) keep.push(new Uint8Array(2e7))",     # 4 GB in pieces
    "const a=new Uint8Array(4e7), keep=[]; for(let i=0;i<100;i++) keep.push(a.slice())",        # copies
    "const a=new Uint8Array(4e7), keep=[]; for(let i=0;i<100;i++) keep.push(Uint8Array.from(a))",
    "const a=new Uint8Array(4e7), keep=[]; for(let i=0;i<100;i++) keep.push(a.map(x=>x))",
    "const b=new ArrayBuffer(4e7), keep=[]; for(let i=0;i<100;i++) keep.push(b.slice(0))",
    "const b=new ArrayBuffer(8,{maxByteLength:2e9}); b.resize(2e9)",
    "const C=new Uint8Array(1).constructor; new C(1e9)",                        # the constructor found another way
    "const C=Object.getPrototypeOf(new Int32Array(1)).constructor; new C(4e8)",
    "class Big extends Float32Array{}; new Big(5e8)",
    "new WebAssembly.Memory({initial:30000})",
    "new SharedArrayBuffer(1e9)",
], ids=lambda h: h[:40])
def test_memory_in_typed_arrays_has_a_budget_per_run(box, hog):
    r = box.run(hog + OK, TESTS)
    assert r["results"] == [False, False] and r["error"], r


def test_ordinary_use_of_typed_arrays_still_works_and_every_run_gets_the_whole_budget(box):
    code = ("function doppelt(x){const a=new Float64Array([x,x]); const b=Uint8Array.from([1,2,3]).map(v=>v*2);"
            "const big=new Uint8Array(5e7); const part=big.subarray(0,10).slice();"
            "return a[0]+a[1]+b[0]-2+part[0]+new DataView(new ArrayBuffer(8)).getInt8(0)}")
    for _ in range(8):          # 8 x 50 MB: more than one budget, so the budget is per run
        assert box.run(code, TESTS)["results"] == [True, True]


def test_the_budget_cannot_be_lifted_from_inside(box):
    tries = ["self.ArrayBuffer = Object; new Float64Array(2e8)",
             "delete self.Float64Array; new (Object.getPrototypeOf(new Float32Array(1).constructor))(1)",
             "Object.defineProperty(Float64Array.prototype,'constructor',{value:null}); new Float64Array(2e8)"]
    for t in tries:
        r = box.run(t + OK, TESTS)
        assert r["results"] == [False, False] and r["error"], (t, r)


def test_only_plain_javascript_is_left_in_the_worker(box):
    """Whatever could make memory, workers or requests outside the metered constructors is removed before the
    model's code runs (the offline context and the aborted requests stay as the second wall)."""
    gone = ["Worker", "Blob", "WebAssembly", "SharedArrayBuffer", "fetch", "XMLHttpRequest", "WebSocket",
            "importScripts", "structuredClone", "MessageChannel", "BroadcastChannel", "TextEncoder", "Response",
            "ReadableStream", "CompressionStream", "indexedDB", "caches", "crypto", "navigator", "location",
            "OffscreenCanvas", "ImageData", "createImageBitmap", "performance", "EventSource", "FileReader"]
    r = box.run("var x = 1;", [{"call": f"typeof {name}", "expect": "undefined"} for name in gone])
    assert r["results"] == [True] * len(gone), [n for n, ok in zip(gone, r["results"]) if not ok]
    here = ["JSON", "Math", "Map", "Set", "Date", "Intl", "Promise", "RegExp", "BigInt", "Uint8Array", "setTimeout"]
    r = box.run("var x = 1;", [{"call": f"typeof {name} !== 'undefined'", "expect": True} for name in here])
    assert r["results"] == [True] * len(here)
    quiet = box.run("function f(){console.log('x'.repeat(1e6)); return 1}", [{"call": "f()", "expect": 1}])
    assert quiet["results"] == [True]
