"""Runs tasks against an OpenAI-compatible server (ai-serve's /v1, or Ollama, LM Studio ...) under fixed conditions,
writes one JSON line per attempt and sums up per task stage: pass rate, Wilson interval, n, errors, times.

Fixed conditions: temperature 0, the run's seed, thinking explicitly on or off (`chat_template_kwargs.enable_thinking`
-- never the template's default), the same instances for every model (drawn from the seed)."""
from __future__ import annotations

import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from ai_serve_benchmark import device, stats
from ai_serve_benchmark.tasks import tool_use

TASKS = {tool_use.TASK: tool_use}
TIERS = {"quick": 5, "full": 20}
TIMEOUT_S = 600
MAX_TOKENS = {False: 512, True: 4096}     # thinking needs room before the answer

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


def run(base_url: str, model: str, tier: str = "quick", thinking: bool = False, seed: int = 1,
        out_dir: Path = Path("results"), transport: Transport = http, api_key: Optional[str] = None,
        tasks: Iterable[str] = tuple(TASKS), progress: Callable[[str], None] = lambda _: None) -> Dict[str, Dict]:
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    n = TIERS[tier]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    started = dt.datetime.now()
    path = out_dir / f"{started:%Y%m%d-%H%M%S}-{_slug(model)}-{'think' if thinking else 'nothink'}.jsonl"
    attempts: List[Dict[str, Any]] = []
    version = _get(base, "/api/version", headers, transport)
    with path.open("w", encoding="utf-8") as out:
        out.write(json.dumps({"kind": "run", "model": model, "base_url": base, "tier": tier, "n": n, "seed": seed,
                              "thinking": thinking, "temperature": 0, "started": started.isoformat(timespec="seconds"),
                              # the hardware, to compare machines later: the server's (ai-serve says what it is)
                              # and this one, which is the same machine when the server is on loopback
                              "server": device.server(version) if version else None, "client": device.local(),
                              "same_host": _same_host(base)}) + "\n")
        first = True
        for name in tasks:
            mod = TASKS[name]
            for inst in mod.instances(seed, n):
                body = {"model": model, "messages": inst.messages, "tools": inst.tools, "tool_choice": "auto",
                        "temperature": 0, "seed": seed, "max_tokens": MAX_TOKENS[thinking],
                        "chat_template_kwargs": {"enable_thinking": thinking}}
                t0 = time.monotonic()
                status, answer = transport(base + "/v1/chat/completions", body, headers, TIMEOUT_S)
                seconds = round(time.monotonic() - t0, 3)
                row: Dict[str, Any] = {"kind": "attempt", "task": inst.task, "stage": inst.stage, "id": inst.id,
                                       "lang": inst.lang, "expect": inst.expect, "cold": first, "seconds": seconds,
                                       "status": status}
                first = False
                choice = (answer.get("choices") or [{}])[0] if status == 200 else {}
                message = choice.get("message")
                if not message:
                    row.update(error=(answer.get("error") or {}).get("message") or f"HTTP {status}", passed=False,
                               checks=[])
                else:
                    checks = mod.check(inst, message)
                    row.update(message=message, finish_reason=choice.get("finish_reason"),
                               tokens=(answer.get("usage") or {}).get("completion_tokens"), checks=checks,
                               passed=all(c["ok"] for c in checks))
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                if row["cold"] and version:   # loaded now: how ai-serve placed it (GPUs, context, slots, MTP)
                    page = _get(base, "/api/status", headers, transport)
                    placed = device.instance(page, model, _get(base, "/v1/llm/models", headers, transport)) if page else None
                    out.write(json.dumps({"kind": "instance", "instance": placed}) + "\n")
                out.flush()
                attempts.append(row)
                progress(f"{inst.id}: {'pass' if row['passed'] else 'fail'} ({seconds:.1f} s)")
    summary = summarise(attempts)
    progress(f"written: {path}")
    return summary


def summarise(attempts: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for a in attempts:
        groups.setdefault(f"{a['task']}/{a['stage']}", []).append(a)
    out = {}
    for key, rows in groups.items():
        k, n = sum(r["passed"] for r in rows), len(rows)
        warm = [r["seconds"] for r in rows if not r["cold"] and "error" not in r]
        out[key] = {"n": n, "passed": k, "rate": k / n if n else 0.0, "interval": stats.wilson(k, n),
                    "errors": sum("error" in r for r in rows), "seconds": stats.spread(warm),
                    "cold_seconds": next((r["seconds"] for r in rows if r["cold"]), None)}
    return out


def load(path: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    lines = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    return lines[0], [x for x in lines if x.get("kind") == "attempt"]


def recheck(meta: Dict[str, Any], attempts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The stored answers scored again with today's checks (the instances are drawn again from the run's seed)."""
    by_id = {}
    for name, mod in TASKS.items():
        for inst in mod.instances(meta["seed"], meta["n"]):
            by_id[inst.id] = (mod, inst)
    out = []
    for a in attempts:
        a = dict(a)
        mod, inst = by_id[a["id"]]
        if a.get("message"):
            a["checks"] = mod.check(inst, a["message"])
            a["passed"] = all(c["ok"] for c in a["checks"])
        out.append(a)
    return out


def compare(path_a: Path, path_b: Path) -> Dict[str, Dict[str, Any]]:
    """Two runs over the same instances, paired by instance id: per task stage, how often only A or only B passed,
    McNemar's p and a verdict that names a winner only when the test says so."""
    run_a, a = load(path_a)
    run_b, b = load(path_b)
    if run_a["seed"] != run_b["seed"] or {x["id"] for x in a} != {x["id"] for x in b}:
        raise ValueError("the runs did not use the same instances (seed or tier differ) -- they can't be paired")
    by_b = {x["id"]: x for x in b}
    out: Dict[str, Dict[str, Any]] = {}
    for x in a:
        key = f"{x['task']}/{x['stage']}"
        row = out.setdefault(key, {"pairs": 0, "only_a": 0, "only_b": 0})
        y = by_b[x["id"]]
        row["pairs"] += 1
        row["only_a"] += bool(x["passed"] and not y["passed"])
        row["only_b"] += bool(y["passed"] and not x["passed"])
    for row in out.values():
        row["p"] = stats.mcnemar(row["only_a"], row["only_b"])
        row["verdict"] = stats.verdict(row["only_a"], row["only_b"])
    return out
