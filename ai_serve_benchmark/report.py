"""One self-contained HTML page from result files: per model a row with its score in every dimension, how stable the
answers were, speed and the machine; below, every item with the runs it solved -- and, to open, the prompt as it
was sent, every single answer, its verdict and what was expected (owner, 2026-12-04: everything must stay
inspectable). No scripts, no network -- the file can be opened from disk or sent to someone. Nothing a model wrote
becomes markup.

The newest result per (model, thinking mode, machine) is shown."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from ai_serve_benchmark import severity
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
pre{white-space:pre-wrap;word-break:break-word;background:var(--soft);padding:8px 10px;border-radius:6px;
font-size:12.5px;line-height:1.45;max-height:460px;overflow:auto;margin:4px 0 10px}
.item{border-top:1px solid var(--line);padding:4px 0}.item>summary{padding:4px 0}.in{margin:4px 0 12px 18px}
.run>summary{font-size:13.5px}.run.no>summary{color:var(--warn)}.lbl{font-size:12px;color:var(--muted);margin-top:6px}
img.pic{max-width:min(100%,640px);border:1px solid var(--line);border-radius:6px;display:block;margin:6px 0}
.chip{display:inline-block;font-size:12px;color:var(--muted);margin-left:10px}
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
        key = (r["model"], bool(r.get("thinking")), machine(r), r.get("prompt_style"))
        if key not in newest or r.get("started", "") >= newest[key].get("started", ""):
            newest[key] = r
    # results of today's kind first, then the older ones; within each by score
    return sorted(newest.values(), key=lambda r: (not r.get("prompt_style"), -total(r)))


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


def _j(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, indent=1)


def _block(label: str, text: Any, fold: bool = False) -> str:
    body = f"<pre>{_e(text)}</pre>"
    if fold:
        return f"<details><summary class=small>{_e(label)}</summary>{body}</details>"
    return f"<div class=lbl>{_e(label)}</div>{body}"


def _prompt(p: Any) -> str:
    """The item as the model got it, and what counted as solved."""
    if not isinstance(p, dict):
        return "<p class=small>The prompt was not stored in this result file (it was written before prompts were kept).</p>"
    out = [_block("System", p.get("system", ""), fold=True)]
    for im in p.get("images") or []:
        if im.get("mime") in ("image/png", "image/jpeg") and isinstance(im.get("b64"), str):
            out.append(f'<img class=pic alt="the picture sent with the question" src="data:{im["mime"]};base64,'
                       f'{_e(im["b64"])}">')
    out.append(_block("User", p.get("user", "")))
    if p.get("tools"):
        lines = [f"{t['function']['name']}({', '.join(t['function']['parameters'].get('properties', {}))}) -- "
                 f"{t['function'].get('description', '')}" for t in p["tools"]]
        out.append(_block("Tools the model may call", "\n".join(lines), fold=True))
        out.append(_block("Expected state of the order system afterwards", _j(p.get("expected")), fold=True))
        out.append(_block("One way to get there", "\n".join(f"{c['name']}({_j(c['args'])})"
                                                             for c in p.get("reference") or []), fold=True))
    elif p.get("tests"):
        out.append(_block("Test calls and the values they must return",
                          "\n".join(f"{t['call']}  ->  {json.dumps(t['expect'], ensure_ascii=False)}"
                                     for t in p["tests"]), fold=True))
        out.append(_block("A solution that passes", p.get("reference", ""), fold=True))
    else:
        out.append(_block("Answer schema", _j(p.get("schema")), fold=True))
        out.append(_block("Expected answer", _j(p.get("expected")), fold=True))
    return "".join(out)


def _run(a: Dict[str, Any], prompt: Any, item_id: str = "", lang: str = "de") -> str:
    """One run: what came back, how it was scored, and how bad a fault is (severity.py)."""
    if "error" in a:
        verdict = "no answer from the server (not counted)"
    else:
        verdict = "solved" if a.get("passed") else "failed"
    facts = [f"seed {a.get('seed')}", verdict]
    judged = severity.of(item_id, a, lang) if item_id else None
    if judged:
        facts.append(f"{severity.LEVEL_EN[judged['level']]} fault")
    if a.get("seconds") is not None:
        facts.append(f"{a['seconds']:.1f} s")
    if a.get("tokens"):
        facts.append(f"{a['tokens']} tokens")
    if a.get("finish_reason") == "length":
        facts.append("cut off at the token limit")
    if a.get("invalid_json"):
        facts.append("not valid JSON")
    if a.get("bad_calls"):
        facts.append(f"{a['bad_calls']} tool call(s) refused")
    if a.get("loops_stopped"):
        facts.append("stopped after the last allowed request")
    if a.get("copied_example"):
        facts.append("holds a value of the prompt's example: " + ", ".join(a["copied_example"]))
    body = []
    if a.get("user"):               # a ladder: every run has its own case
        body.append(_block("What this run was asked", a["user"]))
    if "error" in a:
        body.append(_block("Server error", a["error"]))
    if a.get("reasoning"):
        body.append(_block("Thinking", a["reasoning"], fold=True))
    if a.get("calls") is not None:
        calls = "\n".join(f"{c.get('name')}({json.dumps(c.get('args'), ensure_ascii=False)})\n   -> "
                          f"{json.dumps(c.get('result'), ensure_ascii=False)}" for c in a["calls"]) or "(no tool call)"
        body.append(_block("Tool calls and what the system answered", calls))
        body.append(_block("Closing text (not scored)", a.get("answer") or "(none)"))
    else:
        answer, code = a.get("answer"), None
        if isinstance(prompt, dict) and prompt.get("tests"):
            from ai_serve_benchmark.dimensions import code as code_dim
            code = code_dim.source(answer)
        body.append(_block("Answer", "(none)" if answer is None else answer))
        if isinstance(code, str) and code != answer:
            body.append(_block("The code that was run", code, fold=True))
        if a.get("gateway_note"):
            body.append(_block("The server's note", a["gateway_note"]))
    tests = a.get("tests")
    if isinstance(tests, list) and isinstance(prompt, dict) and prompt.get("tests"):
        lines = [f"{'ok    ' if ok else 'FAILED'}  {t['call']}  ->  {json.dumps(t['expect'], ensure_ascii=False)}"
                 for ok, t in zip(tests, prompt["tests"])]
        body.append(_block("Test calls", "\n".join(lines) + (f"\nerror: {a['code_error']}" if a.get("code_error")
                                                             else "")))
    elif a.get("code_error"):
        body.append(_block("Error when run", a["code_error"]))
    wrong = [f for f in a.get("fields") or [] if not f.get("ok")]
    if wrong:
        body.append(_block("What was wrong", "\n".join(
            f"{f['field']}: got {json.dumps(f.get('got'), ensure_ascii=False)}, expected "
            f"{json.dumps(f.get('expected'), ensure_ascii=False)}" for f in wrong)))
    if a.get("schema_error"):
        body.append(_block("Does not follow the schema", a["schema_error"]))
    if judged:
        body.append(_block("How bad", "\n".join(severity.lines(judged))))
    ok = a.get("passed") and "error" not in a
    return (f'<details class="run {"ok" if ok else "no"}"><summary>{_e(" · ".join(facts))}</summary>'
            f'<div class=in>{"".join(body)}</div></details>')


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
        name = _e(r["model"]) + (' <span class="small">thinking</span>' if r.get("thinking") else "") + (
            ' <span class="small">with an example answer</span>' if r.get("prompt_style") == "examples" else
            ' <span class="small">earlier task set, fields not explained in the prompt</span>'
            if not r.get("prompt_style") else "")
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

    out.append("<h2>Every item</h2><p>One dot per run; filled = solved. Open an item to read the prompt as it was "
               "sent, and below it every run of every model: the answer, the verdict, and what was expected.</p>")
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
        out.append("</table></div>")
        for i in ids:           # to open: the prompt and every run
            holders = [r for r in rows if i in r["dimensions"][did]["items"]]
            first = holders[0]["dimensions"][did]["items"][i]
            # results of different dates may hold different wordings of an item: each model shows its own prompt
            prompts = [r["dimensions"][did]["items"][i].get("prompt") for r in holders]
            same = all(p == prompts[0] for p in prompts)
            out.append(f"<details class=item><summary>{_e(first.get('title', i))} <code>{_e(i)}</code>"
                       + "".join(f"<span class=chip>{_e(r['model'])[:18]} {r['dimensions'][did]['items'][i]['passed']}"
                                 f"/{r['dimensions'][did]['items'][i]['runs']}</span>" for r in holders)
                       + "</summary><div class=in>")
            if same:
                out.append(_prompt(prompts[0]))
            for r, p in zip(holders, prompts):
                it = r["dimensions"][did]["items"][i]
                out.append(f"<details><summary><b>{_e(r['model'])}</b>{' (thinking)' if r.get('thinking') else ''}"
                           f"{' (English)' if r.get('lang') == 'en' else ''} "
                           f"<span class=small>{it['passed']}/{it['runs']} runs solved</span></summary>"
                           "<div class=in>" + ("" if same else _prompt(p))
                           + "".join(_run(a, p, i, r.get("lang", "de")) for a in it["attempts"]) + "</div></details>")
            out.append("</div></details>")
        out.append("</details>")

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
