"""Runs every item of every dimension against an OpenAI-compatible server (ai-serve's /v1, or Ollama, LM Studio ...).

Each item runs RUNS times (QUICK_RUNS in quick mode) with seeds 1..n and the sampling its maker recommends
(sampling.py) -- never greedy. An item's score is the share of runs it solved; a dimension's score is the sum over
its items. Thinking is set explicitly (`chat_template_kwargs.enable_thinking`), answers must follow the item's JSON
schema (`response_format`). One JSON file per model and thinking mode holds the hardware, every answer, speed and
what went wrong on the side."""
from __future__ import annotations

import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from ai_serve_benchmark import device, sampling
from ai_serve_benchmark import item as I
from ai_serve_benchmark.dimensions import ALL
from ai_serve_benchmark.world import World

RUNS, QUICK_RUNS = 12, 5
TIMEOUT_S = 600
RETRIES, RETRY_WAIT_S = 4, 25   # ai-serve's 507 (no GPU room right now: a model used < 20 s ago stays): wait, ask again
MAX_TOKENS = {False: 1024, True: 8192}     # thinking needs room before the answer
GIVE_UP_AFTER = 3               # server errors in a row at the very start: the model can't be served, stop

# (url, json body or None for GET, headers, timeout) -> (status, parsed JSON)
Transport = Callable[[str, Optional[Dict[str, Any]], Dict[str, str], float], Tuple[int, Dict[str, Any]]]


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
        it["passed"] = sum(a["passed"] for a in it["attempts"])
        it["runs"] = len(it["attempts"])
        it["stability"] = ("always" if it["runs"] and it["passed"] == it["runs"] else
                           "never" if it["passed"] == 0 else "mixed")
        stability[it["stability"]] += 1
    warm = [a for a in attempts if not a.get("cold") and "error" not in a]
    return {
        "score": round(sum(it["passed"] / it["runs"] for it in items.values() if it["runs"]), 2),
        "max": len(items), "stability": stability,
        "speed": {"requests": len(attempts), "seconds": round(sum(a["seconds"] for a in attempts), 1),
                  "seconds_per_request": _mean([a["seconds"] for a in warm], 2),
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
                        "errors": sum("error" in a for a in attempts),
                        "retried_507": sum(a.get("retried_507", 0) for a in attempts)}}


def run(base_url: str, model: str, thinking: bool = False, quick: bool = False, out_dir: Path = Path("results"),
        transport: Transport = http, api_key: Optional[str] = None, only: Iterable[str] = (), world_seed: int = 1,
        progress: Callable[[str], None] = lambda _: None) -> Dict[str, Any]:
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    runs = QUICK_RUNS if quick else RUNS
    started = dt.datetime.now()
    version = _get(base, "/api/version", headers, transport)
    result: Dict[str, Any] = {
        "model": model, "thinking": thinking, "runs": runs, "world_seed": world_seed, "base_url": base,
        "started": started.isoformat(timespec="seconds"), "sampling": {},
        # the hardware, to compare machines later: the server's (ai-serve says what it is) and this one, which is
        # the same machine when the server is on loopback
        "server": device.server(version) if version else None, "client": device.local(),
        "same_host": _same_host(base), "instance": None, "dimensions": {}}
    world = World(world_seed)
    asked = failed_in_a_row = 0

    def ask(it: I.Item, seed: int, params: Dict[str, float]) -> Dict[str, Any]:
        nonlocal asked
        body = {"model": model, "seed": seed, "max_tokens": MAX_TOKENS[thinking],
                "messages": [{"role": "system", "content": it.system}, {"role": "user", "content": it.user}],
                "chat_template_kwargs": {"enable_thinking": thinking},
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": it.id.replace("/", "_"), "strict": True, "schema": it.schema}},
                **params}
        url, retried = base + "/v1/chat/completions", 0
        t0 = time.monotonic()
        status, answer = transport(url, body, headers, TIMEOUT_S)
        while status == 507 and retried < RETRIES:     # no GPU room right now: wait, ask again
            time.sleep(RETRY_WAIT_S)
            retried += 1
            t0 = time.monotonic()
            status, answer = transport(url, body, headers, TIMEOUT_S)
        attempt: Dict[str, Any] = {"seed": seed, "seconds": round(time.monotonic() - t0, 3), "cold": asked == 0,
                                   "retried_507": retried}
        asked += 1
        if attempt["cold"]:
            result["first_request_seconds"] = attempt["seconds"]      # loading included
            if version and status == 200:     # loaded now: how ai-serve placed it (GPUs, context, slots, MTP)
                page = _get(base, "/api/status", headers, transport)
                if page:
                    result["instance"] = device.instance(page, model, _get(base, "/v1/llm/models", headers,
                                                                            transport))
        choice = ((answer.get("choices") or [{}])[0] or {}) if status == 200 else {}
        message = choice.get("message")
        if not message:
            attempt.update(passed=False, error=_error_text(answer, status))
            return attempt
        usage, timings = answer.get("usage") or {}, answer.get("timings") or {}
        attempt.update(answer=message.get("content"), finish_reason=choice.get("finish_reason"),
                       tokens=usage.get("completion_tokens"), gen_tps=timings.get("predicted_per_second"),
                       prompt_tps=timings.get("prompt_per_second"), **I.check(it, message.get("content")))
        return attempt

    for dim in ALL:
        if only and dim.ID not in only:
            continue
        rec = sampling.recommended(model, thinking, dim.SAMPLING_TASK)
        result["sampling"][dim.SAMPLING_TASK] = {"params": rec.params, "source": rec.source}
        items: Dict[str, Dict[str, Any]] = {}
        for it in dim.build(world):
            entry = items[it.id] = {"title": it.title, "attempts": []}
            for seed in range(1, runs + 1):
                attempt = ask(it, seed, rec.params)
                entry["attempts"].append(attempt)
                failed_in_a_row = failed_in_a_row + 1 if "error" in attempt else 0
                if failed_in_a_row == asked == GIVE_UP_AFTER:
                    result["error"] = f"the server never answered: {attempt['error']}"
                    return _save(result, out_dir, started)
            progress(f"{it.id}: {sum(a['passed'] for a in entry['attempts'])}/{runs}")
        result["dimensions"][dim.ID] = {"title": dim.TITLE, **summarise(items), "items": items}
    return _save(result, out_dir, started)


def _save(result: Dict[str, Any], out_dir: Path, started: dt.datetime) -> Dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"{started:%Y%m%d-%H%M%S}-{_slug(result['model'])}-{'think' if result['thinking'] else 'nothink'}.json"
    (out_dir / name).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    result["file"] = str(out_dir / name)
    return result


def recheck(saved: Dict[str, Any]) -> Dict[str, Any]:
    """A saved result scored again with today's checks, from its stored answers (no model needed)."""
    world = World(saved.get("world_seed", 1))
    gold = {it.id: it for dim in ALL for it in dim.build(world)}
    out = dict(saved, dimensions={})
    for did, dim in (saved.get("dimensions") or {}).items():
        items = {}
        for iid, entry in dim["items"].items():
            attempts = [dict(a, **I.check(gold[iid], a.get("answer"))) if iid in gold and "error" not in a else a
                        for a in entry["attempts"]]
            items[iid] = dict(entry, attempts=attempts)
        out["dimensions"][did] = {"title": dim.get("title"), **summarise(items), "items": items}
    return out
