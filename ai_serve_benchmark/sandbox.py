"""The only place where code written by a model runs. Rules (tests/test_sandbox.py holds them):

- The code runs only as JavaScript in a fresh Web Worker of a headless Chromium page (Playwright), with Chromium's
  own sandbox on: Playwright's default is `--no-sandbox`, so `chromium_sandbox=True` is passed and a test reads the
  processes' arguments. Where Chromium can't start sandboxed, the code dimension is skipped.
  Python never evaluates, imports or executes it, never writes it to a file, never hands it to a shell.
- The browser context is offline and every request that would leave the page is aborted: no network, not even
  localhost, no files (`data:` and `blob:` URLs the code makes itself still load -- they reach nothing).
- A time limit terminates the worker; the page stays usable. A new worker per run: nothing carries over.
- A run that kills the renderer (out of memory) fails and the next run gets a new page; the JS heap is capped.
  Not capped: memory in typed arrays within the time limit (a few GB for up to TIMEOUT_MS) -- known limit.
- Code longer than MAX_CODE characters is refused unrun.
- The worker only reports the values its calls returned; whether they are right is decided in the page, outside
  the model's code -- a forged "all passed" message or an overridden comparison changes nothing.
- The test expressions come from the benchmark's own items, never from the model.

Threat: a model (or a tampered model file) that writes hostile code instead of the function it was asked for."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

MAX_CODE = 20_000
MAX_ERROR = 300
TIMEOUT_MS = 3000
TIMEZONE = "Europe/Berlin"      # the same clock rules on every machine (date tasks cross a summer-time change)

# Runs in the page. `source` = the model's code + our runner; `expected` never enters the worker.
_PAGE_JS = """
async ([source, expected, timeoutMs, maxError]) => {
  const plain = x => Array.isArray(x) || [Object.prototype, null].includes(Object.getPrototypeOf(x));
  const deepEqual = (a, b) => {
    if (a === b) return true;
    if (typeof a !== typeof b || a === null || b === null || typeof a !== 'object') return false;
    if (Array.isArray(a) !== Array.isArray(b) || !plain(a) || !plain(b)) return false;
    const ka = Object.keys(a), kb = Object.keys(b);
    return ka.length === kb.length && ka.every(k => Object.prototype.hasOwnProperty.call(b, k) && deepEqual(a[k], b[k]));
  };
  const url = URL.createObjectURL(new Blob([source], {type: 'text/javascript'}));
  const worker = new Worker(url);
  const message = await new Promise(resolve => {
    const timer = setTimeout(() => resolve({error: 'time limit reached'}), timeoutMs);
    worker.onmessage = e => { clearTimeout(timer); resolve(e.data); };
    worker.onerror = e => { clearTimeout(timer); e.preventDefault(); resolve({error: String(e.message || 'error')}); };
  });
  worker.terminate();
  URL.revokeObjectURL(url);
  const values = message && Array.isArray(message.values) ? message.values : [];
  const results = expected.map((want, i) => {
    const got = values[i];
    return !!(got && got.ok === true && deepEqual(got.value, want));
  });
  const error = message && typeof message.error === 'string' ? message.error.slice(0, maxError) : null;
  return {results, error};
}
"""


def _runner(calls: List[str]) -> str:
    """Appended after the model's code: calls each test expression and posts the returned values."""
    # internal names no task function will ever have: a loop variable called `f` once shadowed the model's `f`
    fns = ",".join(f"async()=>({c})" for c in calls)
    return ("\n;(async()=>{const __kw_values=[];for(const __kw_call of [" + fns + "]){try{__kw_values.push("
            "{ok:true,value:await __kw_call()})}catch(__kw_e){__kw_values.push({ok:false})}}"
            "try{postMessage({values:__kw_values})}catch(__kw_e){postMessage({values:[],"
            "error:'the returned values could not be read'})}})();\n")


_available: Optional[str] = None


def available() -> str:
    """"" when model code can be run sandboxed here, else why not (checked once by really starting the browser)."""
    global _available
    if _available is None:
        try:
            with Sandbox() as box:
                ok = box.run("function f(){return 1}", [{"call": "f()", "expect": 1}])["results"] == [True]
            _available = "" if ok else "the browser sandbox did not run a trivial function"
        except ImportError:
            _available = "Playwright is not installed (pip install playwright && playwright install chromium)"
        except Exception as e:      # no browser, or Chromium can't start with its sandbox on this machine
            _available = f"Chromium could not start sandboxed: {str(e).splitlines()[0][:160]}"
    return _available


class Sandbox:
    """One headless Chromium for many runs; use as a context manager, from one thread."""

    def __enter__(self) -> "Sandbox":
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        try:
            self._open()
        except Exception:
            self._pw.stop()
            raise
        return self

    def _open(self) -> None:
        # chromium_sandbox=True: without it Playwright adds --no-sandbox. The heap cap ends a memory bomb early.
        self._browser = self._pw.chromium.launch(headless=True, chromium_sandbox=True,
                                                 args=["--js-flags=--max-old-space-size=256"])
        self._context = self._browser.new_context(offline=True, timezone_id=TIMEZONE, service_workers="block")
        self._context.route("**/*", lambda route: route.abort())
        self._new_page()

    def _new_page(self) -> None:
        page = self._context.new_page()
        # a renderer that died (out of memory) leaves evaluate() waiting forever: closing the page makes it raise
        page.on("crash", lambda *_: page.close())
        self._page = page

    def _recover(self) -> None:
        """After a run took the page or the whole browser down: a new page, else a new browser."""
        try:
            self._new_page()
            return
        except Exception:
            pass
        try:
            self._browser.close()
        except Exception:
            pass
        self._open()

    def __exit__(self, *exc: Any) -> None:
        try:
            self._browser.close()
        finally:
            self._pw.stop()

    def run(self, code: str, tests: List[Dict[str, Any]], timeout_ms: int = TIMEOUT_MS) -> Dict[str, Any]:
        """{"results": [bool per test], "error": text or None}"""
        failed = [False] * len(tests)
        if not isinstance(code, str) or len(code) > MAX_CODE:
            return {"results": failed, "error": "code too long" if isinstance(code, str) else "no code"}
        source = code + _runner([t["call"] for t in tests])
        expected = json.loads(json.dumps([t["expect"] for t in tests]))
        out = None
        for attempt in (1, 2):      # the page or browser may be dead from an earlier run: start afresh, try once more
            try:
                out = self._page.evaluate(_PAGE_JS, [source, expected, timeout_ms, MAX_ERROR])
                break
            except Exception as e:
                why = f"the page failed: {str(e).splitlines()[0][:MAX_ERROR - 20]}"
                try:
                    self._recover()
                except Exception as again:
                    return {"results": failed, "error": (why + f" (and could not be restarted: "
                                                         f"{str(again).splitlines()[0][:80]})")[:MAX_ERROR]}
                if attempt == 2:    # it died again with this code: the code's doing
                    return {"results": failed, "error": why[:MAX_ERROR]}
        results = [r is True for r in out.get("results", [])][:len(tests)]
        error = out.get("error")
        return {"results": results + failed[len(results):],
                "error": error[:MAX_ERROR] if isinstance(error, str) else None}
