"""Engines and hardware: the same model file through several inference engines (llama.cpp, Ollama, LM Studio,
PolyStrata, the Strata project's own engine) on rented boxes with small graphics cards, each in a large context
(131072 tokens, Qwen4 also 262144), speed only -- measured with `speed --client-timing`, the same way for every engine.

The folder (results/engines/):
- <box>/box.json -- {card, vram_gb, cpu, host: {ram_gb (the RAM the machine had for the runs), vram_bw_gbs, pcie,
  pcie_gbs, ram_max, disk_read_gbs}} -- the bandwidths are the parts' maxima, not measured; the disk read is
  measured on the box (fio, 4 GiB in order, direct)
- <box>/full.log -- the box's progress lines: "DONE <engine> <model> <ctx>" and "FAIL <engine> <model> <ctx>: <why>"
- <box>/<engine>-<model>-<ctx>/speed-*.json -- speed.measure()'s file of that run (the newest counts)

A size the server answered without a single token (PolyStrata refusing for VRAM, say) is no figure: it is kept as
refused, never as zero. A run that failed and later succeeded counts as succeeded. Nothing a box wrote becomes
markup. The page is plain HTML, no scripts, like the rest of the site."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ai_serve_benchmark import charts
from ai_serve_benchmark.report import _e

ENGINES = {"llamacpp": "llama.cpp", "llamacpp-nomtp": "llama.cpp", "ollama": "Ollama",
           "ollama-mtp": "Ollama, its own MTP build", "lmstudio": "LM Studio", "polystrata": "PolyStrata",
           "strata": "Strata", "basalt": "Basalt"}
MODELS = {"g26": "Gemma 4 26B-A4B UD-Q4_K_M", "q4": "Qwen4-35B-A3B UD-Q4_K_XL", "ink": "Inkling 2 Mini UD-Q4_K_XL",
          "g26-UD-Q3_K_M": "Gemma 4 26B-A4B UD-Q3_K_M", "g26-Q8_0": "Gemma 4 26B-A4B Q8_0",
          "q4-UD-Q3_K_XL": "Qwen4-35B-A3B UD-Q3_K_XL", "q4-UD-Q8_K_XL": "Qwen4-35B-A3B UD-Q8_K_XL",
          # Basalt runs its own packs, not Unsloth's files: their own tables
          "basalt-g26": "Gemma 4 26B-A4B, Basalt's NVFP4 pack", "basalt-q4": "Qwen4-35B-A3B, Basalt's NVFP4 pack",
          "basalt-stq8": "Qwen4-35B-A3B, STQ pack for 8 GB (2.5 bits)",
          "basalt-stq16": "Qwen4-35B-A3B, STQ pack for 16 GB (3 bits)"}
WHY = {"create": "Ollama did not take the file", "load": "did not load", "setup": "setup failed",
       "no start": "did not start", "pull": "download failed"}
FILLS = (2000, 8000, 32000, 64000, 120000, 250000)
ORDER = list(ENGINES)


def _speed(run_dir: Path) -> Optional[Dict[str, Any]]:
    files = sorted(run_dir.glob("speed-*.json"))
    for p in reversed(files):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("kind") == "speed":
            return d
    return None


def load(folder: Path) -> List[Dict[str, Any]]:
    """Every run of every box: {box, card, vram_gb, cpu, host, engine, model, ctx, points: {aimed: (write, read)},
    refused: {aimed size: why it has no figure}, failed: reason or ""}."""
    runs: List[Dict[str, Any]] = []
    for bdir in sorted(p for p in Path(folder).iterdir() if p.is_dir()) if Path(folder).is_dir() else []:
        try:
            box = json.loads((bdir / "box.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        base = {"box": bdir.name, "card": str(box.get("card") or ""), "vram_gb": box.get("vram_gb"),
                "cpu": str(box.get("cpu") or ""), "host": box.get("host") or {}}
        state: Dict[Tuple[str, str, int], str] = {}
        log = (bdir / "full.log").read_text(encoding="utf-8", errors="replace") if (bdir / "full.log").exists() else ""
        for line in log.splitlines():
            parts = line.split()
            if len(parts) >= 4 and parts[0] in ("DONE", "FAIL") and parts[3].rstrip(":").isdigit():
                model = ("basalt-" + parts[2]) if parts[1] == "basalt" else parts[2]    # Basalt's packs: apart
                key = (parts[1], model, int(parts[3].rstrip(":")))
                state[key] = "" if parts[0] == "DONE" else line.split(":", 1)[-1].strip() if ":" in line else "failed"
        seen = set()
        for rdir in sorted(p for p in bdir.iterdir() if p.is_dir()):
            head, _, ctx = rdir.name.rpartition("-")
            engine = next((e for e in sorted(ENGINES, key=len, reverse=True) if head.startswith(e + "-")), None)
            if not engine or not ctx.isdigit():
                continue
            model, ctx_n = head[len(engine) + 1:], int(ctx)
            if engine == "basalt":           # its own packs: kept apart from the runs of Unsloth's files
                model = "basalt-" + model
            sp = _speed(rdir)
            if sp is None:
                continue
            pts, refused = {}, {}
            for p in sp.get("points") or []:
                if p.get("write_tps") is None:
                    err = next((str(x["error"]) for x in p.get("runs") or [] if isinstance(x, dict) and x.get("error")), "")
                    refused[p.get("aimed")] = ("timed out" if "timed out" in err.lower() else
                                               err[:60] if err else "answered without a token")
                else:
                    pts[p.get("aimed")] = (p["write_tps"], p.get("read_tps"))
            if not pts and state.get((engine, model, ctx_n)) == "":
                state[(engine, model, ctx_n)] = "no tokens"
            seen.add((engine, model, ctx_n))
            runs.append({**base, "engine": engine, "model": model, "ctx": ctx_n, "points": pts,
                         "refused": {a: w for a, w in refused.items() if a is not None},
                         "failed": "" if pts else (state.get((engine, model, ctx_n)) or "no tokens")})
        for (engine, model, ctx_n), why in state.items():
            if why and (engine, model, ctx_n) not in seen:
                runs.append({**base, "engine": engine, "model": model, "ctx": ctx_n, "points": {}, "refused": {},
                             "failed": why})
    return runs


def cell(run: Dict[str, Any], aimed: int) -> Optional[Tuple[float, Optional[float]]]:
    """(write, read) tokens per second at that filled size, or None."""
    return run["points"].get(aimed)


def same_card(runs: Sequence[Dict[str, Any]]) -> Dict[Tuple[str, Any], List[Dict[str, Any]]]:
    """Cards that ran on more than one machine: {(card, vram): [box, ...]} (one entry per box)."""
    by: Dict[Tuple[str, Any], Dict[str, Dict[str, Any]]] = {}
    for r in runs:
        by.setdefault((r["card"], r["vram_gb"]), {})[r["box"]] = r
    return {k: list(v.values()) for k, v in by.items() if len(v) > 1}


def engine_name(engine: str, model: str) -> str:
    """llama.cpp got the MTP draft head only with Gemma (Qwen4 and Inkling ran without one)."""
    if engine == "llamacpp":
        return "llama.cpp, MTP draft head" if model.startswith("g26") else "llama.cpp"
    return ENGINES.get(engine, engine)


def _n(v: Optional[float]) -> str:
    if v is None:
        return "–"
    return f"{v:,.0f}" if v >= 100 else f"{v:.1f}"


def _why(text: str) -> str:
    return WHY.get(text, text or "no tokens")


def page(runs: Sequence[Dict[str, Any]]) -> str:
    if not runs:
        return "<h1>Engines and hardware</h1><p>No runs yet.</p>"
    out = ["<h1>Engines and hardware</h1>"
           "<p>What to expect at home: the same model file, through different programs that run it, on computers "
           "with small graphics cards (rented ones, standing in for a PC with the same card and processor). A model "
           "too large for the card keeps part of itself in the computer's memory; how each program "
           "deals with that decides how fast it is. Each cell: <b>writing / reading</b> in tokens per second, at that "
           "many tokens already in the conversation. Every program was asked the same way and timed here, at the "
           "client (the first figure includes the wait for the first token).</p>"]
    sizes = sorted({r["vram_gb"] for r in runs if r["vram_gb"] is not None})
    for vram in sizes:
        out.append(f"<h2>{_e(vram)} GB graphics cards</h2>")
        for model in sorted({r["model"] for r in runs if r["vram_gb"] == vram}, key=lambda m: (m not in MODELS, m)):
            for ctx in sorted({r["ctx"] for r in runs if r["vram_gb"] == vram and r["model"] == model}):
                rows = [r for r in runs if r["vram_gb"] == vram and r["model"] == model and r["ctx"] == ctx]
                fills = [f for f in FILLS if any(f in r["points"] or f in r["refused"] for r in rows)]
                out.append(f"<h3>{_e(MODELS.get(model, model))}, context of {ctx:,} tokens</h3>"
                           "<div class=scroll><table><tr><th>Card</th><th>Computer</th><th>Program</th>"
                           + "".join(f"<th>{f:,} tokens</th>" for f in fills) + "</tr>")
                rows.sort(key=lambda r: (r["card"], r["cpu"], ORDER.index(r["engine"]) if r["engine"] in ORDER else 99))
                for r in rows:
                    tds = []
                    if r["failed"]:
                        tds.append(f"<td class=small colspan={len(fills) or 1}>{_e(_why(r['failed']))}</td>")
                    else:
                        for f in fills:
                            c = cell(r, f)
                            tds.append(f"<td class=n>{_n(c[0])} / {_n(c[1])}</td>" if c else
                                       (f"<td class=small>{_e(r['refused'][f])}</td>" if f in r["refused"] else "<td>–</td>"))
                    out.append(f"<tr><td>{_e(r['card'])}</td><td>{_e(r['cpu'])}</td>"
                               f"<td>{_e(engine_name(r['engine'], r['model']))}</td>{''.join(tds)}</tr>")
                out.append("</table></div>")
    out.append("<h2>Writing speed as the conversation grows</h2>")
    for (box, model, ctx) in sorted({(r["box"], r["model"], r["ctx"]) for r in runs if r["points"]}):
        rows = [r for r in runs if (r["box"], r["model"], r["ctx"]) == (box, model, ctx) and r["points"]]
        if len(rows) < 2:
            continue
        b = rows[0]
        out.append(f"<h3>{_e(MODELS.get(model, model))} on {_e(b['card'])} ({_e(b['vram_gb'])} GB, {_e(b['cpu'])}), "
                   f"context {ctx:,}</h3>"
                   + charts.lines([(engine_name(r["engine"], r["model"]),
                                    [(a, w) for a, (w, _) in sorted(r["points"].items())]) for r in rows],
                                  "tokens in the conversation", "tokens per second written"))
    pairs = same_card(runs)
    if pairs:
        out.append("<h2>What the computer behind the card does</h2><p>The same graphics card in computers with "
                   "different processors. A program that computes the part of the model outside the card on the "
                   "processor depends on it; one that keeps the busy parts on the card much less.</p>")
        for (card, vram), boxes in sorted(pairs.items()):
            out.append(f"<h3>{_e(card)}, {_e(vram)} GB</h3><div class=scroll><table><tr><th>Computer</th>"
                       "<th>Program</th><th>Model</th><th>8,000 tokens</th><th>120,000 tokens</th></tr>")
            for r in sorted((r for r in runs if (r["card"], r["vram_gb"]) == (card, vram) and r["points"]
                             and r["ctx"] == 131072), key=lambda r: (r["model"], ORDER.index(r["engine"])
                                                                     if r["engine"] in ORDER else 99, r["cpu"])):
                c1, c2 = cell(r, 8000), cell(r, 120000)
                out.append(f"<tr><td>{_e(r['cpu'])}</td><td>{_e(engine_name(r['engine'], r['model']))}</td>"
                           f"<td>{_e(MODELS.get(r['model'], r['model']))}</td>"
                           f"<td class=n>{_n(c1[0]) + ' / ' + _n(c1[1]) if c1 else '–'}</td>"
                           f"<td class=n>{_n(c2[0]) + ' / ' + _n(c2[1]) if c2 else '–'}</td></tr>")
            out.append("</table></div>")
    out.append("<h2>The computers</h2><p>Rented machines, standing in for a PC at home with the same card and "
               "processor. The bandwidths are the most the parts allow: the card's own memory (from its memory "
               "clock and bus), the link between card and computer as it was in this machine, and the processor's "
               "memory controller. A rented machine shares its memory with others; at home it depends on the modules "
               "fitted. The disk was measured (4 GiB read in order, past the cache); it matters once a model no longer "
               "fits in RAM.</p><div class=scroll><table><tr><th>Card</th><th>Card memory</th><th>Link to the computer"
               "</th><th>Processor</th><th>RAM</th><th>RAM, at most</th><th>Disk read, measured</th></tr>")
    for box in sorted({r["box"] for r in runs}, key=lambda b: next((r["vram_gb"] or 0, r["card"]) for r in runs if r["box"] == b)):
        b = next(r for r in runs if r["box"] == box)
        h = b["host"] or {}
        vbw = f"{h['vram_bw_gbs']} GB/s" if h.get("vram_bw_gbs") else "–"
        link = f"PCIe {h['pcie']}: {h['pcie_gbs']} GB/s" if h.get("pcie") else "–"
        ram = f"{h['ram_gb']} GB" if h.get("ram_gb") else "–"
        out.append(f"<tr><td>{_e(b['card'])}, {_e(b['vram_gb'])} GB</td><td class=n>{_e(vbw)}</td><td>{_e(link)}</td>"
                   f"<td>{_e(b['cpu'])}</td><td class=n>{_e(ram)}</td><td>{_e(h.get('ram_max') or '–')}</td>"
                   f"<td class=n>{_e(str(h['disk_read_gbs']) + ' GB/s' if isinstance(h.get('disk_read_gbs'), (int, float)) else '–')}</td></tr>")
    out.append("</table></div>")
    return "".join(out)
