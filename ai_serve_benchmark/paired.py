"""Two quick-test result sets compared run by run (`python -m ai_serve_benchmark compare <A> <B>`).

A run is keyed by its task, its case and its sampling seed; only keys both sides have are compared. Each side is one
or more result files -- a folder, a file or a glob -- merged, so a run split over several files counts as one. Runs
without an answer ("error") are left out on both sides. The statistics are in `stats.paired`: per side the share
solved with a 95 % Wilson interval, the pairs that came out differently, and the exact McNemar test on them."""
from __future__ import annotations

import glob
import json
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from ai_serve_benchmark import stats as S

ALPHA = 0.05


def _files(paths: Sequence[str]) -> List[Path]:
    out: List[Path] = []
    for p in paths:
        if Path(p).is_dir():
            out += sorted(Path(p).glob("*.json"))
        elif any(ch in p for ch in "*?["):
            out += [Path(f) for f in sorted(glob.glob(p)) if Path(f).is_file()]
        else:
            out.append(Path(p))
    return out


def runs(paths: Sequence[str]) -> Dict[Tuple[str, str, Any], bool]:
    """(task, case, run) -> solved (a later pass's run: (run, sampling seed)), over every result file the paths name; files without `dimensions` are skipped."""
    got: Dict[Tuple[str, str, Any], bool] = {}
    for f in _files(paths):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(r, dict) or not isinstance(r.get("dimensions"), dict):
            continue
        for dim, v in r["dimensions"].items():
            for iid, it in ((v or {}).get("items") or {}).items():
                for k, a in enumerate((it or {}).get("attempts") or []):
                    if isinstance(a, dict) and "error" not in a:
                        # a later pass (--first-seed) numbers its runs 1..5 again and records the seed it sent as
                        # sampling_seed: the run is (case, sampling seed) -- the sampling seed alone let a pass with
                        # --first-seed 2 (case k, seed k+1) overwrite the first pass's case k+1
                        case = a.get("seed", k + 1)
                        run = (case, a["sampling_seed"]) if "sampling_seed" in a else case
                        got[(dim, iid, run)] = bool(a.get("passed"))
    return got


def compare(paths_a: Sequence[str], paths_b: Sequence[str], label_a: str = "A", label_b: str = "B") -> Dict[str, Any]:
    r = S.paired(runs(paths_a), runs(paths_b))
    r.update(label_a=label_a, label_b=label_b)
    r["verdict"] = verdict(r, label_a, label_b)
    return r


def verdict(r: Dict[str, Any], label_a: str, label_b: str) -> str:
    if r["p"] >= ALPHA or r["only_a"] == r["only_b"]:
        return "no difference the test can show"
    more, less = (label_a, label_b) if r["only_a"] > r["only_b"] else (label_b, label_a)
    return f"{more} solved more runs than {less} (p = {r['p']:.2g})"


def _side(label: str, k: int, n: int, ci: Tuple[float, float]) -> str:
    share = f"{100 * k / n:.0f} %" if n else "-"
    return f"{label}: {k} of {n} runs solved = {share} (95 %: {100 * ci[0]:.0f} to {100 * ci[1]:.0f} %)"


def text(r: Dict[str, Any]) -> str:
    la, lb, n = r["label_a"], r["label_b"], r["pairs"]
    lines = [_side(la, r["solved_a"], n, r["ci_a"]), _side(lb, r["solved_b"], n, r["ci_b"]),
             f"pairs that came out differently: only {la} solved {r['only_a']}, only {lb} solved {r['only_b']}; "
             f"exact McNemar p = {r['p']:.3f}"]
    differ = [(t, v) for t, v in sorted(r["by_task"].items()) if v["only_a"] or v["only_b"]]
    if differ:
        lines.append(f"by task (only {la} / only {lb} of pairs):")
        lines += [f"  {t}: {v['only_a']} / {v['only_b']} of {v['pairs']}" for t, v in differ]
    lines.append(f"unpaired: {la} {r['unpaired_a']}, {lb} {r['unpaired_b']} (runs only one side has, left out)")
    lines.append(r.get("verdict") or verdict(r, la, lb))
    return "\n".join(lines)
