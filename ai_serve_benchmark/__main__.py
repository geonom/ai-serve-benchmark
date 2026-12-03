"""python -m ai_serve_benchmark run --model <id> [--model <id> ...] [--thinking off|on|both]
python -m ai_serve_benchmark show <result.json> [--recheck]"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from ai_serve_benchmark import runner


def _report(result) -> str:
    lines = [f"{result['model']}, thinking {'on' if result['thinking'] else 'off'}"
             + (f", first request {result['first_request_seconds']:.1f} s" if result.get("first_request_seconds")
                else "")]
    for tid, t in result["tests"].items():
        lines.append(f"  {tid} ({t['dimension']}): {t['points']}/{t['max']} in {t['seconds']:.1f} s"
                     + (f" -- error: {t['error']}" if t.get("error") else ""))
        for c in t.get("checkpoints") or []:
            lines.append(f"    [{'x' if c['ok'] else ' '}] {c['label']}" + (f"  ({c['detail']})" if c["detail"] and
                                                                              not c["ok"] else ""))
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ai_serve_benchmark", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run every test against one or more models")
    r.add_argument("--model", action="append", required=True, help="model id as the server knows it (repeatable)")
    r.add_argument("--base-url", default=os.environ.get("AI_SERVE_URL", "http://127.0.0.1:8030"),
                   help="an OpenAI-compatible server (default: ai-serve on this machine)")
    r.add_argument("--thinking", choices=("off", "on", "both"), default="off")
    r.add_argument("--only", action="append", default=[], help="run only this test id (repeatable)")
    r.add_argument("--out", default="results")
    s = sub.add_parser("show", help="the report of a saved result")
    s.add_argument("result")
    s.add_argument("--recheck", action="store_true", help="score the saved transcripts again with today's checks")
    a = ap.parse_args(argv)

    if a.cmd == "run":
        key = os.environ.get("AI_SERVE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        modes = {"off": [False], "on": [True], "both": [False, True]}[a.thinking]
        for model in a.model:
            for thinking in modes:
                result = runner.run(a.base_url, model, thinking, Path(a.out), api_key=key, only=a.only)
                print(_report(result) + f"\n  -> {result['file']}\n")
        return 0
    saved = json.loads(Path(a.result).read_text(encoding="utf-8"))
    print(_report(runner.recheck(saved) if a.recheck else saved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
