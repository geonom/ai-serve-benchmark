"""How fast a model reads and writes, by how much context is really filled.

Apart from the tasks: nothing here is scored. For each size the model gets that many tokens of the company's
delivery log -- new text every time, so nothing of it is in the server's cache -- and writes a fixed number of
tokens after it. Read from the server's own timings (llama.cpp's `timings`):

- reading (prefill): prompt tokens per second, and the seconds before the first token;
- writing (generation): tokens per second after that much context.
- memory: what the model takes on the graphics cards and in RAM with a context of that size, as ai-serve measures
  it after the requests (not there for other servers).

Servers that send no `timings` (Ollama, LM Studio, other engines): `--client-timing` streams the answer and times it
here instead (stream_http): reading = prompt tokens / seconds until the first token arrives, writing = the tokens after
the first / the seconds after it. The first figure includes the connection and the first token itself, so it comes
out a little lower than the server's own count; a llama-server, which sends `timings` in its last chunk too, keeps
both (`server_read_tps`, `server_write_tps`) so the two can be compared.

The size on the x axis is the number of prompt tokens the server counted, not the size aimed at. One request at a
time (one slot), so the figures are those of a single answer. Every size is measured in a context of
its own size (the size plus room for the answer), so the model is loaded anew for each -- a small text in a large
context is not what is measured here. A size that does not fit the model's context is left
out, a request the server refuses is recorded as it came back.
"""
from __future__ import annotations

import datetime as dt
import json
import random
import statistics
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from ai_serve_benchmark import device
from ai_serve_benchmark import runner
from ai_serve_benchmark.world import World

FILLS = (500, 2000, 8000, 16000, 30000, 64000, 92000, 128000)     # prompt tokens aimed at
WRITE = 200                                 # tokens written after each
REPEATS = 3
ROOM = 1200                                 # context beyond the largest fill: the answer and a margin
CHARS_PER_TOKEN = 3.0                       # first guess; corrected from the first answer

ASK = ("Oben steht das Lieferprotokoll. Schreibe einen ausführlichen Bericht für die Geschäftsführung über "
       "Auffälligkeiten, Mengen und Kunden – mindestens 400 Wörter, als Fließtext.")


def log_text(seed: int, chars: int) -> str:
    """About `chars` characters of delivery log; its first line differs by seed, so no two share a beginning."""
    rnd = random.Random(seed)
    w = World(1)
    shops = ["Silberlöffel", "Blütenzucker", "Sandmann & Töchter", "Morgenrot", "Zuckerwerk", "Kranz & Krume",
             "Tortenhimmel", "Feinschnitt", "Mandelhof", "Süße Ecke"]
    sorts = ["Klassik", "Blaubeere", "Zitrone-Mohn", "Mango-Maracuja", "Schoko-Haselnuss"]
    notes = ["ohne Beanstandung", "Kühlbox zurückgenommen", "Annahme durch die Backstube", "Lieferschein fehlt, "
             "nachgereicht", "Temperatur bei Übergabe 4 °C", "Wunschtermin bestätigt", "ein Karton nachgeliefert"]
    lines = [f"LIEFERPROTOKOLL Kernweiß – Auszug {rnd.randrange(10**9):09d}, Stand {w.date_long(w.today)}"]
    size, n = len(lines[0]), 0
    while size < chars:
        n += 1
        line = (f"{n:05d} | KW-{rnd.randrange(10000, 99999)} | Konditorei {rnd.choice(shops)} | "
                f"{rnd.randrange(1, 25)} × {rnd.choice(sorts)} {rnd.choice((16, 20, 26))} cm | Tour "
                f"{rnd.randrange(1, 9)} | {rnd.choice(notes)}")
        lines.append(line)
        size += len(line) + 1
    return "\n".join(lines)


def memory(base: str, model: str, headers: Dict[str, str], transport: runner.Transport) -> Dict[str, Any]:
    """What the loaded model takes right now, as ai-serve measures it: {"vram_mb": on the cards together,
    "vram_by_gpu": {index: MB}, "ram_mb": the server process's resident memory (Linux, same machine)} -- {} for
    another server or when nothing is found."""
    out: Dict[str, Any] = {}
    try:
        want = device._base(model)
        page = runner._get(base, "/api/gpu/consumers", headers, transport) or {}
        by_gpu = {}
        for gpu in page.get("gpus") or []:
            mb = sum(c.get("mb") or 0 for c in gpu.get("consumers") or [] if c.get("label") == want)
            if mb:
                by_gpu[str(gpu.get("index"))] = mb
        if by_gpu:
            out.update(vram_mb=sum(by_gpu.values()), vram_by_gpu=by_gpu)
        status = runner._get(base, "/api/status", headers, transport) or {}
        pid = next((i.get("pid") for i in status.get("instances") or [] if device._base(i.get("model")) == want), None)
        if pid and runner._same_host(base):
            with open(f"/proc/{int(pid)}/status", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        out["ram_mb"] = int(line.split()[1]) // 1024
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return out


def stream_http(url: str, body: Optional[Dict[str, Any]], headers: Dict[str, str], timeout: float):
    """One streamed chat request (the runner's Transport shape), read as it arrives: {"stream": {"first_s",
    "total_s", "chunks"}, "usage", "timings"} -- the seconds until the first chunk with text or reasoning and until
    the end, and the usage and timings the server sent last. An HTTP error is its status and body, as in runner.http."""
    import http.client
    import time
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "text/event-stream", **headers})
    t0 = time.monotonic()
    first, chunks, usage, timings = None, 0, None, None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    ev = json.loads(data)
                except ValueError:
                    continue
                for ch in ev.get("choices") or []:
                    d = ch.get("delta") or {}
                    if d.get("content") or d.get("reasoning_content") or d.get("reasoning"):
                        chunks += 1
                        if first is None:
                            first = time.monotonic() - t0
                usage = ev.get("usage") or usage
                timings = ev.get("timings") or timings
            total = time.monotonic() - t0
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (TimeoutError, ValueError, urllib.error.URLError, http.client.HTTPException, OSError) as e:
        return 0, {"error": {"message": str(e)}}
    return 200, {"stream": {"first_s": first, "total_s": total, "chunks": chunks}, "usage": usage or {},
                 "timings": timings or {}}


def reading(answer: Dict[str, Any], client: bool) -> Dict[str, Any]:
    """One run's figures from an answer: the server's `timings`, or with `client` the times taken here (see the
    module's docstring), the server's kept beside them when it sent any."""
    t, usage = answer.get("timings") or {}, answer.get("usage") or {}
    tokens = t.get("prompt_n") or usage.get("prompt_tokens")
    if t.get("cache_n"):                            # the server read part of it from its cache after all
        tokens = (t.get("prompt_n") or 0) + t["cache_n"]
    written = t.get("predicted_n") or usage.get("completion_tokens")
    run = {"prompt_tokens": tokens, "read_tps": t.get("prompt_per_second"),
           "wait_s": round(t["prompt_ms"] / 1000, 3) if t.get("prompt_ms") is not None else None,
           "written": written, "write_tps": t.get("predicted_per_second"), "cached": t.get("cache_n") or 0}
    if not client:
        return run
    st = answer.get("stream") or {}
    first, total = st.get("first_s"), st.get("total_s")
    written = usage.get("completion_tokens") or t.get("predicted_n") or st.get("chunks")
    run.update(timed="client", server_read_tps=run["read_tps"], server_write_tps=run["write_tps"],
               written=written, wait_s=round(first, 3) if first else None,
               read_tps=round(tokens / first, 2) if tokens and first else None,
               write_tps=(round((written - 1) / (total - first), 2)
                          if written and written > 1 and first is not None and total and total > first else None))
    return run


def _median(values: Sequence[Optional[float]]) -> Optional[float]:
    got = [v for v in values if v is not None]
    return round(statistics.median(got), 2) if got else None


def measure(base_url: str, model: str, out_dir: Path = Path("results/speed"), fills: Sequence[int] = FILLS,
            repeats: int = REPEATS, gpu: Optional[str] = None, transport: runner.Transport = runner.http,
            api_key: Optional[str] = None, progress: Callable[[str], None] = lambda _: None,
            client_timing: bool = False) -> Dict[str, Any]:
    base = base_url.rstrip("/")
    if client_timing and transport is runner.http:
        transport = stream_http
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    started = dt.datetime.now()
    version = runner._get(base, "/api/version", headers, transport)
    catalog = runner._get(base, "/v1/llm/models", headers, transport) if version else None
    row = next((m for m in (catalog or {}).get("models", []) if m.get("id") == model), {})
    limit = row.get("context_length")
    fills = [f for f in fills if not limit or f + ROOM <= limit]
    result: Dict[str, Any] = {
        "kind": "speed", "model": model, "started": started.isoformat(timespec="seconds"), "base_url": base,
        "gpu_asked": gpu, "write_tokens": WRITE, "repeats": repeats, "timed": "client" if client_timing else "server",
        "server": device.server(version) if version else None, "instance": None, "points": []}
    if not fills:
        result["error"] = "no size fits the model's context"
    ratio, seed = CHARS_PER_TOKEN, 0
    for fill in fills:
        ctx = fill + ROOM       # every size in a context of its own size: the model is loaded anew for each
        runs: List[Dict[str, Any]] = []
        for _ in range(repeats):
            seed += 1
            body: Dict[str, Any] = {
                "model": model, "max_tokens": WRITE, "seed": seed, "cache_prompt": False,
                "ctx_size": ctx, "parallel": 1,             # ai-serve loads with these; others ignore them
                "chat_template_kwargs": {"enable_thinking": False},
                "messages": [{"role": "user", "content": log_text(seed, int(fill * ratio)) + "\n\n" + ASK}]}
            if gpu is not None:
                body["gpu_id"] = int(gpu) if str(gpu).isdigit() else gpu
            if client_timing:
                body.update(stream=True, stream_options={"include_usage": True})
            status, answer = runner.patient(transport, base + "/v1/chat/completions", body, headers)
            if status != 200:
                runs.append({"error": runner._error_text(answer, status)[:300]})
                break                                       # larger ones would be refused as well
            run = reading(answer, client_timing)
            runs.append(run)
            tokens = run["prompt_tokens"]
            if tokens:                                      # aim better next time
                ratio = len(body["messages"][0]["content"]) / tokens
            if result["instance"] is None and version:
                page = runner._get(base, "/api/status", headers, transport)
                if page:
                    result["instance"] = device.instance(page, model, catalog)
        good = [r for r in runs if "error" not in r]
        point = {"aimed": fill, "ctx_size": ctx, "runs": runs,
                 **(memory(base, model, headers, transport) if good and version else {}),
                 "prompt_tokens": _median([r["prompt_tokens"] for r in good]),
                 "read_tps": _median([r["read_tps"] for r in good]),
                 "wait_s": _median([r["wait_s"] for r in good]),
                 "write_tps": _median([r["write_tps"] for r in good]),
                 "written": _median([r["written"] for r in good])}
        result["points"].append(point)
        progress(f"{model} {fill}: read {point['read_tps']} t/s, write {point['write_tps']} t/s")
        if not good:
            break
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"speed-{started:%Y%m%d-%H%M%S}-{runner._slug(model)}.json"
    (out_dir / name).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    result["file"] = str(out_dir / name)
    return result


def load(folder: Path) -> List[Dict[str, Any]]:
    """Speed files of a results folder (its `speed` subfolder), the newest per model and cards."""
    newest: Dict[Any, Dict[str, Any]] = {}
    for p in sorted(Path(folder).glob("speed/speed-*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if d.get("kind") == "speed":
            newest[(d.get("model"), tuple((d.get("instance") or {}).get("gpu_ids") or []))] = d
    return list(newest.values())
