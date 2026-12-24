"""Applies the rule of 2026-12-24 to saved results: a line of a list in an answer whose numbers are all 0 counts as no
line (item.without_lines_of_nothing). Changes only runs that failed and pass with the rule -- nothing else of a
result is scored again (other checks may have changed since a file was written). Writes the changed files in place
and names every run it changed; a changed run gets "rechecked": "lines of nothing 2026-12-24".

    .venv/bin/python scripts/recheck_lines_of_nothing.py [--dry] results/**/*.json
"""
import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_serve_benchmark import item as I  # noqa: E402
from ai_serve_benchmark import runner  # noqa: E402

MARK = "lines of nothing 2026-12-24"


def fix(attempt):
    if attempt.get("passed") or attempt.get("error") or attempt.get("calls") or not attempt.get("fields"):
        return None                     # passed, didn't run, or a task with tools (records are compared exactly)
    fields = []
    for f in attempt["fields"]:
        e, g = f.get("expected"), f.get("got")
        ok = f.get("ok") or (isinstance(g, list) and I.same(e, I.without_lines_of_nothing(e, g)))
        fields.append(dict(f, ok=bool(ok)))
    if not all(f["ok"] for f in fields) or any(f.get("schema_error") for f in [attempt]):
        return None
    return dict(attempt, fields=fields, passed=True, rechecked=MARK)


def main(paths, dry):
    for p in paths:
        try:
            r = json.loads(Path(p).read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(r, dict) or not isinstance(r.get("dimensions"), dict):
            continue
        changed = []
        for did, d in r["dimensions"].items():
            hit = False
            for iid, it in (d.get("items") or {}).items():
                for i, a in enumerate(it.get("attempts") or []):
                    new = fix(a) if isinstance(a, dict) else None
                    if new:
                        it["attempts"][i] = new
                        changed.append(f"{iid} run {i + 1}")
                        hit = True
            if hit:
                seconds = (d.get("speed") or {}).get("seconds")
                d.update(runner.summarise(d["items"]))
                d["speed"]["seconds"] = seconds
        if changed:
            print(p, "->", ", ".join(changed))
            if not dry:
                Path(p).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--dry"]
    main([p for a in args for p in glob.glob(a, recursive=True)], "--dry" in sys.argv)
