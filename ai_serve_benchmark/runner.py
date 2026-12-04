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

from ai_serve_benchmark import device, episode, fields, sampling, sandbox
from ai_serve_benchmark import item as I
from ai_serve_benchmark.dimensions import ALL
from ai_serve_benchmark.world import World

RUNS, QUICK_RUNS = 12, 5
TIMEOUT_S = 600
RETRIES, RETRY_WAIT_S = 4, 25   # ai-serve's 507 (no GPU room right now: a model used < 20 s ago stays): wait, ask again
MAX_TOKENS = {False: 1024, True: 4096}     # thinking needs room before the answer; four slots share the context
GIVE_UP_AFTER = 3               # server errors in a row at the very start: the model can't be served, stop
GIVE_UP_AFTER_LATER = 8         # ... and later in the run: the server has gone away

# (url, json body or None for GET, headers, timeout) -> (status, parsed JSON)
Transport = Callable[[str, Optional[Dict[str, Any]], Dict[str, str], float], Tuple[int, Dict[str, Any]]]


class _ServerError(Exception):
    pass


def http(url: str, body: Optional[Dict[str, Any]], headers: Dict[str, str], timeout: float) -> Tuple[int, Dict]:
    data = None if body is None else json.dumps(body).encode()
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
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        return 0, {"error": {"message": str(e)}}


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
        "score": round(sum(it["passed"] / it["runs"] for it in items.values() if it["runs"]), 2),
        "max": sum(1 for it in items.values() if it["runs"]), "stability": stability,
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


def run(base_url: str, model: str, thinking: bool = False, quick: bool = False, out_dir: Path = Path("results"),
        transport: Transport = http, api_key: Optional[str] = None, only: Iterable[str] = (), world_seed: int = 1,
        parallel: int = 4, progress: Callable[[str], None] = lambda _: None, style: str = "describe"
        ) -> Dict[str, Any]:
    if style not in fields.STYLES:
        raise ValueError(f"prompt style must be one of {', '.join(fields.STYLES)}")
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    runs = QUICK_RUNS if quick else RUNS
    started = dt.datetime.now()
    version = _get(base, "/api/version", headers, transport)
    result: Dict[str, Any] = {
        "model": model, "thinking": thinking, "runs": runs, "world_seed": world_seed, "base_url": base,
        "prompt_style": style,      # "describe": every field explained; "examples": plus an invented example answer
        "started": started.isoformat(timespec="seconds"), "sampling": {},
        # the hardware, to compare machines later: the server's (ai-serve says what it is) and this one, which is
        # the same machine when the server is on loopback
        "server": device.server(version) if version else None, "client": device.local(),
        "same_host": _same_host(base), "instance": None, "dimensions": {}, "skipped": {}}
    world = World(world_seed)
    limits = {dim.ID: dim.MAX_TOKENS for dim in ALL if hasattr(dim, "MAX_TOKENS")}     # a dimension's own token limit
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
                   prompt_tps=timings.get("prompt_per_second"))
        return out

    def ask(it: I.Item, seed: int, params: Dict[str, float], timed: bool) -> Dict[str, Any]:
        common = {"model": model, "seed": seed, "max_tokens": max(MAX_TOKENS[thinking], limits.get(it.dimension, 0)),
                  "parallel": parallel,       # ai-serve loads the model with that many slots; others ignore it
                  "chat_template_kwargs": {"enable_thinking": thinking}, **params}
        attempt: Dict[str, Any] = {"seed": seed, "timed": timed}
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
                raise _ServerError(r["error"])
            return r["message"]
        try:
            played = episode.play(it, chat)
            attempt.update(calls=played["calls"], answer=played["final"], observed=played["observed"],
                           bad_calls=played["stats"]["bad_calls"], loops_stopped=played["stats"]["loops_stopped"],
                           **I.check_observed(it, played["observed"]))
        except _ServerError as e:
            attempt.update(passed=False, error=str(e))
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

    for dim in ALL:
        if only and dim.ID not in only:
            continue
        why_not = getattr(dim, "available", lambda: "")()
        if why_not:
            result["skipped"][dim.ID] = why_not
            continue
        rec = sampling.recommended(model, thinking, dim.SAMPLING_TASK)
        result["sampling"][dim.SAMPLING_TASK] = {"params": rec.params, "source": rec.source}
        items: Dict[str, Dict[str, Any]] = {}
        dim_t0 = time.monotonic()
        for it in dim.build(world):
            entry = items[it.id] = {"title": it.title, "prompt": I.shown(it, style), "attempts": []}
            # the very first item starts with GIVE_UP_AFTER runs alone, so a server that never answers is noticed
            alone = runs if parallel <= 1 else GIVE_UP_AFTER if asked == 0 else 1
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
            rest = range(alone + 1, runs + 1)
            if rest:                                   # side by side: these only add to the statistics
                with ThreadPoolExecutor(max_workers=parallel) as pool:
                    batch = list(pool.map(lambda sd: ask(it, sd, rec.params, timed=False), rest))
                entry["attempts"] += batch
                for a in batch:
                    failed_in_a_row = failed_in_a_row + 1 if "error" in a else 0
                if failed_in_a_row >= GIVE_UP_AFTER_LATER:
                    return _stop(batch[-1]["error"])
            if it.tests:                               # run the answers' code in the sandbox, one after another
                if not box:
                    box.append(sandbox.Sandbox().__enter__())
                for a in entry["attempts"]:
                    if "error" not in a:
                        a.update(dim.check(it, a.get("answer"), box[0]))
            progress(f"{it.id}: {sum(a['passed'] for a in entry['attempts'])}/{runs}")
        if dim.ID in result["skipped"]:
            continue
        summary = summarise(items)
        summary["speed"]["seconds"] = round(time.monotonic() - dim_t0, 1)       # wall time of the dimension
        result["dimensions"][dim.ID] = {"title": dim.TITLE, **summary, "items": items}
        if summary["reliability"]["errors"]:
            result["incomplete"] = True       # some runs got no answer from the server: left out of the scores
    if box:
        box[0].__exit__(None, None, None)
    return _save(result, out_dir, started)


def _save(result: Dict[str, Any], out_dir: Path, started: dt.datetime) -> Dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    style = "" if result.get("prompt_style", "describe") == "describe" else f"-{result['prompt_style']}"
    name = (f"{started:%Y%m%d-%H%M%S}-{_slug(result['model'])}-{'think' if result['thinking'] else 'nothink'}"
            f"{style}.json")
    (out_dir / name).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    result["file"] = str(out_dir / name)
    return result


def recheck(saved: Dict[str, Any]) -> Dict[str, Any]:
    """A saved result scored again with today's checks, from its stored answers (no model needed)."""
    world = World(saved.get("world_seed", 1))
    gold = {it.id: it for dim in ALL for it in dim.build(world)}
    out = dict(saved, dimensions={})
    by_id = {dim.ID: dim for dim in ALL}
    box: List[Any] = []

    def again(it: I.Item, a: Dict[str, Any], did: str) -> Dict[str, Any]:
        if it.tools:        # replayed on today's simulator, so a fix there reaches old results
            return I.check_observed(it, episode.replay(it, a.get("calls") or []))
        if it.tests:
            if not box:
                box.append(sandbox.Sandbox().__enter__())
            return by_id[did].check(it, a.get("answer"), box[0])
        return I.check(it, a.get("answer"))

    for did, dim in (saved.get("dimensions") or {}).items():
        items = {}
        for iid, entry in dim["items"].items():
            attempts = [a if iid not in gold or "error" in a else dict(a, **again(gold[iid], a, did))
                        for a in entry["attempts"]]
            items[iid] = dict(entry, attempts=attempts)
        summary = summarise(items)
        summary["speed"]["seconds"] = (dim.get("speed") or {}).get("seconds")     # wall time: only the run knows it
        out["dimensions"][did] = {"title": dim.get("title"), **summary, "items": items}
    if box:
        box[0].__exit__(None, None, None)
    return out
