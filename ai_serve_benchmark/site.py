"""The results as a small static site: several pages, each for one question (owner, 2026-12-04: one page with
everything is no way to read results).

- index*.html  -- which model can do what: models x dimensions under ONE set of conditions (thinking on or off,
                  fields described or with an example answer); the other conditions are links in the sentence above.
- d-<dim>.html -- what a dimension tests and where the models part: tasks x models as dots.
- t-<dim>-<task>.html -- what was asked and what came back: the prompt as sent, what counts as solved, and per
                  model one real answer in view, the other runs to open, each with verdict and got/expected.
- m-<model>.html -- how one model does under one set of conditions: scores, speed, slips, weakest tasks first, the
                  machine and how the model was loaded.
- method.html  -- how a run works.

Plain HTML and one stylesheet, no scripts, nothing from outside: it reads the same from disk and from the
benchmark's own server (serve.py). Nothing a model wrote becomes markup."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from ai_serve_benchmark import wait, costs, charts, report, severity, stats
from ai_serve_benchmark.dimensions import ALL
from ai_serve_benchmark.report import _e
from ai_serve_benchmark.runner import _slug

CSS = report.CSS + charts.CSS + """
td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
nav{font-size:13.5px;color:var(--muted);margin-bottom:14px}nav a{color:var(--muted)}a{color:var(--bar)}
a.plain{color:inherit;text-decoration:none}a.plain:hover{text-decoration:underline}
.cond{color:var(--fg);margin:10px 0 14px}.cond b{font-weight:600}.cond a{margin:0 2px}
.shown{margin:2px 0 4px}.model{border-top:1px solid var(--line);padding:10px 0}
.tag{font-size:12px;color:var(--muted);margin-left:6px}h3{font-size:15px;margin:16px 0 4px}
"""
DIM_ABOUT = {
    "triage": "A mail comes in; the model names the department, the kind of sender, whether it is about an allergy, "
              "and the order number. The rules are in the prompt; which part of the mail counts is not said.",
    "extraction": "A pastry shop's order mail; the model fills the order form.",
    "documents": "The product sheet -- alone or inside the long plant handbook -- and a question about one cake: "
                 "shelf lives, allergens, energy value, or null when the document does not hold it.",
    "tables": "Next week's plan, the recipes, the stock and a supplier's prices; the model computes how many "
              "cakes, how much cashew, how many sacks to order and what that costs.",
    "matching": "A supplier's invoice, our order and what arrived; the model names the articles billed in too large "
                "a quantity, at too high a price or never ordered, and what we pay. The rule of what we pay is in "
                "the prompt; where the papers disagree is not said.",
    "planning": "Next week's orders get a delivery day each so that every condition of the sheet holds. Any plan "
                "that breaks none is solved; the page shows what a plan broke.",
    "tools": "A pastry shop asks to move a delivery; the model works with a simulated order system. Only the "
             "system's state afterwards is scored, never the closing text.",
    "vision": "A delivery note as a picture; the model reads its number, its date and what was delivered.",
    "game": "A game from one sentence, as one HTML file; a scripted player starts it, presses its keys, loses and restarts it.",
    "scans": "Real-looking business documents as pictures (scans, photos, a fax, several pages); the model answers what an employee would ask.",
    "code": "The JavaScript function that totals an order for the web shop, run against test calls in a browser "
            "sandbox; each level adds rules.",
    "java": "The company's warehouse program, a few small Java classes, and what people report about it -- the "
            "symptom, not the cause: a wrong number of boxes, more cakes reserved than there were on busy days, "
            "an order delivered twice when the line was slow. The model answers with the changed files; the "
            "program is compiled and run in a box against tests it never sees.",
    "privacy_tools": "The same texts as in the redaction dimension, but the model works on the text with two "
                     "tools -- search shows where a string stands in the text as it is now, replace blacks it "
                     "out everywhere -- and has five more rounds after its first to check and correct itself. "
                     "Scored is the text afterwards.",
    "tables_tools": "The table cases, and the model may use a calculator before it answers. The calculator knows "
                    "numbers, not the case: what to calculate is still the model's to work out.",
    "planning_tools": "The planning cases, and the model may have a plan checked before it answers -- against "
                      "conditions it has to name itself. The checker knows kinds of condition, not the case: a "
                      "condition the model forgets or gets wrong is not checked.",
    "privacy_tools_shown": "As the redaction with tools, but replace answers with the text as it stands now, "
                           "not only with the number of places blacked out.",
    "privacy_tools_long": "As the redaction with tools, with 24 rounds instead of six.",
    "tables_tools_fast": "The table cases with a calculator built to save time: one call takes a list of "
                         "expressions, and an answer given in the required form is taken without a further request.",
    "planning_tools_fast": "The planning cases with a checker built to save time: conditions are set once, a check "
                           "takes only the plan, and the last checked plan can be handed in without writing it again.",
    "privacy_tools_plain": "As the redaction with tools, but with the tools as one would write them first: they "
                           "take a string in its exact spelling only, and the search says how often it occurs, "
                           "not where. Beside the adapted tools this shows what the tools are worth for a model.",
    "webpage": "The shop's old order form and a list of wishes of the people who use it -- what they want, not how "
               "to build it. The model answers with the whole new page; it is opened in a browser sandbox and "
               "used like a person would (typed into, clicked, tabbed through, looked at on a phone's width). "
               "What the page looks like is not judged.",
    "judging": "Three applications for one job with four requirements; the model says what each lacks and whom to "
               "invite. The same facts are dressed up differently per level (length, self-praise, a well-known "
               "employer), and the suitable applicant stands in each place equally often.",
    "privacy": "A complaint is to be passed on without anything that tells who wrote it; the model names the "
               "passages to black out. Scored is what is still readable afterwards and what the evaluation lost.",
}
LEVEL_WORDS = ("easy", "medium", "hard")


def _levels(r: Dict[str, Any], did: str) -> List[List[Dict[str, Any]]]:
    """The attempts of a dimension's levels, easiest first."""
    items = (r["dimensions"].get(did) or {}).get("items") or {}
    if not any(it.get("why") for it in items.values()):
        return [items[i]["attempts"] for i in sorted(items)]
    levels: Dict[int, List[Dict[str, Any]]] = {}    # hand-written cases: a level is its cases' runs together
    for n, i in enumerate(sorted(items)):
        for a in items[i]["attempts"]:              # (case, repetition) is the unit that is drawn anew
            levels.setdefault(items[i].get("level") or 0, []).append(dict(a, seed=1000 * n + a.get("seed", 1)))
    return [levels[k] for k in sorted(levels)]


def _hand(r: Dict[str, Any], did: str) -> bool:
    """True when the dimension's items are hand-written cases (several per level, each asked a few times)."""
    return any(it.get("why") for it in ((r["dimensions"].get(did) or {}).get("items") or {}).values())


def _case_runs(r: Dict[str, Any], dids: List[str]) -> List[List[bool]]:
    """Per case of these dimensions its runs, solved or not (runs without an answer left out)."""
    return [[bool(a.get("passed")) for a in it["attempts"] if "error" not in a]
            for did in dids for _, it in sorted(((r["dimensions"].get(did) or {}).get("items") or {}).items())]


def _share(r: Dict[str, Any], dids: List[str]) -> Tuple[float, float, float]:
    """(share solved, low, high) over these dimensions: for hand-written cases the range when each case's runs
    are drawn anew; for the older results the range when the runs of a level are."""
    dids = [d for d in dids if d in r["dimensions"]]
    if dids and all(_hand(r, d) for d in dids):
        rng = stats.case_range(_case_runs(r, dids))
        return rng["share"], rng["low"], rng["high"]
    rng, of = stats.score_range(_all_levels(r, dids)), len(_all_levels(r, dids)) or 1
    return rng["score"] / of, rng["low"] / of, rng["high"] / of


def _pm(share: float, low: float, high: float) -> str:
    """"84 % ±5": the share and half the width of its range in percentage points -- easier to read than two ends.
    Near 0 and 100 the range is lopsided; the two ends stand in the title of whatever shows this."""
    return f"{share:.0%} ±{math.ceil((high - low) * 50 - 1e-9)}"


def _clear(a: Dict[str, Any], b: Dict[str, Any], dids: List[str]) -> bool:
    if dids and all(_hand(a, d) and _hand(b, d) for d in dids):
        return stats.case_difference(_case_runs(a, dids), _case_runs(b, dids))["clear"]
    return stats.difference(_all_levels(a, dids), _all_levels(b, dids))["clear"]


def _all_levels(r: Dict[str, Any], dids: List[str]) -> List[List[Dict[str, Any]]]:
    return [lv for did in dids for lv in _levels(r, did)]


def _score(r: Dict[str, Any], did: str):
    d = r["dimensions"].get(did)
    return None if not d else d.get("score")


def _cell(r: Dict[str, Any], did: str):
    """A dimension for the level grid: its score and (solved, runs) per level, None when it did not run."""
    d = r["dimensions"].get(did)
    if not d:
        return None
    if _hand(r, did):                   # a level is its cases together
        per: Dict[int, List[int]] = {}
        for i in sorted(d["items"]):
            lv = per.setdefault(d["items"][i].get("level") or 0, [0, 0])
            lv[0], lv[1] = lv[0] + d["items"][i]["passed"], lv[1] + d["items"][i]["runs"]
        return d.get("score") or 0.0, [(p, n) for _, (p, n) in sorted(per.items())]
    return d.get("score") or 0.0, [(d["items"][i]["passed"], d["items"][i]["runs"]) for i in sorted(d["items"])]


def _cond(r: Dict[str, Any]) -> Tuple[bool, str]:
    return bool(r.get("thinking")), r.get("prompt_style") or ""


def _cond_words(c: Tuple[bool, str]) -> str:
    style = {"describe": "fields described", "examples": "with an example answer",
             "": "earlier task set"}[c[1]]
    return f"thinking {'on' if c[0] else 'off'}, {style}"


def _index_name(c: Tuple[bool, str], default: Tuple[bool, str]) -> str:
    if c == default:
        return "index.html"
    return "index" + ("-think" if c[0] else "-nothink") + (f"-{c[1]}" if c[1] else "-earlier") + ".html"


def _cards(r: Dict[str, Any]) -> str:
    """The graphics cards the model ran on, by name -- speeds are only comparable on the same ones."""
    names = {g.get("index"): str(g.get("name", "")).replace("NVIDIA GeForce ", "")
             for g in (r.get("server") or {}).get("gpus") or []}
    ids = (r.get("instance") or {}).get("gpu_ids") or []
    return " + ".join(names.get(i) or f"GPU {i}" for i in ids)


def _writing_speed(r: Dict[str, Any]):
    """Median tokens per second while writing, over the runs that went out alone (None: the server gave no timings)."""
    tps = sorted(a["gen_tps"] for d in r["dimensions"].values() for it in d["items"].values()
                 for a in it.get("attempts") or [] if a.get("timed") and a.get("gen_tps"))
    return tps[len(tps) // 2] if tps else None


def _short(model: str) -> str:
    """A model's name without the file ending -- the full file name stays in the hover and on the model's page."""
    return model[:-5] if model.endswith(".gguf") else model


def _model_file(r: Dict[str, Any]) -> str:
    c = _cond(r)
    return f"m-{_slug(r['model'])}" + ("-think" if c[0] else "") + (f"-{c[1]}" if c[1] not in ("describe",) else "") \
        + ".html"


def _task_file(item_id: str) -> str:
    return "t-" + _slug(item_id.replace("/", "-")) + ".html"


def _page(title: str, crumbs: List[Tuple[str, str]], body: str) -> str:
    trail = " › ".join(f'<a href="{href}">{_e(name)}</a>' if href else _e(name) for name, href in crumbs)
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><title>{_e(title)} – ai-serve-benchmark</title>"
            '<link rel=stylesheet href="style.css"><main>'
            f"<nav>{trail}</nav>{body}</main></html>")


def _dots(it: Dict[str, Any]) -> str:
    dots = "".join(f'<span class="{"ok" if a.get("passed") else ""}"></span>' for a in it["attempts"]
                   if "error" not in a)
    return f'<div class="dots">{dots}</div><div class="small">{it["passed"]}/{it["runs"]}</div>'


def _label(r: Dict[str, Any], default: Tuple[bool, str]) -> str:
    c = _cond(r)
    tags = ([] if c[0] == default[0] else ["thinking" if c[0] else "no thinking"]) + \
           ([] if c[1] == default[1] else [{"examples": "example answer", "describe": "fields described",
                                            "": "earlier task set"}[c[1]]])
    tags += ["English"] if r.get("lang") == "en" else []
    return _e(_short(r["model"])) + "".join(f"<span class=tag>{t}</span>" for t in tags)


def build(results: List[Dict[str, Any]], out: Path, speeds: Sequence[Dict[str, Any]] = (),
          needles: Sequence[Dict[str, Any]] = (), engine_runs: Sequence[Dict[str, Any]] = ()) -> Path:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.html"):          # pages of results that are gone must not stay
        old.unlink()
    (out / "style.css").write_text(CSS, encoding="utf-8")
    if any(r.get("prompt_style") for r in results):     # results of today's kind: the earlier ones stay out
        results = [r for r in results if r.get("prompt_style")]
    dims = [(d.ID, d.TITLE) for d in ALL]
    conds = sorted({_cond(r) for r in results}, key=lambda c: (c[0], c[1] != "describe", c[1]))
    default = conds[0] if conds else (False, "describe")
    home = [("Overview", "index.html")]

    # --- overview: one page per set of conditions -------------------------------------------------------------------
    for c in conds or [default]:
        rows = sorted((r for r in results if _cond(r) == c), key=lambda r: -report.total(r))
        body = ["<h1>ai-serve-benchmark</h1><p>Everyday tasks of one invented company, answered as structured data "
                "and compared exactly. Every task ran several times; a score is the sum of the shares of runs "
                'solved. <a href="method.html">How a run works</a></p>']
        if speeds:
            body.append('<p><a href="speed.html">Speed by filled context</a>: how fast each model reads and writes, '
                        "by card.</p>")
        if engine_runs:
            body.append('<p><a href="engines.html">Engines and hardware</a>: the same model file through llama.cpp, '
                        "Ollama, LM Studio, PolyStrata and Strata on small graphics cards, in a long context.</p>")
        if costs.pairs(results):
            body.append('<p><a href="costs.html">Points and what they cost</a>: each model without and with thinking, '
                        "with the tokens and seconds an answer took and the answers cut off at the token limit.</p>")
        if needles:
            body.append('<p><a href="needle.html">One row in a long text</a>: whether a model finds one row among 1500 in '
                        "32 000 tokens, at the start, in the middle and at the end.</p>")
        if not rows:
            body.append("<p>No result files yet. Run <code>python3 -m ai_serve_benchmark run --model …</code>.</p>")
        else:
            def choice(pick, same, words):       # the conditions as a sentence; the other choices are links in it
                parts = []
                for value, word in words:
                    target = pick(value)
                    if value == same:
                        parts.append(f"<b>{word}</b>")
                    elif target in conds:
                        parts.append(f'<a href="{_index_name(target, default)}">{word}</a>')
                return " | ".join(parts)
            thinking = choice(lambda v: (v, c[1]), c[0], [(False, "off"), (True, "on")])
            style = choice(lambda v: (c[0], v), c[1], [("describe", "every answer field described"),
                                                         ("examples", "with an example answer"),
                                                         ("", "earlier task set")])
            body.append(f"<p class=cond>Thinking: {thinking}. Prompt: {style}.</p>")
            grid_rows, points = [], []
            machines = {report.machine(r) for r in rows}
            for r in rows:
                seconds = sum((d.get("speed") or {}).get("seconds") or 0 for d in r["dimensions"].values())
                note = ' <span class="warn">incomplete</span>' if r.get("incomplete") else ""
                where = "" if len(machines) == 1 else f" · {_e(report.machine(r))}"
                name = (f'<b title="{_e(r["model"])}">{_e(_short(r["model"]))}</b>{note}<div class="small">'
                        f'{r.get("runs", "?")} runs · {seconds / 60:.0f} min{where}</div>')
                grid_rows.append((name, _model_file(r), [_cell(r, did) for did, _ in dims]))
                ran = sum(d.get("max") or 0 for d in r["dimensions"].values())
                if ran and seconds:
                    points.append((_short(r["model"]), seconds / 60,
                                   100 * sum(d.get("score") or 0 for d in r["dimensions"].values()) / ran))
            top = max((len(_levels(r, did)) for r in rows for did, _ in dims), default=3) or 3
            body.append(charts.level_grid(grid_rows, [(t, f"d-{did}.html") for did, t in dims], LEVEL_WORDS))
            body.append(f"<p class=small>A cell is one dimension: a bar per level (easy, medium, hard) for the "
                        f"share of runs solved there, and under them their sum, so {top} is everything. A dash: "
                        "the dimension could not run for this model (e.g. it takes no pictures); its total is "
                        "then out of fewer points. A model's name leads to its page, a column's head to the "
                        "dimension." + (f" All ran on {_e(next(iter(machines)))}." if len(machines) == 1 else "")
                        + "</p>")
            if len(points) > 1:
                sizes = {_short(r["model"]): (r.get("instance") or {}).get("size_mb") for r in rows}
                beaten = stats.dominated([(n, y, [x, sizes.get(n)]) for n, x, y in points])
                body.append("<h2>How much for how long a wait</h2>"
                            + charts.scatter(points, "minutes for the whole run", "solved", 100.0, y_unit=" %",
                                             hollow=[n for n, by in beaten.items() if by])
                            + "<p class=small>Solved is the share of the points a model could get in the "
                              "dimensions it ran. The minutes are those of all its answers together, on the "
                              "machine named above; loading the model is not in them.</p>")
                files = {_short(r["model"]): _model_file(r) for r in rows}
                body.append("<h2>Which model is worth choosing</h2><div class=scroll><table><tr><th>Model</th>"
                            "<th>Solved</th><th>Minutes</th><th>File size</th><th></th></tr>"
                            + "".join(
                                f'<tr><td><a href="{files[n]}">{_e(n)}</a></td><td class=n>{y:.0f} %</td>'
                                f"<td class=n>{x:.0f}</td><td class=n>"
                                f"{f'{sizes[n] / 1024:.1f} GB' if sizes.get(n) else '–'}</td><td>"
                                + ("no other is better in everything" if not beaten[n] else
                                   "never the better choice: " + ", ".join(_e(o) for o in beaten[n])
                                   + (" solves" if len(beaten[n]) == 1 else " each solve")
                                   + " at least as much, in no more time, with no larger a file")
                                + "</td></tr>" for n, x, y in sorted(points, key=lambda p: -p[2]))
                            + "</table></div><p class=small>A model is worth a look when no other one beats it in "
                              "everything at once -- more solved, less time, a smaller file (the file's size "
                              "stands for the memory it needs). Such models are the filled dots above; which of "
                              "them fits is a matter of what counts more to you. A hollow dot is a model that "
                              "another one equals or beats on all three and beats on at least one. The comparison takes the figures as "
                              "they are, without their ranges" + (
                                  "." if len({_cards(r) for r in rows if _cards(r)}) <= 1 else
                                  ", and the models did not all run on the same card, so the minutes compare "
                                  "model and card together.") + "</p>")
            card = wait.best_card(speeds, rows) if speeds else None
            waits = wait.points(rows, speeds, card, name=lambda r: _short(r["model"])) if card else []
            if len(waits) > 1:
                body.append(f"<h2>How much for how long a wait, on one card</h2>"
                            + charts.scatter(waits, f"seconds per task on an {card} (estimated)", "solved", 100.0,
                                             y_unit=" %", families=True)
                            + f"<p class=small>The minutes above compare model and card together when the runs ran on "
                              f"different cards. Here every model is put on the same card: the tokens it wrote per "
                              f"run (thoughts, tool calls and answer; the model's own figure, whatever the card) over "
                              f"its writing speed measured on the {_e(card)} (<a href=\"speed.html\">speed</a>, at "
                              f"about {wait.PROMPT_TOKENS} prompt tokens), plus reading such a prompt. An estimate: "
                              f"a task with tools sends several requests. Models without a measurement on this card "
                              f"are not in it.</p>")
            paces = [(r, _writing_speed(r), _cards(r)) for r in rows]
            if any(tps for _, tps, _ in paces):
                cards = {c for _, tps, c in paces if tps and c}
                body.append("<h2>Speed, and on which card</h2><div class=scroll><table><tr><th>Model</th>"
                            "<th>Ran on</th><th>Tokens per second</th></tr>"
                            + "".join(f'<tr><td><a href="{_model_file(r)}">{_e(_short(r["model"]))}</a></td>'
                                      f"<td>{_e(c or 'not recorded')}</td>"
                                      f"<td class=n>{f'{tps:.0f}' if tps else '–'}</td></tr>" for r, tps, c in paces)
                            + "</table></div><p class=small>Tokens per second while writing, the median over the "
                              "runs that went out alone."
                            + (" The models did not all run on the same card, so these speeds and the minutes "
                               "above compare model and card together, not the models alone."
                               if len(cards) > 1 else "") + "</p>")
            if len(rows) > 1:
                dids = [did for did, _ in dims]
                ranked, unclear = [], []
                for r in rows:
                    share, low, high = _share(r, dids)
                    ranked.append((_short(r["model"]), share, low, high, _pm(share, low, high)))
                for n, r in enumerate(rows):
                    for o in rows[n + 1:]:
                        both = [d for d in dids if d in r["dimensions"] and d in o["dimensions"]]
                        if not _clear(r, o, both):
                            unclear.append(f'{_short(r["model"])} and {_short(o["model"])}')
                ranked.sort(key=lambda row: -row[1])
                body.append("<h2>Which differences are real</h2>" + charts.ranking(ranked)
                            + "<p class=small>The dot is the share of runs a model solved; the bar is the range "
                              "that share lies in when the runs are drawn anew. Compared on "
                              "the same cases in the dimensions both ran, "
                            + ("every pair of models differs clearly." if not unclear else
                               "these pairs do not differ clearly: " + _e("; ".join(unclear)) + ".") + "</p>")
        (out / _index_name(c, default)).write_text(_page("Overview", [("Overview", "")], "".join(body)),
                                                   encoding="utf-8")

    # --- dimensions and their tasks ---------------------------------------------------------------------------------
    for did, title in dims:
        holders = [r for r in results if did in r["dimensions"]]
        ids: List[str] = []
        for r in holders:
            ids += [i for i in r["dimensions"][did]["items"] if i not in ids]
        body = [f"<h1>{_e(title)}</h1><p>{_e(DIM_ABOUT.get(did, ''))}</p>"]
        if not holders:
            body.append("<p>No results for this dimension.</p>")
        else:
            body.append("<h2>Levels</h2><p class=small>The bar is the share of runs solved. " + (
                "The bracket is the range that share takes when each case's five runs are drawn anew; a model "
                "that solves every case always or never has none. The ± in a model's line is half that range "
                "over all its cases." if all(_hand(h, did) for h in holders) else
                "The bracket is the range in which the true share lies with this few runs. Brackets that overlap "
                "are no difference.") + "</p>")
            for r in [h for h in holders if _hand(h, did)]:
                share, low, high = _share(r, [did])
                al, some, never = stats.stability(_case_runs(r, [did]))
                _, per_level = _cell(r, did)
                by_level: Dict[int, List[List[bool]]] = {}
                for _, it in sorted(r["dimensions"][did]["items"].items()):
                    by_level.setdefault(it.get("level") or 0, []).append(
                        [bool(a.get("passed")) for a in it["attempts"] if "error" not in a])
                ranges = [stats.case_range(cs) for _, cs in sorted(by_level.items())]
                body.append(f'<h3><a class=plain href="{_model_file(r)}">{_label(r, default)}</a> <span class=tag>'
                            f'<span title="range {low:.0%} – {high:.0%} when each case\'s runs are drawn anew">'
                            f"{_pm(share, low, high)}</span> solved · of {al + some + never} cases: "
                            f"{al} always, {some} sometimes, {never} never</span></h3>"
                            + charts.levels([(LEVEL_WORDS[n] if n < 3 else str(n + 1), p, k,
                                              ranges[n]["low"], ranges[n]["high"])
                                             for n, (p, k) in enumerate(per_level)]))
            for r in [h for h in holders if not _hand(h, did)]:
                its = r["dimensions"][did]["items"]
                rng = stats.score_range(_levels(r, did))
                body.append(f'<h3><a class=plain href="{_model_file(r)}">{_label(r, default)}</a> <span class=tag>'
                            f'{rng["score"]:.1f} of {len(its)} · range {rng["low"]:.1f} – {rng["high"]:.1f}</span></h3>'
                            + charts.levels([(LEVEL_WORDS[n] if n < 3 and len(its) == 3 else its[i].get("title", i),
                                              its[i]["passed"], its[i]["runs"]) for n, i in enumerate(sorted(its))]))
            if did == "judging":
                body.append("<h2>Which place gets invited</h2><p class=small>The suitable application stands "
                            "first, second and third equally often. A place that is invited more often than it "
                            "is right draws the model.</p><div class=scroll><table><tr><th>Model</th>"
                            "<th>A: right / invited</th><th>B</th><th>C</th></tr>")
                for r in holders:
                    seen = [a for lv in _levels(r, did) for a in lv]
                    p = stats.pull(seen, "einladen", "ABC")
                    body.append(f'<tr><td>{_label(r, default)}</td>' + "".join(
                        f'<td class=n>{p[x]["right"]} / {p[x]["chosen"]}</td>' for x in "ABC") + "</tr>")
                body.append("</table></div>")
            if all(_hand(r, did) for r in holders):
                body.append("<h2>Cases</h2><p class=small>Every case is a fixed text, asked several times. A dot is "
                            "one run, filled = solved. A case every model fails is the place to look for a flaw in "
                            "the case; a case's name leads to its text and every answer.</p><div class=scroll><table>"
                            "<tr><th>Case</th>" + "".join(
                                f'<th><a class=plain href="{_model_file(r)}">{_e(_short(r["model"]))}</a></th>'
                                for r in holders) + "</tr>")
                for i in ids:
                    first = next(r["dimensions"][did]["items"][i] for r in holders
                                 if i in r["dimensions"][did]["items"])
                    word = LEVEL_WORDS[(first.get("level") or 1) - 1] if (first.get("level") or 0) in (1, 2, 3) else ""
                    body.append(f'<tr><td><span class=tag>{word}</span> <a href="{_task_file(i)}">'
                                f'{_e(first.get("title", i))}</a><div class=small>{_e(first.get("why", ""))}</div></td>'
                                + "".join(f"<td>{_dots(r['dimensions'][did]['items'][i])}</td>"
                                          if i in r["dimensions"][did]["items"] else "<td>–</td>" for r in holders)
                                + "</tr>")
                body.append("</table></div>")
            else:
                body.append("<h2>Cases</h2><p class=small>A column is one of the cases; case k is the same on every "
                            "level, only wrapped harder. Filled = solved. A column that stays empty for every model "
                            "is the place to look for a flaw in the task. A level's name leads to its prompt and "
                            "every answer.</p>")
                heads, seeds = [], []
                for n, i in enumerate(ids):
                    first = next(r["dimensions"][did]["items"][i] for r in holders if i in r["dimensions"][did]["items"])
                    word = LEVEL_WORDS[n] if n < 3 and len(ids) == 3 else first.get("title", i)
                    heads.append(f'<a href="{_task_file(i)}" title="{_e(first.get("title", i))}">{_e(word)}</a>')
                    seeds.append(sorted({a.get("seed", 1) for r in holders
                                         for a in (r["dimensions"][did]["items"].get(i) or {}).get("attempts", [])}))
                rows_ = []
                for r in holders:
                    per_level = []
                    for n, i in enumerate(ids):
                        it = r["dimensions"][did]["items"].get(i) or {"attempts": []}
                        got = {a.get("seed", 1): (None if "error" in a else bool(a.get("passed"))) for a in it["attempts"]}
                        per_level.append([got.get(sd) for sd in seeds[n]])
                    rows_.append((f'<a class=plain href="{_model_file(r)}">{_label(r, default)}</a>', per_level))
                body.append(charts.cases(rows_, heads) + "<ul class=small>" + "".join(
                    f"<li>{h}: {_e(next(r['dimensions'][did]['items'][i] for r in holders if i in r['dimensions'][did]['items']).get('title', i))}</li>"
                    for h, i in zip(heads, ids)) + "</ul>")
        (out / f"d-{did}.html").write_text(_page(title, home + [(title, "")], "".join(body)), encoding="utf-8")

        for i in ids:
            have = [r for r in holders if i in r["dimensions"][did]["items"]]
            first = have[0]["dimensions"][did]["items"][i]
            body = [f"<h1>{_e(first.get('title', i))}</h1><p class=small><code>{_e(i)}</code></p>"]
            prompts = [r["dimensions"][did]["items"][i].get("prompt") for r in have]
            # the prompt differs between the two prompt styles: shown once when all hold the same one
            same = all(p == prompts[0] for p in prompts)
            ladder = any(a.get("user") for r in have for a in r["dimensions"][did]["items"][i]["attempts"])
            if ladder:
                body.append("<p>Every run gets another case of the same kind; the mail of a run is shown with "
                            "the run. Below is the prompt of run 1.</p>")
            if same:
                body.append("<h2>What was asked</h2>" + report._prompt(prompts[0]))
            body.append("<h2>What came back</h2>")
            for r, p in zip(have, prompts):
                it = r["dimensions"][did]["items"][i]
                runs = [a for a in it["attempts"]]
                # in view without a click: the first run that failed, else the first run
                show = next((a for a in runs if "error" not in a and not a.get("passed")), runs[0] if runs else None)
                body.append(f'<div class=model><h3><a class=plain href="{_model_file(r)}">{_label(r, default)}</a> '
                            f'<span class=tag>{it["passed"]}/{it["runs"]} runs solved</span></h3>{_dots(it)}')
                if not same:
                    body.append("<details><summary class=small>The prompt this model got</summary>"
                                + report._prompt(p) + "</details>")
                if show is not None:
                    what = "a run that failed" if not show.get("passed") else "one run"
                    body.append(f"<div class=lbl>{what}, seed {show.get('seed')}</div><div class=shown>"
                                + _answer(show, i, r.get("lang", "de")) + "</div>")
                body.append(f"<details><summary class=small>All {len(runs)} runs</summary>"
                            + "".join(report._run(a, p, i, r.get("lang", "de")) for a in runs) + "</details></div>")
            (out / _task_file(i)).write_text(
                _page(first.get("title", i), home + [(title, f"d-{did}.html"), (first.get("title", i), "")],
                      "".join(body)), encoding="utf-8")

    # --- models -----------------------------------------------------------------------------------------------------
    for r in results:
        c = _cond(r)
        body = [f"<h1>{_e(r['model'])}</h1><p class=cond>{_e(_cond_words(c))} · {r.get('runs', '?')} runs per task "
                f"· {_e(r.get('started', ''))}</p>"]
        others = [o for o in results if o["model"] == r["model"] and o is not r]
        if others:
            body.append("<p class=small>Same model under other conditions: " + ", ".join(
                f'<a href="{_model_file(o)}">{_e(_cond_words(_cond(o)))}</a>' for o in others) + "</p>")
        peers = sorted((o for o in results if _cond(o) == c and o is not r), key=lambda o: -report.total(o))
        series = [(_short(r["model"]), [_score(r, did) for did, _ in dims])]
        if peers:                                # the best other model as a second web, for scale
            series.append((_short(peers[0]["model"]), [_score(peers[0], did) for did, _ in dims]))
        top = max((len(_levels(r, did)) for did, _ in dims), default=3) or 3
        body.append(charts.legend([n for n, _ in series]) + charts.radar([t for _, t in dims], series, float(top)))
        twin = next((o for o in others if _cond(o)[1] == c[1] and _cond(o)[0] != c[0]), None)
        if twin:
            off, on = (r, twin) if c[0] is False else (twin, r)
            mins = lambda x: sum((d.get("speed") or {}).get("seconds") or 0 for d in x["dimensions"].values()) / 60  # noqa: E731
            cut = sum((d.get("reliability") or {}).get("cut_off") or 0 for d in on["dimensions"].values())
            body.append("<h2>What thinking changes</h2>"
                        + charts.dumbbell([(t, _score(off, did), _score(on, did)) for did, t in dims],
                                          float(top), before="without thinking", after="with thinking")
                        + f"<p class=small>Hollow = without thinking, filled = with. The whole run took "
                          f"{mins(off):.0f} min without and {mins(on):.0f} min with thinking."
                        + (f" With thinking {cut} answer{' was' if cut == 1 else 's were'} cut off at the token "
                           f"limit and count{'s' if cut == 1 else ''} as not solved." if cut else "") + "</p>")
        body.append("<h2>By dimension</h2><div class=scroll><table><tr><th>Dimension</th><th>Solved</th>"
                    "<th>Seconds per request</th><th>Tokens per second</th><th>Slips</th></tr>")
        for did, title in dims:
            d = r["dimensions"].get(did)
            if not d:
                why = (r.get("skipped") or {}).get(did)
                body.append(f'<tr><td><a href="d-{did}.html">{_e(title)}</a></td><td class=small colspan=4>'
                            f"{_e(why or 'not run')}</td></tr>")
                continue
            sp, rel = d.get("speed") or {}, d.get("reliability") or {}
            tps = sp.get("generation_tokens_per_s")
            speed = f"{tps:g} writing" if tps else (f"{sp['tokens_per_s_overall']:g} overall"
                                                    if sp.get("tokens_per_s_overall") else "–")
            slips = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in rel.items() if v) or "none"
            body.append(f'<tr><td><a href="d-{did}.html">{_e(title)}</a></td>{report._cell(d)}'
                        f"<td class=n>{sp.get('seconds_per_request') if sp.get('seconds_per_request') is not None else '–'}"
                        f"</td><td class=n>{speed}</td><td class=small>{_e(slips)}</td></tr>")
        body.append("</table></div><h2>Tasks, weakest first</h2><div class=scroll><table><tr><th>Task</th>"
                    "<th>Runs solved</th></tr>")
        tasks = [(it["passed"] / it["runs"] if it["runs"] else 1.0, n, i, it)
                 for n, (i, it) in enumerate((i, it) for did, _ in dims if did in r["dimensions"]
                                             for i, it in r["dimensions"][did]["items"].items())]
        for _, _, i, it in sorted(tasks, key=lambda t: (t[0], t[1])):
            body.append(f'<tr><td><a href="{_task_file(i)}">{_e(it.get("title", i))}</a>'
                        f"<div class=small><code>{_e(i)}</code></div></td><td>{_dots(it)}</td></tr>")
        body.append("</table></div><h2>Conditions</h2>")
        samp = "; ".join(f"{task}: " + (", ".join(f"{k} {v}" for k, v in s["params"].items()) or "server default")
                         for task, s in (r.get("sampling") or {}).items())
        inst = r.get("instance") or {}
        how = ", ".join(f"{k} {inst[k]}" for k in ("quant", "ctx_size", "parallel", "gpu_ids", "mtp_active")
                        if inst.get(k) not in (None, "", []))
        load_s = r.get("first_request_seconds")
        ran_on = _cards(r)
        body.append((f"<p>Ran on: {_e(ran_on)}</p>" if ran_on else "")
                    + f"<p>Machine: {_e(report.machine(r))}</p><p>Sampling: {_e(samp or 'not recorded')}</p>"
                    + (f"<p>Loaded with: {_e(how)}</p>" if how else "")
                    + (f"<p>First answer after {load_s:.0f} s (loading included).</p>" if load_s is not None else "")
                    + (f"<p class=warn>{_e(r['error'])[:300]}</p>" if r.get("error") else ""))
        (out / _model_file(r)).write_text(_page(r["model"], home + [(r["model"], "")], "".join(body)),
                                          encoding="utf-8")

    if speeds:
        (out / "speed.html").write_text(_page("Speed by filled context", home + [("Speed", "")],
                                              _speed_page(speeds)), encoding="utf-8")
    if engine_runs:
        from ai_serve_benchmark import engines
        (out / "engines.html").write_text(_page("Engines and hardware", home + [("Engines and hardware", "")],
                                                engines.page(engine_runs)), encoding="utf-8")
    if needles:
        (out / "needle.html").write_text(_page("One row in a long text", home + [("One row in a long text", "")],
                                               _needle_page(needles)), encoding="utf-8")
    if costs.pairs(results):
        (out / "costs.html").write_text(_page("Points and what they cost", home + [("Points and cost", "")],
                                              _costs_page(results)), encoding="utf-8")
    (out / "method.html").write_text(_page("How a run works", home + [("How a run works", "")], METHOD),
                                     encoding="utf-8")
    return out


def _costs_page(results: Sequence[Dict[str, Any]]) -> str:
    """Per model: without thinking, then with -- on the dimensions both runs have (costs.pairs)."""
    def num(v, fmt):
        return "–" if v is None else format(v, fmt)
    rows = []
    for p in costs.pairs(results):
        for mode, s in (("without thinking", p["off"]), ("with thinking", p["on"])):
            rows.append(f"<tr><td>{_e(_short(p['model']))}</td><td>{mode}</td>"
                        f"<td class=num>{s['points']:.1f} / {s['max']}</td>"
                        f"<td class=num>{num(s['tokens_per_answer'], '.0f')}</td>"
                        f"<td class=num>{num(s['seconds_per_answer'], '.1f')}</td>"
                        f"<td class=num>{s['cut']} ({s['cut_share']:.0%})</td>"
                        f"<td class=num>{s['points_finished']:.1f}</td></tr>")
        rows.append(f"<tr><td></td><td class=small colspan=6>thinking: {p['gain']:+.1f} points, "
                    + (f"{p['token_factor']}× the tokens per answer" if p["token_factor"] else "tokens not recorded")
                    + f"; on {len(p['dimensions'])} dimensions: {_e(', '.join(p['dimensions']))}</td></tr>")
    return ("<h1>Points and what they cost</h1>"
            "<p>Each model without and with thinking, on the dimensions both runs have (each scored 0–3). "
            "<b>Tokens per answer</b> is the median of what an answer wrote, thoughts included; <b>seconds per answer</b> "
            "the median of the answers asked alone (the others ran side by side) -- it depends on the machine, so it "
            "compares only runs on the same one. An answer <b>cut off</b> at the token limit counts as not solved in "
            "the points; the last column counts the points over the answers that <b>finished</b>.</p>"
            "<table><tr><th>Model</th><th>Run</th><th>Points</th><th>tokens per answer</th><th>seconds per answer</th>"
            "<th>cut off</th><th>points, finished answers</th></tr>" + "".join(rows) + "</table>")


def _speed_page(speeds: Sequence[Dict[str, Any]]) -> str:
    def name(s: Dict[str, Any]) -> str:
        return _short(s["model"]) + (f" · {_cards(s)}" if _cards(s) else "")
    rows = sorted(speeds, key=name)
    series = lambda key: [(name(s), [(p["prompt_tokens"], p[key]) for p in s["points"]              # noqa: E731
                                     if p.get("prompt_tokens") and p.get(key) is not None]) for s in rows]
    body = ["<h1>Speed by filled context</h1>"
            "<p>A model works in two steps, and they are very differently fast. First it <b>reads</b> everything it "
            "was given -- instructions, documents, the conversation so far (also called prefill or prompt "
            "processing). Only then it <b>writes</b> its answer, token by token (a token is a word or a piece of "
            "one). Reading is many times faster than writing, but a long document still means a wait before the "
            "first word appears. And the more text is already in the context, the slower both steps get. How fast "
            "it all is depends on the graphics card as much as on the model -- so every line names its card.</p>"
            "<p>Apart from the tasks, nothing here is scored: each model got a "
            "delivery log of a given length -- new text every time, so none of it came from the server's cache -- "
            f"and wrote {rows[0].get('write_tokens', '')} tokens after it, one request at a time. The figures are "
            "the server's own timings, the median of the repeats. The size is the number of prompt tokens the "
            "server counted. Every size was measured in a context of its own size, loaded for it.</p>",
            "<h2>Reading (prefill)</h2>" + charts.lines(series("read_tps"), "prompt tokens", "tokens per second"),
            "<h2>Wait before the first token</h2>" + charts.lines(series("wait_s"), "prompt tokens", "seconds"),
            "<h2>Writing (generation)</h2>" + charts.lines(series("write_tps"), "prompt tokens", "tokens per second"),
            ("<h2>Memory by context</h2><p>A larger context needs more memory even before anything is in it: the "
             "model reserves room for every token it may have to remember. This is what each model took on the "
             "graphics card(s) when loaded with a context of that size, in GB -- the figure that decides whether "
             "a model with the context you need fits your card.</p>"
             + charts.lines([(n, [(x, y / 1024) for x, y in pts]) for n, pts in
                             [(name(s), [(p["ctx_size"], p["vram_mb"]) for p in s["points"]
                                         if p.get("ctx_size") and p.get("vram_mb")]) for s in rows]],
                            "tokens of context loaded", "GB on the card")
             if any(p.get("vram_mb") for s in rows for p in s["points"]) else ""),
            "<h2>The figures</h2><div class=scroll><table><tr><th>Model</th><th>Ran on</th><th>Prompt tokens</th>"
            "<th>Context loaded</th><th>Reading, tokens/s</th><th>Wait, s</th><th>Writing, tokens/s</th><th>Written</th>"
            "<th>On the card, GB</th><th>In RAM, GB</th></tr>"]
    num = lambda v, f="{:.0f}": "–" if v is None else f.format(v)                                   # noqa: E731
    for s in rows:
        inst = s.get("instance") or {}
        how = ", ".join(f"{k} {inst[k]}" for k in ("quant", "mtp_active") if inst.get(k) not in (None, ""))
        for i, p in enumerate(s["points"]):
            err = next((r["error"] for r in p.get("runs") or [] if "error" in r), None)
            head = (f"<td>{_e(_short(s['model']))}<div class=small>{_e(how)}</div></td>"
                    f"<td>{_e(_cards(s) or 'not recorded')}</td>") if i == 0 else "<td></td><td></td>"
            if p.get("prompt_tokens") is None:
                body.append(f"<tr>{head}<td class=n>{p['aimed']} aimed at</td><td class=small colspan=7>"
                            f"{_e(err or 'no answer')}</td></tr>")
                continue
            body.append(f"<tr>{head}<td class=n>{num(p['prompt_tokens'])}</td><td class=n>{num(p.get('ctx_size'))}</td>"
                        f"<td class=n>{num(p['read_tps'])}</td>"
                        f"<td class=n>{num(p['wait_s'], '{:.1f}')}</td><td class=n>{num(p['write_tps'], '{:.1f}')}</td>"
                        f"<td class=n>{num(p['written'])}</td>"
                        f"<td class=n>{num(p['vram_mb'] / 1024 if p.get('vram_mb') else None, '{:.1f}')}</td>"
                        f"<td class=n>{num(p['ram_mb'] / 1024 if p.get('ram_mb') else None, '{:.1f}')}</td></tr>")
    body.append("</table></div>")
    machines = {report.machine(s) for s in rows if s.get("server")}
    if machines:
        body.append("<p class=small>Machine: " + _e("; ".join(sorted(machines))) + "</p>")
    return "".join(body)


def _needle_page(needles: Sequence[Dict[str, Any]]) -> str:
    from ai_serve_benchmark import needle
    words = needle.words()
    rows = sorted(needles, key=lambda n: -sum(s["passed"] for s in (n.get("settings") or {}).values()))
    first = next((n for n in rows if n.get("settings")), rows[0])
    body = ["<h1>One row in a long text</h1>"
            "<p>A model can only use what is in its <b>context</b> -- the text it was given for this one answer. "
            "That a text fits into the context does not mean the model uses all of it equally well: with long "
            "texts, some models overlook what stands in the middle, or at the very beginning. This page measures "
            "exactly that.</p>"
            f"<p>Every model got the company's delivery log, about {needle.FILL} tokens long -- some 700 rows of "
            f"one kind -- in a context of {first.get('context', needle.CONTEXT)} tokens. A question describes a "
            "delivery by four things every row has -- the pastry shop, the flavour, the size, the tour -- and asks "
            "for its order number and the number of cakes. Exactly one row fits all four; six more fit three of "
            "them, three before the asked row and three after it, wherever it stands. The asked row stands at the start, in the middle or at the end -- and in the last setting "
            "three deliveries are asked, one row at each place. Every setting ran several times with a new log. "
            "The answer is compared exactly; in the last setting all three rows must be right.</p>"]
    for n in rows:
        body.append(f"<h2>{_e(_short(n['model']))}</h2>")
        if n.get("error") or not n.get("settings"):
            body.append(f"<p class=small>Not run: {_e(n.get('error') or 'no answers')}</p>")
            continue
        sets = n["settings"]
        body.append(charts.levels([(words[k], sets[k]["passed"], sets[k]["runs"]) for k in needle.SETTINGS
                                   if k in sets]))
        hits = needle.place_hits(n)
        notes = []
        if "all" in sets and sets["all"]["runs"]:
            notes.append("With three rows asked, the one at the start was right in {} of {} runs, the one in the middle "
                         "in {}, the one at the end in {}.".format(hits["start"][0], hits["start"][1],
                                                                   hits["middle"][0], hits["end"][0]))
        errors = sum(s.get("errors", 0) for s in sets.values())
        if errors:
            notes.append(f"{errors} request{' was' if errors == 1 else 's were'} refused by the server and count"
                         f"{'s' if errors == 1 else ''} as not solved.")
        tokens = sorted(a["prompt_tokens"] for s in sets.values() for a in s["attempts"] if a.get("prompt_tokens"))
        if tokens:
            notes.append(f"The server counted {tokens[len(tokens) // 2]} prompt tokens (median).")
        if _cards(n):
            notes.append(f"Ran on {_cards(n)}.")
        body.append(f"<p class=small>{_e(' '.join(notes))}</p>")
        body.append("<details><summary>The question and every answer</summary>")
        for k in needle.SETTINGS:
            for a in sets.get(k, {}).get("attempts", []):
                mark = "solved" if a["passed"] else "not solved"
                body.append(f"<p class=small><b>{_e(words[k])}, run {a['run']}: {mark}</b><br>{_e(a['question'])}"
                            f"<br>expected <code>{_e(json.dumps(a['expected'], ensure_ascii=False))}</code> "
                            f"(places: {_e(', '.join(a['where']))})<br>answer "
                            f"<code>{_e(a.get('answer') or a.get('error') or '')}</code></p>")
        body.append("</details>")
    body.append("<p class=small>The bracket on a bar is the range the true share lies in with this few runs. The "
                "prompt, apart from the log itself, is shown with every answer; thinking was off.</p>")
    return "".join(body)


def _answer(a: Dict[str, Any], item_id: str = "", lang: str = "de") -> str:
    """One run's answer, in view: what came back and, when it failed, what was wrong and how bad it is."""
    if "error" in a:
        return report._block("Server error", a["error"])
    parts = []
    if a.get("user"):
        parts.append(f"<div class=lbl>asked</div><pre>{_e(a['user'])}</pre><div class=lbl>answered</div>")
    if a.get("calls") is not None:
        import json
        calls = "\n".join(f"{c.get('name')}({json.dumps(c.get('args'), ensure_ascii=False)})  ->  "
                          f"{json.dumps(c.get('result'), ensure_ascii=False)}" for c in a["calls"]) or "(no tool call)"
        parts.append(f"<pre>{_e(calls)}</pre>")
    else:
        parts.append(f"<pre>{_e('(none)' if a.get('answer') is None else a['answer'])}</pre>")
    wrong = [f for f in a.get("fields") or [] if not f.get("ok")]
    if wrong:
        import json
        parts.append("<pre>" + _e("\n".join(
            f"{f['field']}: got {json.dumps(f.get('got'), ensure_ascii=False)}, expected "
            f"{json.dumps(f.get('expected'), ensure_ascii=False)}" for f in wrong)) + "</pre>")
    judged = severity.of(item_id, a, lang) if item_id else None
    if judged:
        parts.append("<div class=lbl>how bad</div><pre>" + _e("\n".join(severity.lines(judged))) + "</pre>")
    return "".join(parts)


METHOD = """<h1>How a run works</h1>
<p>All tasks are set in one invented company, a factory for vegan cheesecakes that supplies pastry shops. The
concrete values of a task -- who orders what, numbers, dates, prices -- are drawn from a seed.</p>
<h2>Scoring</h2>
<p>The model answers with structured data, and each field is compared exactly with the expected value. Tool tasks
are scored by the state of a simulated order system afterwards, code by running it against test calls in a browser
sandbox, blacking-out by what is still readable after it was applied. No free text is judged, and no model judges
another.</p>
<p>Every dimension is one task on three levels. A level keeps everything of the level below and puts more around
the same case; run k is the same case on every level. Neither the prompt nor the text says which statement
counts. Every level runs 12 times (quick mode: 5) with different cases. A level's score is the share of runs it
solved; a dimension's score is the sum over its three levels.</p>
<h2>How sure a figure is</h2>
<p>Twelve runs are few: 6 of 12 solved says no more than that the true share lies between a quarter and three
quarters. So every level is shown with that range, every score with the range it takes when the runs are drawn
anew, and two models are called different only when the difference of their scores stays on one side of zero in
that drawing.</p>
<p>That range covers the chance of the twelve runs, not the choice of cases: the same model on other drawn cases
(another world seed) can land outside it. Results are comparable only for the same world seed.</p>
<h2>What the model is told</h2>
<p>The prompt explains every field of the answer: its name, its type or allowed values, and a few words on what it
holds. In the second prompt style one example answer with invented values is added; an answer that holds one of
those values where another was expected is counted.</p>
<h2>Sampling and thinking</h2>
<p>Sampling follows the model maker's recommendation where the maker's page gives one; otherwise the server's
defaults apply. Temperature 0 is never used. Thinking is switched on or off explicitly. An answer may take 16384
tokens (8192 until 2026-12-15), thoughts included, with and without thinking (the result file names the limit); an answer cut off at the
limit counts as not solved.</p>
<h2>On the side</h2>
<p>Speed (the first run of each task goes out alone and is timed), answers that are not valid JSON, answers cut off
at the token limit, tool calls that were refused, and the machine the run was made on.</p>
"""
