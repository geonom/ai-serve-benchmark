"""python -m ai_serve_benchmark run --model <id> [--model <id> ...] [--quick] [--thinking off|on|both]
python -m ai_serve_benchmark show <result.json> [--recheck] [--answers <item id>]
python -m ai_serve_benchmark report [<folder>] [--out page.html]            everything in one file, and overview.html beside it
python -m ai_serve_benchmark site [<folder>]            the results as several small pages (<folder>/site)
python -m ai_serve_benchmark speed --model <id> [--gpu 0|1|all]   reading and writing speed by filled context (not scored)
python -m ai_serve_benchmark needle --model <id> [--gpu 0|1|all]  one line in 32 000 tokens: start, middle, end, all three
python -m ai_serve_benchmark harness --model <id> [--way direct|aider|opencode|kilo]   the same fix asked directly and through coding harnesses
python -m ai_serve_benchmark page --model <id> ...              models make an advertising page; checked, then
python -m ai_serve_benchmark pagecompare [results/pages.json]     compared blind by a person, with comments
python -m ai_serve_benchmark serve                      serve those pages on this machine (what ai-serve starts)
python -m ai_serve_benchmark texts --model <id> --model <id> ... [--out results/texts.json]     models write texts
python -m ai_serve_benchmark compare [results/texts.json]      a page to compare them blind, and its key file
python -m ai_serve_benchmark paired <A> <B> [--label-a X --label-b Y]    two result sets run by run (McNemar)
python -m ai_serve_benchmark votes <key.json> <votes.json>     count the votes saved from that page
python -m ai_serve_benchmark pictures --model <picture model> ... [--out results/pictures]     models draw pictures
python -m ai_serve_benchmark sheet [results/pictures]          a page to tick each picture's list blind, and its key
python -m ai_serve_benchmark look [results/pictures] --model <vision model>     a vision model ticks the same lists
python -m ai_serve_benchmark ticks <key.json> <ticks.json> [--other <ticks.json>]    count; with --other: agreement"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from ai_serve_benchmark import runner


def _report(result) -> str:
    head = (f"{result['model']}, thinking {'on' if result['thinking'] else 'off'}, {result['runs']} runs per item, "
            f"prompt style {result.get('prompt_style', 'schema not shown (before 2026-12-04)')}")
    if result.get("first_request_seconds") is not None:
        head += f", first request {result['first_request_seconds']:.1f} s"
    lines = [head]
    if result.get("error"):
        lines.append(f"  error: {result['error']}")
    if result.get("incomplete"):
        lines.append("  incomplete: some runs got no answer from the server and are left out of the scores")
    for task, s in (result.get("sampling") or {}).items():
        params = ", ".join(f"{k} {v}" for k, v in s["params"].items()) or "none sent"
        lines.append(f"  sampling ({task}): {params} -- {s['source']}")
    for did, why in (result.get("skipped") or {}).items():
        lines.append(f"  {did}: skipped -- {why}")
    for did, d in result["dimensions"].items():
        st, sp, rel = d["stability"], d["speed"], d["reliability"]
        lines.append(f"  {d['title']} ({did}): {d['score']:g} / {d['max']}   always {st['always']}, sometimes "
                     f"{st['mixed']}, never {st['never']}")
        speed = [f"{sp['seconds']:.0f} s"] if sp.get("seconds") is not None else []
        if sp.get("seconds_per_request") is not None:
            speed.append(f"{sp['seconds_per_request']:.2f} s per request")
        if sp.get("tokens_per_s_overall") and not sp.get("generation_tokens_per_s"):
            speed.append(f"{sp['tokens_per_s_overall']:.0f} tokens/s overall")
        if sp.get("generation_tokens_per_s"):
            speed.append(f"{sp['generation_tokens_per_s']:.0f} tokens/s writing")
        if sp.get("prompt_tokens_per_s"):
            speed.append(f"{sp['prompt_tokens_per_s']:.0f} tokens/s reading")
        slips = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in rel.items() if v) or "no slips"
        lines.append(f"    speed: {', '.join(speed)}   reliability: {slips}")
        for iid, it in d["items"].items():
            lines.append(f"    {it['passed']:>2}/{it['runs']:<2} {iid.split('/', 1)[1]:22} {it['title']}")
    return "\n".join(lines)


def _answers(result, item_id: str) -> str:
    for d in result["dimensions"].values():
        if item_id in d["items"]:
            out = []
            for a in d["items"][item_id]["attempts"]:
                wrong = [f"{f['field']}: got {json.dumps(f['got'], ensure_ascii=False)}, expected "
                         f"{json.dumps(f['expected'], ensure_ascii=False)}" for f in a.get("fields", []) if not f["ok"]]
                why = a.get("error") or ("not JSON" if a.get("invalid_json") else "; ".join(wrong))
                out.append(f"seed {a['seed']:>2}: {'pass' if a['passed'] else 'FAIL  ' + why}")
            return "\n".join(out)
    return f"no item {item_id!r} in this result"


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ai_serve_benchmark", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run every dimension against one or more models")
    r.add_argument("--model", action="append", required=True, help="model id as the server knows it (repeatable)")
    r.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"),
                   help="an OpenAI-compatible server (default: ai-serve on this machine)")
    r.add_argument("--quick", action="store_true",
                   help=f"{runner.QUICK_RUNS} runs per item instead of {runner.RUNS}")
    r.add_argument("--thinking", choices=("off", "on", "both", "targeted"), default=None,
                   help="targeted: thinking only in the tasks where it measurably helps (runner.THINK_HELPS); "
                        "default off, with --schnelltest/--mini targeted -- a value given here wins")
    r.add_argument("--schnelltest", action="store_true",
                   help="the quick test: the 17 compared tasks (runner.COMPARED, unless --only), one hand-written case "
                        "a level (five runs each, as always) and targeted thinking")
    r.add_argument("--mini", action="store_true",
                   help=f"the mini test: the quick test with {runner.MINI_RUNS} runs a case instead of 5 -- a first sorting "
                        "of slow new models (overall rating within about 2 points of the quick test; no reliability per task)")
    r.add_argument("--only", action="append", default=[], help="run only this dimension (repeatable)")
    r.add_argument("--prompt-style", choices=("describe", "examples", "both"), default="describe",
                   help="describe: every answer field explained in the prompt; examples: plus one example answer "
                        "with invented values (counted when one of them turns up in a real answer)")
    r.add_argument("--parallel", type=int, default=4,
                   help="runs of an item sent side by side after the first, timed one (1 = one after another)")
    r.add_argument("--cases", action="store_true",
                   help="(the default now; kept so older command lines still work) the hand-written cases")
    r.add_argument("--generated", action="store_true",
                   help="also run the dimensions that have no fixed cases yet, with cases drawn from the world seed "
                        "(left out by default: owner 2026-12-05, fixed cases only)")
    r.add_argument("--per-level", type=int, default=None,
                   help="the quick test: only the first N hand-written cases of each level (their runs stay the same)")
    r.add_argument("--effort-off", default=None, help="reasoning_effort sent with thinking off, for models that have "
                   "levels instead of a switch (gpt-oss: low)")
    r.add_argument("--effort-on", default=None, help="reasoning_effort sent with thinking on (gpt-oss: high)")
    r.add_argument("--parallel-tool-calls", action="store_true",
                   help="send parallel_tool_calls: true (llama.cpp: several tool calls in one answer)")
    r.add_argument("--lenient-tool-calls", action="store_true",
                   help="the harness also reads tool calls the server left in the answer's text (toolread.py)")
    r.add_argument("--max-tokens", type=int, default=None,
                   help="another limit for one answer than 16384 -- to tell what a limit costs; "
                        "the result file names it, and results are only comparable for the same limit")
    r.add_argument("--gpu", default=None,
                   help="ai-serve only: the card the model is loaded on (its number, or 'all' for every card). "
                        "Without it ai-serve picks the card with most room, so speeds of two runs may come from "
                        "different cards")
    r.add_argument("--world-seed", type=int, default=1,
                   help="draws the company's concrete values; results are only comparable for the same seed")
    r.add_argument("--first-seed", type=int, default=1,
                   help="the sampling seed of the first run (default 1): a second pass asks the same cases with other "
                        "sampling seeds, to see how stable a ranking is")
    r.add_argument("--lang", choices=("de", "en"), default="de",
                   help="de: the German cases (Kernweiß); en: the same cases in English (Whitecrumb, cases_en/)")
    r.add_argument("--out", default="results")
    s = sub.add_parser("show", help="the report of a saved result")
    s.add_argument("result")
    s.add_argument("--recheck", action="store_true", help="score the stored answers again with today's checks")
    s.add_argument("--answers", metavar="ITEM", help="every run of one item: what was wrong")
    p = sub.add_parser("report", help="one HTML page from a folder of results")
    p.add_argument("folder", nargs="?", default="results")
    p.add_argument("--out", default=None, help="the HTML file (default: <folder>/report.html)")
    t = sub.add_parser("texts", help="models write texts for people (to be compared blind by a person)")
    t.add_argument("--model", action="append", required=True)
    t.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"))
    t.add_argument("--world-seed", type=int, default=1)
    t.add_argument("--out", default="results/texts.json")
    c = sub.add_parser("compare", help="a page that shows the texts in blind pairs")
    c.add_argument("texts", nargs="?", default="results/texts.json")
    c.add_argument("--seed", type=int, default=1, help="draws sides and order")
    pd = sub.add_parser("paired", help="two result sets A and B: the same runs (task, case, seed) compared pair by pair")
    pd.add_argument("paths", nargs="+", metavar="A B",
                    help="two result sets, each a folder, a file or a quoted glob (\"results/q3/*.json\")")
    pd.add_argument("--label-a", default="A")
    pd.add_argument("--label-b", default="B")
    v = sub.add_parser("votes", help="count the votes saved from the comparison page")
    v.add_argument("key")
    v.add_argument("votes")
    g = sub.add_parser("pictures", help="picture models draw the picture tasks")
    g.add_argument("--model", action="append", required=True)
    g.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"))
    g.add_argument("--per-task", type=int, default=4)
    g.add_argument("--out", default="results/pictures")
    h = sub.add_parser("sheet", help="a page to tick each picture's list of questions, blind")
    h.add_argument("folder", nargs="?", default="results/pictures")
    h.add_argument("--seed", type=int, default=1)
    lk = sub.add_parser("look", help="a vision model answers the same lists")
    lk.add_argument("folder", nargs="?", default="results/pictures")
    lk.add_argument("--model", required=True)
    lk.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"))
    k = sub.add_parser("ticks", help="count ticks; with --other, how often two sets agree")
    k.add_argument("key")
    k.add_argument("ticks")
    k.add_argument("--other")
    sp = sub.add_parser("speed", help="how fast a model reads and writes, by how much context is filled (not scored)")
    sp.add_argument("--model", action="append", required=True)
    sp.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"))
    sp.add_argument("--gpu", default=None, help="ai-serve only: the card's number, or 'all'")
    sp.add_argument("--fill", action="append", type=int, default=None,
                    help="prompt tokens to aim at (repeatable; default 500, 2000, 8000, 16000, 30000, 64000, 92000, 128000)")
    sp.add_argument("--repeats", type=int, default=3)
    sp.add_argument("--out", default="results/speed")
    sp.add_argument("--client-timing", action="store_true",
                    help="time the streamed answer here (servers without llama.cpp's timings: Ollama, LM Studio, ...)")
    nd = sub.add_parser("needle", help="does a model find one line in 32 000 tokens: at the start, in the middle, "
                                       "at the end, and all three at once")
    nd.add_argument("--tools", action="store_true", help="offer a search in the text (find a string, read lines)")
    nd.add_argument("--lenient-tool-calls", action="store_true",
                    help="the harness also reads tool calls the server left in the answer's text (toolread.py)")
    nd.add_argument("--model", action="append", required=True)
    nd.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"))
    nd.add_argument("--gpu", default=None, help="ai-serve only: the card's number, or 'all'")
    nd.add_argument("--runs", type=int, default=6)
    nd.add_argument("--out", default="results/needle")
    pg = sub.add_parser("page", help="models make an advertising page from a brief; what can be measured about "
                                     "it is checked, the rest is compared blind by a person")
    pg.add_argument("--model", action="append", required=True)
    pg.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"))
    pg.add_argument("--gpu", default=None, help="ai-serve only: the card's number, or 'all'")
    pg.add_argument("--world-seed", type=int, default=1)
    pg.add_argument("--out", default="results/pages.json")
    pc = sub.add_parser("pagecompare", help="a page that shows the made pages in blind pairs, with room to say why")
    pc.add_argument("file", nargs="?", default="results/pages.json")
    rl = sub.add_parser("relay", help="each quick-test case directly and handed through three fresh sessions "
                        "(handover.md -> plan.md + data.csv -> the work): does the relay solve more?")
    rl.add_argument("--model", action="append", required=True)
    rl.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"))
    rl.add_argument("--only", action="append", default=[], help="a task (default: documents, tables, matching, planning)")
    rl.add_argument("--case", action="append", default=[],
                    help="only this case, as <task>/<case> (repeatable) -- e.g. where a model does not already solve it")
    rl.add_argument("--variant", choices=("plain", "check"), default="plain",
                    help="check: a fresh session completes the handover against the documents before the plan")
    rl.add_argument("--no-direct", action="store_true",
                    help="ask only the relay: the direct answers of these cases are measured already")
    rl.add_argument("--runs", type=int, default=5)
    rl.add_argument("--lang", choices=("de", "en"), default="de")
    rl.add_argument("--gpu", default=None)
    rl.add_argument("--out", default="results/relay")
    hs = sub.add_parser("harness", help="the hardest Java level asked directly and through coding harnesses "
                                        "(aider, opencode, kilo) working in a box")
    hs.add_argument("--model", action="append", required=True)
    hs.add_argument("--way", action="append", default=None,
                    help="direct, aider, opencode, kilo (repeatable; default: all of them)")
    hs.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"))
    hs.add_argument("--runs", type=int, default=6)
    hs.add_argument("--time-limit", type=int, default=900, help="seconds a harness may take for one run")
    hs.add_argument("--out", default="results/harness")
    w = sub.add_parser("site", help="the results as a small static site (several pages)")
    w.add_argument("folder", nargs="?", default="results")
    w.add_argument("--out", default=None, help="where the pages go (default: <folder>/site)")
    v2 = sub.add_parser("serve", help="serve the results pages on this machine (what ai-serve starts)")
    v2.add_argument("--results", default="results")
    v2.add_argument("--port", type=int, default=8097)
    return ap


def main(argv=None) -> int:
    a = parser().parse_args(argv)

    if a.cmd == "speed":
        from ai_serve_benchmark import speed
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        for model in a.model:
            r = speed.measure(a.base_url, model, Path(a.out), a.fill or speed.FILLS, a.repeats, a.gpu, api_key=key,
                              progress=lambda line: print("  " + line, flush=True), client_timing=a.client_timing)
            print(f"  -> {r['file']}\n", flush=True)
        return 0
    if a.cmd == "needle":
        from ai_serve_benchmark import needle
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        for model in a.model:
            r = needle.measure(a.base_url, model, Path(a.out), a.runs, a.gpu, api_key=key,
                               progress=lambda line: print("  " + line, flush=True), tools=a.tools,
                               lenient=a.lenient_tool_calls)
            print(f"  {r.get('error', '')}\n  -> {r['file']}\n", flush=True)
        return 0
    if a.cmd == "page":
        from ai_serve_benchmark import pages
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        saved = pages.write(a.base_url, a.model, Path(a.out), world_seed=a.world_seed, api_key=key, gpu=a.gpu,
                            progress=lambda line: print("  " + line, flush=True))
        print(pages.report(saved) + f"\n  -> {a.out}")
        return 0
    if a.cmd == "pagecompare":
        from ai_serve_benchmark import pages, texts
        saved = json.loads(Path(a.file).read_text(encoding="utf-8"))
        made = pages.pairs(saved)
        folder = Path(a.file).parent
        (folder / "compare-pages.html").write_text(pages.page(made, saved), encoding="utf-8")
        (folder / "compare-pages.key.json").write_text(json.dumps(texts.key(made), ensure_ascii=False, indent=1),
                                                       encoding="utf-8")
        print(f"{len(made['pairs'])} pairs -> {folder / 'compare-pages.html'}\n"
              f"the key (who made which) -> {folder / 'compare-pages.key.json'}")
        return 0
    if a.cmd == "relay":
        from ai_serve_benchmark import relay
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        for model in a.model:
            from ai_serve_benchmark import lang as L
            L.use(a.lang)
            chosen = relay.quick(tuple(a.only) or tuple(sorted({c.split("/")[0] for c in a.case})) or relay.TASKS)
            if a.case:          # only where it could improve something
                chosen = {d: [it for it in items if it.id in a.case] for d, items in chosen.items()}
                chosen = {d: items for d, items in chosen.items() if items}
            r = relay.run(a.base_url, model, chosen, a.runs, Path(a.out), api_key=key, language=a.lang, gpu=a.gpu, variant=a.variant, direct=not a.no_direct,
                          progress=lambda line: print("  " + line, flush=True))
            print(relay.report(r) + f"\n  -> {r['file']}\n", flush=True)
        return 0

    if a.cmd == "harness":
        from ai_serve_benchmark import harness
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        for model in a.model:
            r = harness.compare(a.base_url, model, a.way or ["direct", *harness.HARNESSES], Path(a.out), a.runs,
                                api_key=key, time_limit=a.time_limit,
                                progress=lambda line: print("  " + line, flush=True))
            print(harness.report(r) + f"\n  -> {r['file']}\n", flush=True)
        return 0
    if a.cmd == "site":
        from ai_serve_benchmark import report, site
        from ai_serve_benchmark import engines, needle, speed
        print(site.build(report.load(Path(a.folder).glob("*.json")), Path(a.out or Path(a.folder) / "site"),
                         speed.load(Path(a.folder)), needle.load(Path(a.folder)), engines.load(Path(a.folder) / "engines"))
              / "index.html")
        return 0
    if a.cmd == "serve":
        from ai_serve_benchmark import serve
        serve.run(Path(a.results), Path(a.results) / "site", a.port)
        return 0

    if a.cmd in ("pictures", "sheet", "look", "ticks"):
        from ai_serve_benchmark import pictures
        api_key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        say = lambda line: print(line, flush=True)      # noqa: E731
        if a.cmd == "pictures":
            out = pictures.make(a.base_url, a.model, Path(a.out), per_task=a.per_task, api_key=api_key, progress=say)
            print(f"{len(out['pictures'])} pictures -> {a.out}" + (f"; failed: {out['failed']}" if out["failed"] else ""))
        elif a.cmd == "sheet":
            folder = Path(a.folder)
            made = json.loads((folder / "pictures.json").read_text(encoding="utf-8"))
            page, key_file = pictures.sheet(made, folder, a.seed)
            (folder / "sheet.html").write_text(page, encoding="utf-8")
            (folder / "key.json").write_text(json.dumps(key_file, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{len(key_file['pictures'])} pictures -> {folder / 'sheet.html'}\nkey (don't open before ticking) -> "
                  f"{folder / 'key.json'}")
        elif a.cmd == "look":
            folder = Path(a.folder)
            key_file = json.loads((folder / "key.json").read_text(encoding="utf-8"))
            got = pictures.look(a.base_url, a.model, key_file, folder, api_key=api_key)
            name = folder / f"ticks-{pictures._slug(a.model)}.json"
            name.write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{len(got)} of {len(key_file['pictures'])} pictures ticked -> {name}")
            print(pictures.report(pictures.count(key_file, got), a.model))
        else:
            key_file = json.loads(Path(a.key).read_text(encoding="utf-8"))
            mine = json.loads(Path(a.ticks).read_text(encoding="utf-8"))
            other = json.loads(Path(a.other).read_text(encoding="utf-8")) if a.other else None
            print(pictures.report(pictures.count(key_file, mine, other)))
            folder = Path(a.key).parent     # the page with every picture, its description and every tick
            sets = {Path(a.ticks).stem: mine, **({Path(a.other).stem: other} if other is not None else {})}
            (folder / "gallery.html").write_text(pictures.gallery(key_file, folder, sets), encoding="utf-8")
            print(f"-> {folder / 'gallery.html'}")
        return 0

    if a.cmd == "paired":
        if len(a.paths) != 2:
            print("paired takes two result sets; quote a glob (\"results/q3/*.json\") or give a folder",
                  file=sys.stderr)
            return 2
        from ai_serve_benchmark import paired
        print(paired.text(paired.compare([a.paths[0]], [a.paths[1]], a.label_a, a.label_b)))
        return 0
    if a.cmd in ("texts", "compare", "votes"):
        from ai_serve_benchmark import texts
        from ai_serve_benchmark.world import World
        if a.cmd == "texts":
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
            out = texts.write(a.base_url, a.model, Path(a.out), world_seed=a.world_seed, api_key=key,
                              progress=lambda line: print(line, flush=True))
            print(f"{len(out['texts'])} texts -> {a.out}" + (f"; no answer: {out['failed']}" if out["failed"] else ""))
        elif a.cmd == "compare":
            saved = json.loads(Path(a.texts).read_text(encoding="utf-8"))
            task_list = texts.tasks(World(saved.get("world_seed", 1)))
            made = texts.pairs(saved["texts"], task_list, a.seed)
            page, key_file = Path(a.texts).with_suffix(".compare.html"), Path(a.texts).with_suffix(".key.json")
            page.write_text(texts.page(made, task_list), encoding="utf-8")
            key_file.write_text(json.dumps(texts.key(made), ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{len(made['pairs'])} pairs -> {page}\nkey (don't open before voting) -> {key_file}")
        else:
            key_file = json.loads(Path(a.key).read_text(encoding="utf-8"))
            votes = json.loads(Path(a.votes).read_text(encoding="utf-8"))
            print(texts.report(texts.summary(key_file, votes), key_file))
        return 0

    if a.cmd == "run":
        import signal       # kill (SIGTERM) ends a run like Ctrl+C: what is done is saved first (runner.run)
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        quick_test = a.schnelltest or a.mini
        # --schnelltest used to set targeted over an explicit --thinking on without a word (2026-12-15: a "thinking on"
        # quick test of Nanbeige ran targeted); now only the default depends on it
        a.thinking = a.thinking or ("targeted" if quick_test else "off")
        for model in a.model:
            if quick_test:
                a.per_level, a.only = a.per_level or 1, runner.quick_test_tasks(a.only)
            for thinking in {"off": [False], "on": [True], "both": [False, True], "targeted": [False]}[a.thinking]:
                for style in (["describe", "examples"] if a.prompt_style == "both" else [a.prompt_style]):
                    result = runner.run(a.base_url, model, thinking, a.quick, Path(a.out), api_key=key, only=a.only,
                                        parallel=a.parallel, world_seed=a.world_seed, style=style, gpu=a.gpu,
                                        first_seed=a.first_seed,
                                        max_tokens=a.max_tokens, hand_written=True,
                                        allow_generated=a.generated,
                                        parallel_tool_calls=a.parallel_tool_calls,
                                        lenient_tool_calls=a.lenient_tool_calls,
                                        effort=a.effort_on if thinking else a.effort_off,
                                        per_level=a.per_level, lang=a.lang,
                                        mini=runner.MINI_RUNS if a.mini else None,
                                        think_dims=runner.THINK_HELPS if a.thinking == "targeted" else None,
                                        effort_on=a.effort_on)
                    print(_report(result) + f"\n  -> {result['file']}\n", flush=True)
        return 0
    if a.cmd == "report":
        from ai_serve_benchmark import overview, report
        out = report.write(Path(a.folder), Path(a.out or Path(a.folder) / "report.html"))
        print(out)
        front = out.parent / "overview.html"         # the front page beside it, linking to it for every answer
        if front.resolve() != out.resolve():
            print(overview.write(Path(a.folder), front, detail_href=out.name))
        return 0
    saved = json.loads(Path(a.result).read_text(encoding="utf-8"))
    if a.recheck:
        saved = runner.recheck(saved)
    print(_answers(saved, a.answers) if a.answers else _report(saved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
