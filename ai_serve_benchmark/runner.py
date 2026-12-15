"""Runs every item of every dimension against an OpenAI-compatible server (ai-serve's /v1, or Ollama, LM Studio ...).

Each item runs RUNS times (QUICK_RUNS in quick mode) with seeds 1..n and the sampling its maker recommends
(sampling.py) -- never greedy. An item's score is the share of runs it solved; a dimension's score is the sum over
its items. Thinking is set explicitly (`chat_template_kwargs.enable_thinking`), answers must follow the item's JSON
schema (`response_format`). One JSON file per model and thinking mode holds the hardware, every answer, speed and
what went wrong on the side."""
from __future__ import annotations

import base64
import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from ai_serve_benchmark import device, episode, fields, sampling, sandbox, toolread
from ai_serve_benchmark import item as I
from ai_serve_benchmark.dimensions import ALL
from ai_serve_benchmark.world import World

RUNS, QUICK_RUNS = 12, 5
# the mini test (owner 2026-12-10, for new models that take hours): the quick test with two runs a case. Over 27 quick
# tests (17 models in German, 10 in English) two runs kept the overall rating within 2 points on average (6 at most) and
# the order of the models almost unchanged (Spearman 0.99); what it cannot give is a task's reliability (6 runs a task).
MINI_RUNS = 2
TIMEOUT_S = 600
RETRIES, RETRY_WAIT_S = 4, 25   # ai-serve's 507 (no GPU room right now: a model used < 20 s ago stays): wait, ask again
# where thinking helps (2026-12-08, the median over eight models of solved runs with minus without thinking): tables
# +34 points, documents +31, Java +24, tables with tools +21, the inbox +19; everywhere else +14 or less (code +4,
# the web page +4, the order system +6, pictures +2) while it costs five to ten times the tokens. "Targeted" thinks
# only here (owner: thinking only where it improves something, not poured over everything).
THINK_HELPS = ("tables", "documents", "java", "tables_tools", "triage")
# the tasks the quick test runs and the results pages compare (owner 2026-12-08); judging, the old anonymising and the
# side variants of the tool tasks run only when named with --only
COMPARED = ("triage", "extraction", "documents", "tables", "tables_tools", "matching", "planning", "planning_tools",
            "tools", "injection", "privacy_tools", "vision", "scans", "code", "webpage", "game", "java")


def quick_test_tasks(only):
    return list(only) if only else list(COMPARED)
MAX_TOKENS = {False: 16384, True: 16384}   # the same room with and without thinking, so the two differ in the
                                            # thinking alone. Thinking needs it before the answer (at 4096 two of
                                            # three models were cut off in most answers of some tasks); without
                                            # thinking 1024 cut the small models' plans (16 of 36 answers of one
                                            # model, measured 2026-12-05) -- a cut plan says nothing about planning.
                                            # 8192 until 2026-12-15: Gemma 4 26B's full run lost 15 of 90 runs in
                                            # tables/tables_tools to it, and solved all 90 with 16384 (owner: raise it)
PROMPT_ROOM = 8000              # beside an answer's limit: its prompt (a program, a page)
THINKING_SLOT_CTX = MAX_TOKENS[True] + PROMPT_ROOM      # each slot gets this much context: prompt + thoughts + answer
GIVE_UP_AFTER = 3               # server errors in a row at the very start: the model can't be served, stop
GIVE_UP_AFTER_LATER = 8         # ... and later in the run: the server has gone away

# (url, json body or None for GET, headers, timeout) -> (status, parsed JSON)
Transport = Callable[[str, Optional[Dict[str, Any]], Dict[str, str], float], Tuple[int, Dict[str, Any]]]


class _ServerError(Exception):
    pass


class _UnreadableCall(Exception):
    """llama.cpp refuses a model's tool call whose arguments are not JSON with an HTTP 500: the model's fault, not a
    server that stopped -- the run counts as not solved and the benchmark goes on."""


UNREADABLE_CALL = ("Failed to parse tool call", "does not match the expected parser")    # llama.cpp's words for it


CONNECT_RETRIES, CONNECT_WAIT_S = 6, 10.0     # a connection that breaks (a tunnel dropping): try again a few times


def http(url: str, body: Optional[Dict[str, Any]], headers: Dict[str, str], timeout: float) -> Tuple[int, Dict]:
    """One request. An HTTP error is its status and body; a connection that cannot be made or breaks without an
    answer is tried again (CONNECT_RETRIES) and then status 0 -- never an exception. A timeout is not repeated."""
    import http.client
    data = None if body is None else json.dumps(body).encode()
    for attempt in range(CONNECT_RETRIES + 1):
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers},
                                     method="GET" if body is None else "POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                return e.code, {}
        except (TimeoutError, ValueError) as e:
            return 0, {"error": {"message": str(e)}}
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, OSError) as e:
            if isinstance(getattr(e, "reason", None), TimeoutError) or attempt == CONNECT_RETRIES:
                return 0, {"error": {"message": str(e)}}
            time.sleep(CONNECT_WAIT_S)
    return 0, {"error": {"message": "unreachable"}}


def patient(transport: "Transport", url: str, body: Dict[str, Any], headers: Dict[str, str]) -> Tuple[int, Dict]:
    """One request; ai-serve's 507 (no room on the card right now: a model used a moment ago stays) is waited for
    and asked again, a few times."""
    status, answer = transport(url, body, headers, TIMEOUT_S)
    for _ in range(RETRIES):
        if status != 507:
            break
        time.sleep(RETRY_WAIT_S)
        status, answer = transport(url, body, headers, TIMEOUT_S)
    return status, answer


def _get(base: str, path: str, headers: Dict[str, str], transport: Transport) -> Optional[Dict[str, Any]]:
    status, page = transport(base + path, None, headers, 15)
    return page if status == 200 and isinstance(page, dict) else None


def _same_host(base: str) -> bool:
    host = re.sub(r"^\w+://", "", base).split("/")[0].rsplit(":", 1)[0]
    return host in ("127.0.0.1", "localhost", "[::1]", "::1")


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")[:60] or "model"


def _error_text(answer: Dict[str, Any], status: int) -> str:
    err = answer.get("error") or answer.get("detail")
    if isinstance(err, dict):
        err = err.get("message")
    return str(err or f"HTTP {status}")


def _mean(values: List[float], digits: int = 1) -> Optional[float]:
    return round(sum(values) / len(values), digits) if values else None


def _by_level(items: Dict[str, Dict[str, Any]]) -> Dict[Any, List[float]]:
    """level -> the share solved of each of its items. A level's score is the mean of its cases; an item without
    a level (the older results) is a level of its own."""
    out: Dict[Any, List[float]] = {}
    for iid, it in items.items():
        if it.get("runs"):
            out.setdefault(it.get("level") or iid, []).append(it["passed"] / it["runs"])
    return out


def summarise(items: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """A dimension's score, stability, speed and reliability from its items' attempts."""
    attempts = [a for it in items.values() for a in it["attempts"]]
    stability = {"always": 0, "mixed": 0, "never": 0}
    for it in items.values():
        valid = [a for a in it["attempts"] if "error" not in a]     # a server error says nothing about the model
        it["passed"] = sum(a["passed"] for a in valid)
        it["runs"] = len(valid)
        it["stability"] = ("no data" if not valid else "always" if it["passed"] == it["runs"] else
                           "never" if it["passed"] == 0 else "mixed")
        if valid:
            stability[it["stability"]] += 1
    # speed comes from the runs that went out alone (seed 1 of each item), never from the side-by-side ones
    warm = [a for a in attempts if a.get("timed") and not a.get("cold") and "error" not in a]
    return {
        "score": round(sum(sum(shares) / len(shares) for shares in _by_level(items).values()), 2),
        "max": len(_by_level(items)), "stability": stability,
        "speed": {"requests": sum(a.get("requests", 1) for a in attempts), "timed_requests": sum(bool(a.get("timed")) for a in attempts),
                  "seconds_per_request": (round(sum(a["seconds"] for a in warm)
                                                / sum(a.get("requests", 1) for a in warm), 2) if warm else None),
                  # works with every server: answer tokens over the whole request time (reading included)
                  "tokens_per_s_overall": (round(sum(a.get("tokens") or 0 for a in warm)
                                                 / sum(a["seconds"] for a in warm), 1)
                                           if warm and sum(a["seconds"] for a in warm) > 0 else None),
                  # llama.cpp's own timings, when the server passes them on
                  "generation_tokens_per_s": _mean([a["gen_tps"] for a in warm if a.get("gen_tps")]),
                  "prompt_tokens_per_s": _mean([a["prompt_tps"] for a in warm if a.get("prompt_tps")])},
        "reliability": {"invalid_json": sum(bool(a.get("invalid_json")) for a in attempts),
                        "schema_errors": sum(bool(a.get("schema_error")) for a in attempts),
                        "cut_off": sum(a.get("finish_reason") == "length" for a in attempts),
                        # prompt style "examples": answers holding an invented value of the example answer
                        "copied_example": sum(bool(a.get("copied_example")) for a in attempts),
                        "errors": sum("error" in a for a in attempts),
                        "retried_507": sum(a.get("retried_507", 0) for a in attempts),
                        # episodes with tools: calls naming no tool or breaking its schema, endless loops stopped
                        "bad_calls": sum(a.get("bad_calls", 0) for a in attempts),
                        "loops_stopped": sum(a.get("loops_stopped", 0) for a in attempts),
                        # code: answers whose code threw, didn't parse or ran into the time limit
                        "code_errors": sum(bool(a.get("code_error")) for a in attempts)}}


def fixed_cases(dim: Any) -> bool:
    """True when the dimension asks hand-written cases: its own (cases/<id>/) or, for a tool variant, those of the
    dimension it is built on (FIXED_CASES)."""
    from ai_serve_benchmark import cases as case_files
    return case_files.has(dim.ID) or bool(getattr(dim, "FIXED_CASES", False))


def quick_cases() -> Dict[str, List[str]]:
    """The quick test's case per level and task (cases/quick.json)."""
    from ai_serve_benchmark import cases as case_files
    path = case_files.ROOT / "quick.json"          # the same choice in both languages
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {k: v for k, v in data.items() if not k.startswith("_")}


def run(base_url: str, model: str, thinking: bool = False, quick: bool = False, out_dir: Path = Path("results"),
        transport: Transport = http, api_key: Optional[str] = None, only: Iterable[str] = (), world_seed: int = 1,
        parallel: int = 4, progress: Callable[[str], None] = lambda _: None, style: str = "describe",
        gpu: Optional[str] = None, max_tokens: Optional[int] = None, hand_written: bool = False,
        parallel_tool_calls: bool = False, lenient_tool_calls: bool = False, first_seed: int = 1,
        allow_generated: bool = True, effort: Optional[str] = None, per_level: Optional[int] = None,
        think_dims: Optional[Iterable[str]] = None, effort_on: Optional[str] = None, lang: str = "de",
        mini: Optional[int] = None) -> Dict[str, Any]:
    from ai_serve_benchmark import lang as L
    L.use(lang)          # cases/ or cases_en/, and every text a module writes itself
    if style not in fields.STYLES:
        raise ValueError(f"prompt style must be one of {', '.join(fields.STYLES)}")
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    runs = QUICK_RUNS if quick else RUNS
    if mini:
        runs = min(runs, mini)
    started = dt.datetime.now()
    version = _get(base, "/api/version", headers, transport)
    result: Dict[str, Any] = {
        "model": model, "thinking": thinking, "runs": runs, "lang": lang, "mini": mini, "world_seed": world_seed, "first_seed": first_seed, "base_url": base,
        "gpu_asked": gpu, "hand_written": hand_written, "drawn": [], "reasoning_effort": effort, "per_level": per_level,
        "think_dims": sorted(think_dims) if think_dims is not None else None,
        # the harness reads tool calls the server left in the text (toolread.py); off = only the server's reading
        "lenient_tool_calls": lenient_tool_calls,
        "prompt_style": style,      # "describe": every field explained; "examples": plus an invented example answer
        "max_tokens": max_tokens or MAX_TOKENS[thinking],     # the limit of one answer, thoughts included (code has its own, if higher)
        "started": started.isoformat(timespec="seconds"), "sampling": {},
        # the hardware, to compare machines later: the server's (ai-serve says what it is) and this one, which is
        # the same machine when the server is on loopback
        "server": device.server(version) if version else None, "client": device.local(),
        "same_host": _same_host(base), "instance": None, "dimensions": {}, "skipped": {}}
    world = World(world_seed)
    limits = {dim.ID: dim.MAX_TOKENS for dim in ALL if hasattr(dim, "MAX_TOKENS")}     # a dimension's own token limit
    # one context for the whole run (ai-serve loads once): room for the largest answer of the dimensions asked
    only = list(only)
    asked_dims = [d.ID for d in ALL if not only or d.ID in only]
    slot = max([THINKING_SLOT_CTX] + [limits[d] + PROMPT_ROOM for d in asked_dims if limits.get(d, 0) > (max_tokens or MAX_TOKENS[thinking])])
    run_ctx = slot * max(parallel, 1)
    asked = failed_in_a_row = 0
    loaded: List[bool] = []          # set by the first answered request: until then requests count as loading

    def post(body: Dict[str, Any]) -> Dict[str, Any]:
        """One chat request: {"message" or "error", seconds, tokens, finish_reason, retried_507, cold, ...}."""
        nonlocal asked
        url, retried = base + "/v1/chat/completions", 0
        t0 = time.monotonic()
        status, answer = transport(url, body, headers, TIMEOUT_S)
        while status == 507 and retried < RETRIES:     # no GPU room right now: wait, ask again
            time.sleep(RETRY_WAIT_S)
            retried += 1
            t0 = time.monotonic()
            status, answer = transport(url, body, headers, TIMEOUT_S)
        out: Dict[str, Any] = {"seconds": time.monotonic() - t0, "cold": not loaded, "retried_507": retried}
        asked += 1
        if out["cold"] and status == 200:
            loaded.append(True)
            result["first_request_seconds"] = round(out["seconds"], 3)      # loading included
            if version:     # loaded now: how ai-serve placed it (GPUs, context, slots, MTP)
                page = _get(base, "/api/status", headers, transport)
                if page:
                    result["instance"] = device.instance(page, model, _get(base, "/v1/llm/models", headers,
                                                                            transport))
        choice = ((answer.get("choices") or [{}])[0] or {}) if status == 200 else {}
        if not choice.get("message"):
            text = _error_text(answer, status)
            if status == 422 and "JSON validation failed" in text:
                # ai-serve checked the structured answer itself and it never validated: the model's failure
                out.update(message={"role": "assistant", "content": None}, tokens=0, gen_tps=None, prompt_tps=None,
                           finish_reason="length" if "cut off" in text else "stop", gateway_note=text[:300])
                return out
            out["error"] = text
            return out
        usage, timings = answer.get("usage") or {}, answer.get("timings") or {}
        thought = choice["message"].get("reasoning_content")
        if thought:
            out["reasoning"] = thought
        out.update(message=choice["message"], finish_reason=choice.get("finish_reason"),
                   tokens=usage.get("completion_tokens") or 0, gen_tps=timings.get("predicted_per_second"),
                   prompt_tps=timings.get("prompt_per_second"), prompt_read=timings.get("prompt_n"),
                   prompt_cached=timings.get("cache_n"))
        return out

    def effort_now() -> Optional[str]:      # targeted thinking: the level for thinking tasks, else the plain one
        return effort_on if (think_dims is not None and thinking and effort_on) else effort

    def ask(it: I.Item, seed: int, params: Dict[str, float], timed: bool) -> Dict[str, Any]:
        # run `seed` is case `seed` (on a ladder: the case drawn for it); a later pass (first_seed) asks the same
        # case with another sampling seed
        common = {"model": model, "seed": seed + first_seed - 1, "max_tokens": max(max_tokens or MAX_TOKENS[thinking], limits.get(it.dimension, 0)),
                  "parallel": parallel,       # ai-serve loads the model with that many slots; others ignore it
                  "chat_template_kwargs": {"enable_thinking": thinking,
                                           # models with levels instead of a switch (gpt-oss): the level for this run
                                           **({"reasoning_effort": effort_now()} if effort_now() else {})}, **params}
        if parallel_tool_calls:     # llama.cpp: several tool calls in one answer (its default is one)
            common["parallel_tool_calls"] = True
        if gpu is not None:         # ai-serve loads the model on that card ("all": over every card); others ignore it
            common["gpu_id"] = int(gpu) if str(gpu).isdigit() else gpu
        # ai-serve loads with that much context (shared by the slots); others ignore it
        common["ctx_size"] = run_ctx
        attempt: Dict[str, Any] = {"seed": seed, "timed": timed}
        if first_seed != 1:
            attempt["sampling_seed"] = seed + first_seed - 1
        if it.variants:             # a ladder: this run's own case; kept with the run so it can be read later
            it = I.for_run(it, seed)
            attempt.update(user=it.user, expected=it.expected)
        if not it.tools:
            user: Any = it.user
            if it.images:
                user = [{"type": "image_url", "image_url": {
                    "url": f"data:{kind};base64,{base64.b64encode(data).decode()}"}} for kind, data in it.images]
                user.append({"type": "text", "text": it.user})
            body = {**common, "messages": [{"role": "system", "content": I.system_text(it, style)},
                                           {"role": "user", "content": user}]}
            if it.schema:           # code is answered as source text, without a schema
                body["response_format"] = {"type": "json_schema", "json_schema": {
                    "name": it.id.replace("/", "_"), "strict": True, "schema": it.schema}}
            r = post(body)
            attempt.update(seconds=round(r["seconds"], 3), cold=r["cold"], retried_507=r["retried_507"])
            if "error" in r:
                attempt.update(passed=False, error=r["error"])
                return attempt
            if r.get("reasoning"):
                attempt["reasoning"] = r["reasoning"]
            attempt.update(answer=r["message"].get("content"), finish_reason=r["finish_reason"], tokens=r["tokens"],
                           gen_tps=r["gen_tps"], prompt_tps=r["prompt_tps"], passed=False)
            if not it.tests:        # code is run afterwards, in the sandbox, from the main thread
                attempt.update(I.check(it, r["message"].get("content")))
                if style == "examples" and it.schema:       # did an invented value of the example end up in the answer?
                    lifted = fields.copied(it.dimension, it.schema, I.parse(r["message"].get("content")), it.expected)
                    if lifted:
                        attempt["copied_example"] = lifted
            return attempt
        # an episode with tools: several requests, scored by the simulated system's state afterwards
        log: List[Dict[str, Any]] = []

        def chat(messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> Dict[str, Any]:
            r = post({**common, "messages": messages, "tools": tools, "tool_choice": "auto"})
            log.append(r)
            if "error" in r:
                if any(w in str(r["error"]) for w in UNREADABLE_CALL):
                    raise _UnreadableCall(str(r["error"])[:300])
                raise _ServerError(r["error"])
            msg = r["message"]
            if lenient_tool_calls and not msg.get("tool_calls"):
                found, rest = toolread.find(msg.get("content"), [t["function"]["name"] for t in tools])
                if found:       # all of them: llama.cpp too passes on several calls per answer without the flag
                    r["read_leniently"] = len(found)
                    msg = {**msg, "content": rest or None, "tool_calls": toolread.as_tool_calls(found)}
            return msg

        def close(messages: List[Dict[str, Any]]) -> Dict[str, Any]:       # the answer, in the item's form
            if it.answer_form:      # left out of the working prompt: the form comes now, with the question
                if episode.last_turn(messages) == "user":   # no answer since the request (rounds used up)
                    messages = messages + [{"role": "assistant", "content": ""}]
                messages = messages + [{"role": "user", "content": it.answer_form}]
            r = post({**common, "messages": messages, "response_format": {"type": "json_schema", "json_schema": {
                "name": it.id.replace("/", "_"), "strict": True, "schema": it.schema}}})
            log.append(r)
            if "error" in r:
                raise _ServerError(r["error"])
            return r["message"]
        played: Dict[str, Any] = {}
        try:
            played = episode.play(it, chat, close if it.schema else None)
            attempt.update(calls=played["calls"], answer=played["final"], observed=played["observed"],
                           bad_calls=played["stats"]["bad_calls"], loops_stopped=played["stats"]["loops_stopped"],
                           **(I.check(it, played["final"]) if it.schema else I.check_observed(it, played["observed"])))
        except _UnreadableCall as e:
            attempt.update(passed=False, unreadable_tool_call=str(e), fields=[])
        except _ServerError as e:
            attempt.update(passed=False, error=str(e))
        if lenient_tool_calls:
            attempt["read_leniently"] = sum(r.get("read_leniently", 0) for r in log)
        attempt.update(prompt_read=sum(r.get("prompt_read") or 0 for r in log),
                       prompt_cached=sum(r.get("prompt_cached") or 0 for r in log),
                       answer_from=(played.get("stats") or {}).get("answer"))
        attempt.update(seconds=round(sum(r["seconds"] for r in log), 3), cold=any(r["cold"] for r in log),
                       retried_507=sum(r["retried_507"] for r in log), requests=len(log),
                       tokens=sum(r.get("tokens") or 0 for r in log),
                       finish_reason="length" if any(r.get("finish_reason") == "length" for r in log) else "stop")
        return attempt

    box: List[Any] = []       # the browser sandbox, opened when the first code item needs it

    def _stop(why: str) -> Dict[str, Any]:
        result["error"] = f"the server stopped answering: {why}" if loaded else f"the server never answered: {why}"
        result["incomplete"] = True
        if box:
            box[0].__exit__(None, None, None)
        return _save(result, out_dir, started)

    base_thinking = thinking
    try:
        for dim in ALL:
            if only and dim.ID not in only:
                continue
            if think_dims is not None:      # targeted: thinking only where it helps; ask() reads this per dimension
                thinking = dim.ID in set(think_dims)
            why_not = getattr(dim, "available", lambda: "")()
            if why_not:
                result["skipped"][dim.ID] = why_not
                continue
            if hand_written and not fixed_cases(dim):
                if not allow_generated:
                    result["skipped"][dim.ID] = "no fixed cases yet (--generated runs its cases drawn from the world seed)"
                    continue
                result["drawn"].append(dim.ID)
            rec = sampling.recommended(model, thinking, dim.SAMPLING_TASK)
            result["sampling"][dim.SAMPLING_TASK] = {"params": rec.params, "source": rec.source}
            items: Dict[str, Dict[str, Any]] = {}
            dim_t0 = time.monotonic()
            # hand-written cases (cases.py) where the dimension has them and they are asked for; else its own items
            from ai_serve_benchmark import cases as case_files
            built = (case_files.load(dim.ID) if hand_written and case_files.has(dim.ID) and dim.ID not in result["drawn"]
                     else dim.build(world))
            if per_level:           # the quick test (owner 2026-12-08): fewer cases, the same five runs each
                chosen = quick_cases().get(dim.ID) if per_level == 1 else None
                if chosen:          # the representative case per level, fixed in cases/quick.json
                    built = [it for it in built if it.id.split("/", 1)[1] in chosen]
                else:
                    seen: Dict[Any, int] = {}
                    built = [it for it in built if seen.setdefault(it.level, 0) < per_level
                             and not seen.__setitem__(it.level, seen[it.level] + 1)]
            for it in built:
                entry = items[it.id] = {"title": it.title, "prompt": I.shown(it, style), "attempts": []}
                if it.level:
                    entry["level"] = it.level         # several hand-written cases can share a level
                if it.why:
                    entry["why"] = it.why
                if it.meta:
                    entry["meta"] = it.meta           # for counting afterwards; the model never saw it
                n_runs = runs if not it.runs else min(it.runs, runs)      # a hand-written case: asked it.runs times
                # the very first item starts with GIVE_UP_AFTER runs alone, so a server that never answers is noticed
                alone = n_runs if parallel <= 1 else min(n_runs, GIVE_UP_AFTER) if asked == 0 else 1
                for seed in range(1, alone + 1):          # alone: these give the speed figures
                    attempt = ask(it, seed, rec.params, timed=True)
                    entry["attempts"].append(attempt)
                    if "error" in attempt and it.images and len(items) == 1 and seed == 1:
                        # the first picture was refused: this model (or server) takes no pictures -- noted, not scored 0
                        result["skipped"][dim.ID] = f"the model takes no pictures: {attempt['error'][:200]}"
                        break
                    failed_in_a_row = failed_in_a_row + 1 if "error" in attempt else 0
                    if failed_in_a_row >= (GIVE_UP_AFTER if not loaded else GIVE_UP_AFTER_LATER):
                        return _stop(attempt["error"])
                if dim.ID in result["skipped"]:
                    break
                rest = range(alone + 1, n_runs + 1)
                if rest:                                   # side by side: these only add to the statistics
                    with ThreadPoolExecutor(max_workers=parallel) as pool:
                        batch = list(pool.map(lambda sd: ask(it, sd, rec.params, timed=False), rest))
                    entry["attempts"] += batch
                    for a in batch:
                        failed_in_a_row = failed_in_a_row + 1 if "error" in a else 0
                    if failed_in_a_row >= GIVE_UP_AFTER_LATER:
                        return _stop(batch[-1]["error"])
                if it.tests:                               # run the answers' code in its box, one after another
                    browser = getattr(dim, "BROWSER", True)     # the browser sandbox, or the dimension's own box
                    if browser and not box:
                        box.append(sandbox.Sandbox().__enter__())
                    todo = [a for a in entry["attempts"] if "error" not in a]
                    if getattr(dim, "CHECKS_APART", False):     # each answer checked in a process of its own: all at once
                        with ThreadPoolExecutor(max_workers=max(1, len(todo))) as pool:
                            done = list(pool.map(lambda a: dim.check(I.for_run(it, a.get("seed", 1)), a.get("answer"), None),
                                                 todo))
                        for a, got in zip(todo, done):
                            a.update(got)
                    for a in ([] if getattr(dim, "CHECKS_APART", False) else todo):
                        # a task that draws its case per run has that run's own test calls
                        a.update(dim.check(I.for_run(it, a.get("seed", 1)), a.get("answer"),
                                           box[0] if browser else None))
                progress(f"{it.id}: {sum(a['passed'] for a in entry['attempts'])}/{n_runs}")
            if dim.ID in result["skipped"]:
                continue
            summary = summarise(items)
            summary["speed"]["seconds"] = round(time.monotonic() - dim_t0, 1)       # wall time of the dimension
            result["dimensions"][dim.ID] = {"title": dim.TITLE, **summary, "items": items, "thinking": thinking,
                                            "max_tokens": max(max_tokens or MAX_TOKENS[thinking], limits.get(dim.ID, 0))}
            if summary["reliability"]["errors"]:
                result["incomplete"] = True       # some runs got no answer from the server: left out of the scores
            # written after every task (owner 2026-12-10): a run of hours that is stopped keeps what is done
            result["partial"] = True
            _save(result, out_dir, started)
    except (KeyboardInterrupt, SystemExit) as stop:
        # stopped by hand (Ctrl+C, kill): what is done is saved before the run goes
        result["error"] = f"stopped before the end ({type(stop).__name__})"
        result["incomplete"] = result["partial"] = True
        if box:
            try:
                box[0].__exit__(None, None, None)
            except Exception:
                pass
        _save(result, out_dir, started)
        raise
    thinking = base_thinking
    if box:
        box[0].__exit__(None, None, None)
    result["partial"] = False
    return _save(result, out_dir, started)


def _save(result: Dict[str, Any], out_dir: Path, started: dt.datetime) -> Dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    style = "" if result.get("prompt_style", "describe") == "describe" else f"-{result['prompt_style']}"
    mode = "targeted" if result.get("think_dims") is not None else ("think" if result["thinking"] else "nothink")
    quick = f"-quick{result['per_level']}" if result.get("per_level") else ""
    quick += f"-mini{result['mini']}" if result.get("mini") else ""
    lang = "" if result.get("lang", "de") == "de" else f"-{result['lang']}"
    name = f"{started:%Y%m%d-%H%M%S}-{_slug(result['model'])}-{mode}{quick}{style}{lang}.json"
    (out_dir / name).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    result["file"] = str(out_dir / name)
    return result


def recheck(saved: Dict[str, Any]) -> Dict[str, Any]:
    """A saved result scored again with today's checks, from its stored answers (no model needed)."""
    from ai_serve_benchmark import lang as L
    L.use(saved.get("lang", "de"))
    world = World(saved.get("world_seed", 1))
    gold = {it.id: it for dim in ALL for it in dim.build(world)}
    out = dict(saved, dimensions={})
    by_id = {dim.ID: dim for dim in ALL}
    box: List[Any] = []

    def again(it: I.Item, a: Dict[str, Any], did: str) -> Dict[str, Any]:
        if it.tools and not it.schema:      # replayed on today's simulator, so a fix there reaches old results
            return I.check_observed(it, episode.replay(it, a.get("calls") or []))
        if it.tests:
            if not getattr(by_id[did], "BROWSER", True):
                return by_id[did].check(it, a.get("answer"), None)
            if not box:
                box.append(sandbox.Sandbox().__enter__())
            return by_id[did].check(it, a.get("answer"), box[0])
        return I.check(it, a.get("answer"))

    for did, dim in (saved.get("dimensions") or {}).items():
        items = {}
        for iid, entry in dim["items"].items():
            attempts = [a if iid not in gold or "error" in a else
                        dict(a, **again(I.for_run(gold[iid], a.get("seed", 1)), a, did))
                        for a in entry["attempts"]]
            items[iid] = dict(entry, attempts=attempts)
        summary = summarise(items)
        summary["speed"]["seconds"] = (dim.get("speed") or {}).get("seconds")     # wall time: only the run knows it
        out["dimensions"][did] = {"title": dim.get("title"), **summary, "items": items}
    if box:
        box[0].__exit__(None, None, None)
    return out
