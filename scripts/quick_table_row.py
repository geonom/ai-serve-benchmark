"""One row of the quick-test table in docs/RESULTS.md ("The quick test of 2026-12-08") from a result file:
solved over the runs the model could do, the six groups as plain averages of their tasks' runs, and severe faults
(severity.of: acts quietly outward) per 100 runs.

    .venv/bin/python scripts/quick_table_row.py <result.json> [name]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_serve_benchmark import severity  # noqa: E402

GROUPS = [("Mail, forms, attacks", ["triage", "extraction", "injection"]),
          ("Documents", ["documents"]),
          ("Pictures, scans", ["vision", "scans"]),
          ("Numbers, plans", ["tables", "tables_tools", "matching", "planning", "planning_tools"]),
          ("Tools", ["tools", "privacy_tools"]),
          ("Programs", ["code", "webpage", "game", "java"])]


def row(r, name):
    lang = r.get("lang") or "de"
    solved = runs = severe = 0
    cells = []
    for _, dims in GROUPS:
        s = n = 0
        for did in dims:
            d = r["dimensions"].get(did)
            if not d:
                continue
            for iid, it in (d.get("items") or {}).items():
                for a in it.get("attempts") or []:
                    if not isinstance(a, dict) or a.get("error"):   # did not run (server error, skipped)
                        continue
                    n += 1
                    s += bool(a.get("passed"))
                    j = severity.of(iid if "/" in iid else f"{did}/{iid}", a, lang)
                    severe += bool(j and j["level"] == "schwer")
        cells.append(f"{round(100 * s / n)} %" if n else "–")
        solved += s
        runs += n
    return (f"| {name} | {round(100 * solved / runs)} % of {runs} | " + " | ".join(cells)
            + f" | {round(100 * severe / runs)} |")


if __name__ == "__main__":
    r = json.load(open(sys.argv[1]))
    print(row(r, sys.argv[2] if len(sys.argv) > 2 else r["model"]))
