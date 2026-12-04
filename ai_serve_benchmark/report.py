"""One self-contained HTML page from result files: per model a row with its score in every dimension, how stable the
answers were, speed and the machine; below, every item with the runs it solved. No scripts from elsewhere, no
network -- the file can be opened from disk or sent to someone.

The newest result per (model, thinking mode, machine) is shown."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from ai_serve_benchmark.dimensions import ALL

CSS = """
:root{--bg:#fbfaf7;--fg:#1f1f1c;--muted:#6b6a64;--line:#dcdad2;--bar:#5682b4;--soft:#ecebe5;--warn:#9a5b12}
@media (prefers-color-scheme:dark){:root{--bg:#191917;--fg:#e9e7df;--muted:#a09e95;--line:#34332f;--bar:#7aa3d1;
--soft:#262522;--warn:#d9a35b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:1180px;margin:0 auto;padding:28px 16px 60px}h1{font-size:24px;margin:0 0 4px}
h2{font-size:17px;margin:34px 0 8px}p{margin:6px 0;color:var(--muted)}table{border-collapse:collapse;width:100%}
th,td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-weight:600;font-size:13px;color:var(--muted)}td.n{text-align:right;font-variant-numeric:tabular-nums}
.scroll{overflow-x:auto}.cell{min-width:86px}.track{height:6px;background:var(--soft);border-radius:3px;margin-top:3px}
.fill{height:6px;background:var(--bar);border-radius:3px}.small{font-size:12.5px;color:var(--muted)}
.warn{color:var(--warn)}details{margin:6px 0}summary{cursor:pointer}code{font-size:13px}
.dots{white-space:nowrap}td.n{white-space:nowrap}.dots span{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:2px;background:var(--soft)}
.dots span.ok{background:var(--bar)}
"""


def load(paths: Iterable[Path]) -> List[Dict[str, Any]]:
    """Result files, the newest per (model, thinking, machine)."""
    newest: Dict[Any, Dict[str, Any]] = {}
    for p in sorted(paths):
        try:
            r = json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(r, dict) or "dimensions" not in r or "model" not in r:
            continue
        key = (r["model"], bool(r.get("thinking")), machine(r))
        if key not in newest or r.get("started", "") >= newest[key].get("started", ""):
            newest[key] = r
    return sorted(newest.values(), key=lambda r: -total(r))


def total(r: Dict[str, Any]) -> float:
    return sum(d["score"] / d["max"] for d in r["dimensions"].values() if d.get("max"))


def machine(r: Dict[str, Any]) -> str:
    """A short name for the hardware: the server's GPUs when it said so, else this machine's."""
    hw = r.get("server") or r.get("client") or {}
    gpus = [g.get("name") for g in hw.get("gpus") or [] if g.get("name")]
    ram = hw.get("ram_total_mb")
    parts = [" + ".join(gpus)] if gpus else [(r.get("client") or {}).get("cpu") or "unknown machine"]
    if ram:
        parts.append(f"{round(ram / 1024)} GB RAM")
    return ", ".join(parts)


def _e(x: Any) -> str:
    return html.escape(str(x), quote=True)


def _cell(d: Dict[str, Any]) -> str:
    pct = 100 * d["score"] / d["max"] if d.get("max") else 0
    st = d.get("stability") or {}
    return (f'<td class="cell"><b>{d["score"]:g}</b> <span class="small">/ {d["max"]}</span>'
            f'<div class="track"><div class="fill" style="width:{pct:.0f}%"></div></div>'
            f'<div class="small">{st.get("mixed", 0)} unstable</div></td>')


def render(results: List[Dict[str, Any]]) -> str:
    dims = [(d.ID, d.TITLE) for d in ALL]
    out = ["<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
           f"initial-scale=1'><title>ai-serve-benchmark</title><style>{CSS}</style><main>",
           "<h1>ai-serve-benchmark</h1>",
           "<p>Everyday tasks in one invented company, answered as structured data and compared exactly. Every "
           "item ran several times with different seeds; a score is the sum of the shares of runs solved. "
           "“Unstable” counts the items solved in some runs only.</p>"]
    if not results:
        return "".join(out) + "<p>No result files yet.</p></main></html>"
    out.append('<h2>Overview</h2><div class="scroll"><table><tr><th>Model</th>'
               + "".join(f"<th>{_e(t)}</th>" for _, t in dims) + "<th>Time</th><th>Machine</th></tr>")
    for r in results:
        name = _e(r["model"]) + (' <span class="small">thinking</span>' if r.get("thinking") else "")
        notes = []
        if r.get("incomplete"):
            notes.append("incomplete: some runs got no answer")
        if r.get("error"):
            notes.append(_e(r["error"])[:160])
        row = [f'<td><b>{name}</b><div class="small">{r.get("runs", "?")} runs per item'
               + "".join(f'<div class="warn">{n}</div>' for n in notes) + "</div></td>"]
        seconds = 0.0
        for did, _ in dims:
            d = r["dimensions"].get(did)
            if d:
                row.append(_cell(d))
                seconds += (d.get("speed") or {}).get("seconds") or 0
            else:
                why = (r.get("skipped") or {}).get(did)
                row.append(f'<td class="small">{"–" if not why else _e(why.split(":")[0])}</td>')
        load_s = r.get("first_request_seconds")
        row.append(f'<td class="n">{seconds / 60:.1f} min'
                   + (f'<div class="small">first answer {load_s:.0f} s</div>' if load_s is not None else "") + "</td>")
        row.append(f'<td class="small">{_e(machine(r))}</td>')
        out.append("<tr>" + "".join(row) + "</tr>")
    out.append("</table></div>")

    out.append("<h2>Every item</h2><p>One dot per run; filled = solved.</p>")
    for did, title in dims:
        rows = [r for r in results if did in r["dimensions"]]
        if not rows:
            continue
        ids: List[str] = []
        for r in rows:
            ids += [i for i in r["dimensions"][did]["items"] if i not in ids]
        out.append(f"<details><summary><b>{_e(title)}</b> <span class=small>{len(ids)} items</span></summary>"
                   '<div class="scroll"><table><tr><th>Item</th>'
                   + "".join(f"<th>{_e(r['model'])[:26]}{' (thinking)' if r.get('thinking') else ''}</th>"
                             for r in rows) + "</tr>")
        for i in ids:
            first = next(r["dimensions"][did]["items"][i] for r in rows if i in r["dimensions"][did]["items"])
            cells = [f"<td>{_e(first.get('title', i))}<div class=small><code>{_e(i)}</code></div></td>"]
            for r in rows:
                it = r["dimensions"][did]["items"].get(i)
                if not it:
                    cells.append("<td class=small>–</td>")
                    continue
                dots = "".join(f'<span class="{"ok" if a.get("passed") else ""}"></span>'
                               for a in it["attempts"] if "error" not in a)
                cells.append(f'<td><div class="dots">{dots}</div><div class="small">{it["passed"]}/{it["runs"]}'
                             "</div></td>")
            out.append("<tr>" + "".join(cells) + "</tr>")
        out.append("</table></div></details>")

    out.append("<h2>Speed and what went wrong</h2><div class='scroll'><table><tr><th>Model</th><th>Dimension</th>"
               "<th>Seconds per request</th><th>Tokens per second</th><th>Slips</th></tr>")
    for r in results:
        for did, title in dims:
            d = r["dimensions"].get(did)
            if not d:
                continue
            sp, rel = d.get("speed") or {}, d.get("reliability") or {}
            tps = sp.get("generation_tokens_per_s") or sp.get("tokens_per_s_overall")
            slips = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in rel.items() if v) or "none"
            out.append(f"<tr><td>{_e(r['model'])}{' (thinking)' if r.get('thinking') else ''}</td><td>{_e(title)}</td>"
                       f"<td class=n>{sp.get('seconds_per_request') if sp.get('seconds_per_request') is not None else '–'}</td>"
                       f"<td class=n>{tps if tps else '–'}</td><td class=small>{_e(slips)}</td></tr>")
    out.append("</table></div>")

    out.append("<h2>Conditions</h2>")
    for r in results:
        samp = "; ".join(f"{task}: " + (", ".join(f"{k} {v}" for k, v in s["params"].items()) or "server default")
                         for task, s in (r.get("sampling") or {}).items())
        inst = r.get("instance") or {}
        how = ", ".join(f"{k} {inst[k]}" for k in ("quant", "ctx_size", "parallel", "gpu_ids", "mtp_active")
                        if inst.get(k) not in (None, "", []))
        out.append(f"<p><b>{_e(r['model'])}</b>{' (thinking)' if r.get('thinking') else ''} · {_e(r.get('started', ''))}"
                   f" · sampling {_e(samp)}" + (f" · loaded with {_e(how)}" if how else "") + "</p>")
    return "".join(out) + "</main></html>"


def write(folder: Path, out: Path) -> Path:
    out.write_text(render(load(Path(folder).glob("*.json"))), encoding="utf-8")
    return out
