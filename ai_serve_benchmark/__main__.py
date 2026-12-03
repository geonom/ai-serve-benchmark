"""python -m ai_serve_benchmark run --model <id> [--model <id> ...] [--tier quick|full] [--thinking off|on|both]
python -m ai_serve_benchmark compare <run-a.jsonl> <run-b.jsonl>
python -m ai_serve_benchmark show <run.jsonl>"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from ai_serve_benchmark import runner


def _pct(x: float) -> str:
    return f"{100 * x:.0f} %"


def _table(summary) -> str:
    lines = [f"{'task / stage':28} {'pass':>9} {'95 % interval':>15} {'err':>4} {'warm median':>12} {'cold':>7}"]
    for key, r in summary.items():
        lo, hi = r["interval"]
        med = f"{r['seconds'][1]:.1f} s" if r["seconds"] else "-"
        cold = f"{r['cold_seconds']:.1f} s" if r["cold_seconds"] is not None else ""
        lines.append(f"{key:28} {r['passed']:>3}/{r['n']:<3} {_pct(r['rate']):>3} {_pct(lo):>6}-{_pct(hi):<6} "
                     f"{r['errors']:>4} {med:>12} {cold:>7}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ai_serve_benchmark", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the tasks against one or more models")
    r.add_argument("--model", action="append", required=True, help="model id as the server knows it (repeatable)")
    r.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"),
                   help="an OpenAI-compatible server (default: ai-serve on this machine)")
    r.add_argument("--tier", choices=list(runner.TIERS), default="quick",
                   help="instances per task stage: quick 5, full 20")
    r.add_argument("--thinking", choices=("off", "on", "both"), default="off")
    r.add_argument("--seed", type=int, default=1, help="draws the instances; the same seed = the same instances")
    r.add_argument("--out", default="results")
    r.add_argument("--quiet", action="store_true")
    c = sub.add_parser("compare", help="paired comparison of two runs over the same instances")
    c.add_argument("a")
    c.add_argument("b")
    s = sub.add_parser("show", help="the summary of a run file")
    s.add_argument("run")
    s.add_argument("--recheck", action="store_true", help="score the stored answers again with today's checks")
    a = ap.parse_args(argv)

    if a.cmd == "run":
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        modes = {"off": [False], "on": [True], "both": [False, True]}[a.thinking]
        for model in a.model:
            for thinking in modes:
                print(f"\n== {model}, thinking {'on' if thinking else 'off'}, {a.tier} "
                      f"({runner.TIERS[a.tier]} per stage), seed {a.seed}")
                summary = runner.run(a.base_url, model, a.tier, thinking, a.seed, Path(a.out), api_key=key,
                                     progress=(lambda _: None) if a.quiet else (lambda m: print("  " + m)))
                print(_table(summary))
        return 0
    if a.cmd == "show":
        meta, attempts = runner.load(Path(a.run))
        if a.recheck:
            attempts = runner.recheck(meta, attempts)
        print(f"{meta['model']}, thinking {'on' if meta['thinking'] else 'off'}, {meta['tier']}, seed {meta['seed']}")
        print(_table(runner.summarise(attempts)))
        return 0
    try:
        rows = runner.compare(Path(a.a), Path(a.b))
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print(f"A = {a.a}\nB = {a.b}\n{'task / stage':28} {'pairs':>5} {'only A':>7} {'only B':>7} {'p':>6}  verdict")
    for key, r in rows.items():
        print(f"{key:28} {r['pairs']:>5} {r['only_a']:>7} {r['only_b']:>7} {r['p']:>6.3f}  {r['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
