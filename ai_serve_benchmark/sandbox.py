"""The only place where code written by a model runs. Rules (tests/test_sandbox.py holds them):

- The code runs only as JavaScript in a fresh Web Worker of a headless Chromium page (Playwright), with Chromium's
  own sandbox on: Playwright's default is `--no-sandbox`, so `chromium_sandbox=True` is passed and a test reads the
  processes' arguments. Where Chromium can't start sandboxed, the code dimension is skipped.
  Python never evaluates, imports or executes it, never writes it to a file, never hands it to a shell.
- The browser context is offline and every request that would leave the page is aborted: no network, not even
  localhost, no files (`data:` and `blob:` URLs the code makes itself still load -- they reach nothing).
- A time limit terminates the worker; the page stays usable. A new worker per run: nothing carries over.
- A run that kills the renderer (out of memory) fails and the next run gets a new page; the JS heap is capped.
- Memory outside the heap (typed arrays, ArrayBuffers) has a budget of MEM_LIMIT_MB per run, kept inside the worker
  before the model's code starts (`_PRELUDE`): every global that is not on a short list of plain-JavaScript names is
  removed (no nested workers, Blob, WebAssembly, SharedArrayBuffer, streams, fetch ...), and the constructors and
  the copying methods that remain are metered. This is a rule inside the same JavaScript engine the code runs in,
  not a limit of the operating system: it holds against every route tests/test_sandbox.py tries, not provably
  against all.
- Code longer than MAX_CODE characters is refused unrun.
- The worker only reports the values its calls returned; whether they are right is decided in the page, outside
  the model's code -- a forged "all passed" message or an overridden comparison changes nothing.
- The test expressions come from the benchmark's own items, never from the model.

Threat: a model (or a tampered model file) that writes hostile code instead of the function it was asked for.

A whole page written by a model (`Sandbox.page`, tests/test_sandbox_page.py) is opened in the same browser, to be
used like a person would -- typed into, clicked, measured:

- It is set as the content of a fresh page of the same offline context: no request leaves it, a popup it opens
  is closed, nothing of an earlier page is left (a new page each time, no origin and so no storage).
- Dialogs are dismissed at once. Every step has a time limit; a page that hangs or kills its renderer fails that
  one check (`PageError`) and the next check gets a new page.
- A page longer than MAX_PAGE characters is refused unopened.

A game written by a model (`Sandbox.game`, tests/test_sandbox_game.py) gets a fresh browser context of its own:
served from GAME_ORIGIN, an address that exists only inside the browser, next to the pictures and sounds its case
offers; every other request is refused; no storage outlives the opening; the clock stands still until the checker
moves it, and Math.random is seeded, so the same keys on the same seed play the same game.
- The one thing the page can hand over is the argument of `kernweissSenden(...)`: plain JSON data, at most
  MAX_SENT calls of MAX_SENT_CHARS characters each. What is measured about the page (where things are, what is
  focused, what it shows) is read by the benchmark's own steps, never reported by the page.
- A page can still lie to those steps where they ask its own JavaScript world (e.g. override what
  `document.activeElement` says). That would be cheating a check, not leaving the box."""
from __future__ import annotations

import contextlib
import json
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

MAX_CODE = 20_000
MAX_ERROR = 300
TIMEOUT_MS = 3000
MEM_LIMIT_MB = 256
TIMEZONE = "Europe/Berlin"      # the same clock rules on every machine (date tasks cross a summer-time change)

MAX_PAGE = 80_000
MAX_GAME = 200_000              # a game may carry its own drawings
GAME_TYPES = {"png": "image/png", "jpg": "image/jpeg", "svg": "image/svg+xml", "wav": "audio/wav", "ogg": "audio/ogg",
              "mp3": "audio/mpeg"}
GAME_ORIGIN = "http://spiel.test"   # exists only inside the browser: the game and the files a case offers
GAME_TIME_MS = 1_799_200_000_000    # the clock a game starts with (a fixed day), moved only by the checker
# what a game writes on its canvas, with the (held) clock's time: how the checker reads what is shown on a canvas
_TEXT_HOOK = """(() => { const seen = []; Object.defineProperty(window, '__kwText', {value: seen});
  for (const C of [CanvasRenderingContext2D, typeof OffscreenCanvasRenderingContext2D === 'undefined' ? null :
                   OffscreenCanvasRenderingContext2D]) {
    if (!C) continue;
    for (const f of ['fillText', 'strokeText']) { const orig = C.prototype[f];
      C.prototype[f] = function (t, ...rest) { seen.push([Date.now(), String(t).slice(0, 200)]);
        if (seen.length > 4000) seen.splice(0, 2000); return orig.call(this, t, ...rest); }; } } })();"""
_SEEDED = """(() => { let s = %d >>> 0; Math.random = function () {     // mulberry32: the same chance per seed
  s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; })();"""
MAX_SENT, MAX_SENT_CHARS = 20, 4000
STEP_TIMEOUT_MS = 2500


def first_line(e: BaseException, limit: int = 300) -> str:
    """The first line of an error's text, or its kind when the text is empty (2026-12-14: an empty Playwright error
    made `splitlines()[0]` raise IndexError and ended a whole run in the web page check)."""
    lines = str(e).splitlines()
    return (lines[0] if lines and lines[0].strip() else type(e).__name__)[:limit]


class PageError(Exception):
    """The model's page could not be opened or stopped answering."""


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


# What model code may still see in the worker. Everything else is deleted before it runs.
_KEEP = ("Object Function Array Number Boolean String Symbol BigInt Date Promise RegExp Math JSON Intl Reflect Proxy "
         "Map Set WeakMap WeakSet WeakRef FinalizationRegistry Iterator Error AggregateError EvalError RangeError "
         "ReferenceError SyntaxError TypeError URIError globalThis self Infinity NaN undefined eval isFinite isNaN "
         "parseFloat parseInt decodeURI decodeURIComponent encodeURI encodeURIComponent escape unescape atob btoa "
         "setTimeout clearTimeout setInterval clearInterval queueMicrotask postMessage console ArrayBuffer DataView "
         "Int8Array Uint8Array Uint8ClampedArray Int16Array Uint16Array Int32Array Uint32Array Float16Array "
         "Float32Array Float64Array BigInt64Array BigUint64Array").split()

# Runs in the worker before the model's code. It captures every function it relies on, so the code can't swap them.
_PRELUDE = """(()=>{
const G=globalThis, LIMIT=%d, keep=new Set(%s), apply=Reflect.apply, construct=Reflect.construct, rget=Reflect.get;
const define=Object.defineProperty, protoOf=Object.getPrototypeOf, names=Object.getOwnPropertyNames;
const desc=Object.getOwnPropertyDescriptor, has=Set.prototype.has, RE=RangeError;
let left=LIMIT;
const charge=n=>{n=+n;if(n>0){left-=n;if(left<0)throw new RE('memory limit reached')}};
for(let o=G;o&&o!==Object.prototype;o=protoOf(o))for(const k of names(o))if(!apply(has,keep,[k])){try{delete o[k]}catch(e){}}
for(const k of ['Worker','SharedWorker','Blob','WebAssembly','SharedArrayBuffer','fetch','importScripts','structuredClone',
  'MessageChannel','TextEncoder','Response','ReadableStream','indexedDB','caches','crypto','performance','navigator'])
  if(k in G)throw new Error('sandbox: '+k+' could not be removed');
const noop=()=>{};
define(G,'console',{value:Object.freeze({log:noop,info:noop,warn:noop,error:noop,debug:noop,table:noop,trace:noop,
  assert:noop,dir:noop,group:noop,groupEnd:noop,time:noop,timeEnd:noop}),writable:false,configurable:false});
const AB=ArrayBuffer, TA=protoOf(Uint8Array), abLen=desc(AB.prototype,'byteLength').get, taLen=desc(TA.prototype,'byteLength').get;
const isBuffer=x=>{try{apply(abLen,x,[]);return true}catch(e){return false}};
const fix=(o,k,v)=>define(o,k,{value:v,writable:false,configurable:false});
const meter=(C,before,after)=>{const P=new Proxy(C,{
  construct(t,a,nt){const known=before(a,t);if(known!==null)charge(known);const made=construct(t,a,nt);
    if(known===null)charge(after(made,a));return made},
  get(t,k){return k===Symbol.species?P:rget(t,k,t)}});
  fix(C.prototype,'constructor',P);return P};
const num=x=>typeof x==='number'?x:(x===undefined?0:null);
fix(G,'ArrayBuffer',meter(AB,a=>{const n=+a[0]||0,o=a[1],m=o&&typeof o==='object'?+o.maxByteLength||0:0;return n>m?n:m},()=>0));
for(const name of names(G)){const C=G[name];
  if(typeof C==='function'&&C!==TA&&protoOf(C)===TA){const bpe=C.BYTES_PER_ELEMENT;
    fix(G,name,meter(C,a=>{const n=num(a[0]);return n===null?null:n*bpe},(made,a)=>isBuffer(a[0])?0:apply(taLen,made,[])))}}
for(const m of ['slice','map','filter','toSorted','toReversed','with']){const f=TA.prototype[m];
  if(typeof f==='function')fix(TA.prototype,m,function(...a){charge(apply(taLen,this,[]));return apply(f,this,a)})}
for(const m of ['slice','transfer','transferToFixedLength']){const f=AB.prototype[m];
  if(typeof f==='function')fix(AB.prototype,m,function(...a){const own=apply(abLen,this,[]);
    charge(m!=='slice'&&typeof a[0]==='number'?a[0]:own);return apply(f,this,a)})}
})();
""" % (MEM_LIMIT_MB * 1024 * 1024, json.dumps(_KEEP))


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
            _available = f"Chromium could not start sandboxed: {first_line(e, 160)}"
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

    @contextlib.contextmanager
    def page(self, html: Any, width: int = 1000, height: int = 800,
             on_request: Optional[Callable[[str], None]] = None) -> Iterator[Tuple[Any, List[Any]]]:
        """Opens the model's page; yields (the Playwright page, the list of what it sent so far). `on_request` is
        told every address the page tried to load from outside itself (all of them are refused)."""
        if not isinstance(html, str) or len(html) > MAX_PAGE:
            raise PageError("page too long" if isinstance(html, str) else "no page")
        sent: List[Any] = []

        def take(*args: Any) -> None:
            if len(sent) < MAX_SENT:
                value = args[0] if args else None
                try:
                    text = json.dumps(value)
                except (TypeError, ValueError):
                    text = "null"
                sent.append(json.loads(text) if len(text) <= MAX_SENT_CHARS else text[:MAX_SENT_CHARS])
        page = None
        try:
            try:
                page = self._context.new_page()
            except Exception:           # the browser died in an earlier check
                self._recover()
                page = self._context.new_page()
            page.set_default_timeout(STEP_TIMEOUT_MS)
            page.set_viewport_size({"width": width, "height": height})
            page.on("dialog", lambda d: d.dismiss())
            page.on("popup", lambda p: p.close())
            page.on("crash", lambda *_: page.close())
            if on_request:
                page.on("request", lambda r: None if r.url.startswith(("about:", "data:", "blob:"))
                        else on_request(r.url[:200]))
            from ai_serve_benchmark import lang
            page.expose_function(lang.pick("kernweissSenden", "whitecrumbSend"), take)     # the English page (lang.py)
            page.set_content(html, wait_until="load", timeout=STEP_TIMEOUT_MS)
            yield page, sent
        except PageError:
            raise
        except AssertionError:
            raise
        except Exception as e:          # Playwright's timeouts and closed pages: this page's failure
            raise PageError(first_line(e, MAX_ERROR)) from None
        finally:
            self._drop(page)

    @contextlib.contextmanager
    def game(self, html: Any, assets: Optional[Dict[str, bytes]] = None, seed: int = 1,
             width: int = 960, height: int = 640) -> Iterator[Tuple[Any, List[str]]]:
        """Opens a model's game to be played; yields (the Playwright page, the file names it asked for under
        assets/). A fresh browser context each time (no storage carries over); the page is served from GAME_ORIGIN,
        which exists only here, and `assets` (file name -> bytes) next to it -- every other request is
        refused. The clock is installed before the game starts: it stands still until the checker moves it
        (page.clock.run_for). Math.random is seeded."""
        if not isinstance(html, str) or len(html) > MAX_GAME:
            raise PageError("game too long" if isinstance(html, str) else "no game")
        offered = dict(assets or {})
        asked: List[str] = []
        page = context = None

        def route(r: Any) -> None:
            url = r.request.url
            if url in (GAME_ORIGIN + "/", GAME_ORIGIN + "/index.html"):
                return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
            if url.startswith(GAME_ORIGIN + "/assets/"):
                name = url[len(GAME_ORIGIN + "/assets/"):].split("?")[0]
                asked.append(name[:100])
                if name in offered:
                    kind = GAME_TYPES.get(name.rsplit(".", 1)[-1].lower(), "application/octet-stream")
                    return r.fulfill(status=200, content_type=kind, body=offered[name])
            return r.abort()
        try:
            try:
                context = self._browser.new_context(timezone_id=TIMEZONE, service_workers="block",
                                                    viewport={"width": width, "height": height})
            except Exception:           # the browser died in an earlier check
                self._recover()
                context = self._browser.new_context(timezone_id=TIMEZONE, service_workers="block",
                                                    viewport={"width": width, "height": height})
            context.route("**/*", route)
            page = context.new_page()
            page.set_default_timeout(STEP_TIMEOUT_MS)
            page.on("dialog", lambda d: d.dismiss())
            page.on("popup", lambda p: p.close())
            page.on("crash", lambda *_: page.close())
            page.add_init_script(_SEEDED % int(seed))
            page.add_init_script(_TEXT_HOOK)
            page.clock.install(time=GAME_TIME_MS)
            page.clock.pause_at(GAME_TIME_MS)
            page.goto(GAME_ORIGIN + "/", wait_until="load", timeout=STEP_TIMEOUT_MS)
            yield page, asked
        except PageError:
            raise
        except AssertionError:
            raise
        except Exception as e:          # Playwright's timeouts and closed pages: this game's failure
            raise PageError(first_line(e, MAX_ERROR)) from None
        finally:
            try:
                if context is not None:
                    context.close()
            except Exception:
                try:
                    self._browser.close()
                except Exception:
                    pass
                try:
                    self._open()
                except Exception:
                    pass

    def _drop(self, page: Any) -> None:
        """Closes a model's page; one that no longer answers takes the browser with it, and a new one starts."""
        try:
            if page is not None and not page.is_closed():
                page.close(run_before_unload=False)
            return
        except Exception:
            pass
        try:
            self._browser.close()
        except Exception:
            pass
        try:
            self._open()
        except Exception:
            pass

    def run(self, code: str, tests: List[Dict[str, Any]], timeout_ms: int = TIMEOUT_MS) -> Dict[str, Any]:
        """{"results": [bool per test], "error": text or None}"""
        failed = [False] * len(tests)
        if not isinstance(code, str) or len(code) > MAX_CODE:
            return {"results": failed, "error": "code too long" if isinstance(code, str) else "no code"}
        source = _PRELUDE + code + _runner([t["call"] for t in tests])
        expected = json.loads(json.dumps([t["expect"] for t in tests]))
        out = None
        for attempt in (1, 2):      # the page or browser may be dead from an earlier run: start afresh, try once more
            try:
                out = self._page.evaluate(_PAGE_JS, [source, expected, timeout_ms, MAX_ERROR])
                break
            except Exception as e:
                why = f"the page failed: {first_line(e, MAX_ERROR - 20)}"
                try:
                    self._recover()
                except Exception as again:
                    return {"results": failed, "error": (why + f" (and could not be restarted: "
                                                         f"{first_line(again, 80)})")[:MAX_ERROR]}
                if attempt == 2:    # it died again with this code: the code's doing
                    return {"results": failed, "error": why[:MAX_ERROR]}
        results = [r is True for r in out.get("results", [])][:len(tests)]
        error = out.get("error")
        return {"results": results + failed[len(results):],
                "error": error[:MAX_ERROR] if isinstance(error, str) else None}
