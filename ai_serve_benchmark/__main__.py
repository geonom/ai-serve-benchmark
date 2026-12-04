"""python -m ai_serve_benchmark run --model <id> [--model <id> ...] [--quick] [--thinking off|on|both]
python -m ai_serve_benchmark show <result.json> [--recheck] [--answers <item id>]
python -m ai_serve_benchmark report [<folder>] [--out page.html]
python -m ai_serve_benchmark texts --model <id> --model <id> ... [--out results/texts.json]     models write texts
python -m ai_serve_benchmark compare [results/texts.json]      a page to compare them blind, and its key file
python -m ai_serve_benchmark votes <key.json> <votes.json>     count the votes saved from that page"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from ai_serve_benchmark import runner


def _report(result) -> str:
    head = f"{result['model']}, thinking {'on' if result['thinking'] else 'off'}, {result['runs']} runs per item"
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ai_serve_benchmark", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run every dimension against one or more models")
    r.add_argument("--model", action="append", required=True, help="model id as the server knows it (repeatable)")
    r.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"),
                   help="an OpenAI-compatible server (default: ai-serve on this machine)")
    r.add_argument("--quick", action="store_true",
                   help=f"{runner.QUICK_RUNS} runs per item instead of {runner.RUNS}")
    r.add_argument("--thinking", choices=("off", "on", "both"), default="off")
    r.add_argument("--only", action="append", default=[], help="run only this dimension (repeatable)")
    r.add_argument("--parallel", type=int, default=4,
                   help="runs of an item sent side by side after the first, timed one (1 = one after another)")
    r.add_argument("--world-seed", type=int, default=1,
                   help="draws the company's concrete values; results are only comparable for the same seed")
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
    v = sub.add_parser("votes", help="count the votes saved from the comparison page")
    v.add_argument("key")
    v.add_argument("votes")
    a = ap.parse_args(argv)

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
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        for model in a.model:
            for thinking in {"off": [False], "on": [True], "both": [False, True]}[a.thinking]:
                result = runner.run(a.base_url, model, thinking, a.quick, Path(a.out), api_key=key, only=a.only,
                                    parallel=a.parallel, world_seed=a.world_seed)
                print(_report(result) + f"\n  -> {result['file']}\n", flush=True)
        return 0
    if a.cmd == "report":
        from ai_serve_benchmark import report
        print(report.write(Path(a.folder), Path(a.out or Path(a.folder) / "report.html")))
        return 0
    saved = json.loads(Path(a.result).read_text(encoding="utf-8"))
    if a.recheck:
        saved = runner.recheck(saved)
    print(_answers(saved, a.answers) if a.answers else _report(saved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
