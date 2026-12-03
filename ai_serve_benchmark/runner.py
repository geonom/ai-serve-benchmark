"""Runs every test against an OpenAI-compatible server (ai-serve's /v1, or Ollama, LM Studio ...) and writes one
JSON file per model and thinking mode: the hardware, each test's transcript, its checkpoints and points, and times.

Fixed conditions: temperature 0, a fixed seed, thinking explicitly on or off (`chat_template_kwargs.enable_thinking`
-- never the chat template's default)."""
from __future__ import annotations

import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from ai_serve_benchmark import device, scenario as S
from ai_serve_benchmark.scenarios import ALL

SEED = 1
TIMEOUT_S = 600
RETRIES, RETRY_WAIT_S = 4, 25   # ai-serve's 507 (no GPU room right now: a model used < 20 s ago stays): wait, ask again
MAX_TOKENS = {False: 1024, True: 8192}     # thinking needs room before the answer

# (url, json body or None for GET, headers, timeout) -> (status, parsed JSON)
Transport = Callable[[str, Optional[Dict[str, Any]], Dict[str, str], float], Tuple[int, Dict[str, Any]]]


class ServerError(Exception):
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


def run(base_url: str, model: str, thinking: bool = False, out_dir: Path = Path("results"),
        transport: Transport = http, api_key: Optional[str] = None, only: Iterable[str] = (),
        progress: Callable[[str], None] = lambda _: None) -> Dict[str, Any]:
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    started = dt.datetime.now()
    version = _get(base, "/api/version", headers, transport)
    result: Dict[str, Any] = {
        "model": model, "thinking": thinking, "temperature": 0, "seed": SEED, "base_url": base,
        "started": started.isoformat(timespec="seconds"),
        # the hardware, to compare machines later: the server's (ai-serve says what it is) and this one, which is
        # the same machine when the server is on loopback
        "server": device.server(version) if version else None, "client": device.local(),
        "same_host": _same_host(base), "instance": None, "tests": {}}
    first = [True]

    def chat(messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> Dict[str, Any]:
        body = {"model": model, "messages": messages, "temperature": 0, "seed": SEED,
                "max_tokens": MAX_TOKENS[thinking], "chat_template_kwargs": {"enable_thinking": thinking}}
        if tools:   # some servers refuse an empty list, or tool_choice without tools
            body.update(tools=tools, tool_choice="auto")
        t0 = time.monotonic()
        status, answer = transport(base + "/v1/chat/completions", body, headers, TIMEOUT_S)
        for _ in range(RETRIES):
            if status != 507:
                break
            time.sleep(RETRY_WAIT_S)
            status, answer = transport(base + "/v1/chat/completions", body, headers, TIMEOUT_S)
        if first[0]:
            result["first_request_seconds"] = round(time.monotonic() - t0, 2)   # loading included
            first[0] = False
            if version:     # loaded now: how ai-serve placed it (GPUs, context, slots, MTP)
                page = _get(base, "/api/status", headers, transport)
                if page:
                    result["instance"] = device.instance(page, model, _get(base, "/v1/llm/models", headers,
                                                                            transport))
        message = ((answer.get("choices") or [{}])[0] or {}).get("message") if status == 200 else None
        if not message:
            raise ServerError((answer.get("error") or {}).get("message") or f"HTTP {status}")
        return message

    for sc in ALL:
        if only and sc.id not in only:
            continue
        t0 = time.monotonic()
        entry: Dict[str, Any] = {"dimension": sc.dimension, "title": sc.title}
        try:
            transcript = S.play(sc, chat)
            entry.update(S.score(sc, transcript), transcript=transcript)
        except ServerError as e:
            entry.update(points=0, max=len(sc.checkpoints), checkpoints=[], error=str(e))
        entry["seconds"] = round(time.monotonic() - t0, 2)
        result["tests"][sc.id] = entry
        progress(f"{sc.id}: {entry['points']}/{entry['max']} ({entry['seconds']:.1f} s)")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{started:%Y%m%d-%H%M%S}-{_slug(model)}-{'think' if thinking else 'nothink'}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    result["file"] = str(path)
    return result


def recheck(saved: Dict[str, Any]) -> Dict[str, Any]:
    """A saved result scored again with today's checkpoints, from its transcripts (no model needed)."""
    out = dict(saved, tests=dict(saved.get("tests") or {}))
    by_id = {sc.id: sc for sc in ALL}
    for tid, entry in out["tests"].items():
        if tid in by_id and entry.get("transcript"):
            out["tests"][tid] = dict(entry, **S.score(by_id[tid], entry["transcript"]))
    return out
