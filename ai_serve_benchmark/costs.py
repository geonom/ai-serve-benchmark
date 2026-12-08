"""Points and what they cost (owner, 2026-12-07: "Punkte und Kosten zusammen zeigen"). Pure: reads result files.

- summary(r, dids): the points over these dimensions (their recorded scores, 0-3 each), how many answers there were
  (server errors left out), the median tokens an answer wrote (thoughts included), the median seconds of an answer
  asked alone (the timed ones -- the others ran side by side), how many answers were cut off at the token limit,
  and the points counted over the answers that finished (a cut answer counts as not solved in the points; here it
  is left out, per level -- a level with nothing finished gives nothing).
- pairs(results): per model, the run without thinking beside the one with, on the dimensions both have."""
from __future__ import annotations

import statistics
from typing import Any, Dict, List, Optional, Sequence


def _attempts(r: Dict[str, Any], did: str):
    for it in ((r.get("dimensions") or {}).get(did) or {}).get("items", {}).values():
        for a in it.get("attempts") or []:
            if "error" not in a:
                yield it, a


def _median(values: List[float]) -> Optional[float]:
    return statistics.median(values) if values else None


def summary(r: Dict[str, Any], dids: Sequence[str]) -> Dict[str, Any]:
    dims = [d for d in dids if d in (r.get("dimensions") or {})]
    answers = [(it, a) for d in dims for it, a in _attempts(r, d)]
    tokens = [a["tokens"] for _, a in answers if a.get("tokens")]
    seconds = [a["seconds"] for _, a in answers if a.get("timed") and a.get("seconds")]
    cut = sum(a.get("finish_reason") == "length" for _, a in answers)
    finished = 0.0
    for d in dims:
        levels: Dict[Any, List[bool]] = {}
        for it, a in _attempts(r, d):
            levels.setdefault(it.get("level") or 0, [])
            if a.get("finish_reason") != "length":
                levels[it.get("level") or 0].append(bool(a.get("passed")))
        finished += sum(sum(v) / len(v) for v in levels.values() if v)
    return {"model": r.get("model"), "thinking": bool(r.get("thinking")), "dimensions": dims,
            "points": round(sum((r["dimensions"][d].get("score") or 0.0) for d in dims), 2), "max": 3 * len(dims),
            "answers": len(answers), "tokens_per_answer": _median(tokens), "seconds_per_answer": _median(seconds),
            "cut": cut, "cut_share": cut / len(answers) if answers else 0.0, "points_finished": round(finished, 2)}


def pairs(results: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by: Dict[str, Dict[bool, List[Dict[str, Any]]]] = {}
    for r in results:
        by.setdefault(r.get("model"), {}).setdefault(bool(r.get("thinking")), []).append(r)
    rows = []
    for model, modes in sorted(by.items(), key=lambda kv: str(kv[0])):
        if not modes.get(False) or not modes.get(True):
            continue
        best = max(((off, on) for off in modes[False] for on in modes[True]),
                   key=lambda p: len(set(p[0]["dimensions"]) & set(p[1]["dimensions"])))
        shared = sorted(set(best[0]["dimensions"]) & set(best[1]["dimensions"]))
        if not shared:
            continue
        off, on = summary(best[0], shared), summary(best[1], shared)
        factor = (round(on["tokens_per_answer"] / off["tokens_per_answer"], 1)
                  if on["tokens_per_answer"] and off["tokens_per_answer"] else None)
        rows.append({"model": model, "dimensions": shared, "off": off, "on": on,
                     "gain": round(on["points"] - off["points"], 2), "token_factor": factor})
    return rows
