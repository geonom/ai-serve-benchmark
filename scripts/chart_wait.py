"""docs/images/wait-{light,dark}.svg and the table "Solved against the wait" in docs/RESULTS.md: runs solved in the
11 text tasks of the English quick tests (seed 1) against the estimated seconds per task on the RTX 3090
(ai_serve_benchmark/wait.py: tokens per run over the writing speed measured with `speed`, plus reading the prompt).

    uv run --no-project --with matplotlib==3.11.2 python scripts/chart_wait.py          # from the repository root
    .venv/bin/python scripts/chart_wait.py --table                                        # only the table rows

A model is added with its result files (FILES) and a speed measurement on the RTX 3090 in results/speed*/.
"""
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ai_serve_benchmark import wait  # noqa: E402

D11 = ["triage", "extraction", "documents", "tables", "tables_tools", "matching", "planning", "planning_tools", "tools",
       "injection", "privacy_tools"]
CARD = "RTX 3090"
# name -> result files (glob, relative to the repository); of several the one with most of the 11 tasks, then newest
FILES = {"Gemma 4 12B": "results/en/*gemma-4-12b*", "Gemma 4 26B-A4B": "results/engines-quality/llamacpp-g26/*.json",
         "Gemma 4 E4B": "results/en/*E4B*", "gpt-oss 20B": "results/en/*gpt-oss*", "Granite 4.2 8B": "results/en/*granite*",
         "Inkling 2 Mini": "results/inkling2/*.json", "LFM2.5 8B-A1B": "results/lfm25-8b-1/*.json",
         "MiniCPM5 2B": "results/en/*MiniCPM*", "Ministral 3 14B": "results/en/*Ministral*",
         "Nanbeige4.3 3B": "results/nanbeige43-q4-think-1/*.json", "Qwen3 0.6B": "results/en/*Qwen3-0.6B*",
         "Qwen3.5 4B": "results/en/*Qwen3.5*", "Qwen4 35B-A3B": "results/qwen4-quants/UD-Q4_K_XL/*.json",
         "Nemotron 3.5 Bolt E4B": "results/nemotron-bolt-e4b/*.json", "Qwen3.8 27B": "results/qwen38-27b-en/*.json",
         "Muse Glimmer 1.5 30B": "results/*Muse-Glimmer-1.5-30B*-targeted-quick1-en.json",
         # its quick test ran in three parts (other tasks each): one result made of all of them
         "Neutrino-2": ("results/neutrino2/*.json",), "Neutrino-2, effort high": "results/neutrino2-high/*.json"}


def merged(pat):
    """One result of the parts in results matching the globs (each part ran other tasks; a later part wins)."""
    parts = sorted((json.load(open(f)) for g in pat for f in glob.glob(str(ROOT / g))), key=lambda r: r.get("started", ""))
    if not parts:
        return []
    r = dict(parts[-1], dimensions={})
    for p in parts:
        r["dimensions"].update(p["dimensions"])
    return [r]


def speeds():
    out = []
    for f in glob.glob(str(ROOT / "results/speed*/**/*.json"), recursive=True):
        try:
            r = json.load(open(f))
        except Exception:
            continue
        if r.get("kind") == "speed":
            out.append(r)
    return out


def rows():
    sp = wait.card_speeds(speeds(), CARD)
    out = []
    for name, pat in FILES.items():
        cands = merged(pat) if isinstance(pat, tuple) else [json.load(open(f)) for f in glob.glob(str(ROOT / pat))]
        cands = [r for r in cands if isinstance(r, dict) and "dimensions" in r and r.get("lang") == "en"
                 and (r.get("first_seed") or 1) == 1]
        if not cands:
            print(f"no result for {name}", file=sys.stderr)
            continue
        r = max(cands, key=lambda r: (len(wait.runs(r, D11)), r.get("started", "")))
        done = wait.runs(r, D11)
        s = sp.get(wait.model_key(r["model"]))
        p = wait.point(r, s, D11) if s else None
        if not s:
            print(f"no speed on the {CARD} for {name} ({wait.model_key(r['model'])})", file=sys.stderr)
        out.append(dict(name=name, file=r["model"], runs=len(done), solved=p[1] if p else None,
                        tokens=sum(a.get("tokens") or 0 for a in done) / len(done), tps=s[0] if s else None,
                        seconds=p[0] if p else None, cut=sum(a.get("finish_reason") == "length" for a in done),
                        max_tokens=r.get("max_tokens")))
    return out


THEMES = {
    "light": dict(bg="#fcfcfb", ink="#0b0b0b", ink2="#52514e", grid="#e1e0d9",
                  dot=["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948", "#52514e"],
                  # text: the same hues, the three light ones darkened to be readable as text on the light surface
                  text=["#2a78d6", "#d0541f", "#0f7d57", "#9a6900", "#c0466f", "#008300", "#6250d6", "#d03a39", "#52514e"]),
    "dark": dict(bg="#1a1a19", ink="#f0efec", ink2="#c3c2b7", grid="#383835",
                 dot=["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767", "#c3c2b7"],
                 text=["#5598e7", "#e8743f", "#22b884", "#e0a020", "#e07aa0", "#2fbf2f", "#9085e9", "#e66767", "#c3c2b7"]),
}
# one colour per family, in the palette's fixed order; families past the eighth take the neutral ink
FAMILY = {"Gemma": 0, "Qwen": 1, "Inkling": 2, "Neutrino": 2, "gpt-oss": 3, "Granite": 4, "Nanbeige": 5, "Ministral": 6, "MiniCPM": 7}


def slot(name):
    return next((i for f, i in FAMILY.items() if name.startswith(f)), 8)


# label offsets in points (dx, dy, ha) where neighbours would collide
OFF = {"gpt-oss 20B": (7, 4, "left"), "Ministral 3 14B": (7, 2, "left"), "MiniCPM5 2B": (-7, -3, "right"),
       "LFM2.5 8B-A1B": (7, -3, "left"), "Gemma 4 E4B": (-7, 0, "right"),
       "Gemma 4 12B": (7, -5, "left"), "Granite 4.2 8B": (7, 5, "left"), "Qwen3.5 4B": (7, -4, "left"),
       "Nanbeige4.3 3B": (0, -13, "center"), "Gemma 4 26B-A4B": (7, 0, "left"), "Inkling 2 Mini": (0, -12, "center"),
       "Qwen3.8 27B": (-7, 0, "right"), "Nemotron 3.5 Bolt E4B": (0, 10, "center"), "Qwen3 0.6B": (7, 0, "left"),
       "Muse Glimmer 1.5 30B": (-7, 0, "right"), "Neutrino-2, effort high": (7, 0, "left"),
       "Neutrino-2": (7, -6, "left"), "Qwen4 35B-A3B": (-7, 0, "right")}


def draw(rs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FixedLocator, NullLocator
    for theme, t in THEMES.items():
        fig, ax = plt.subplots(figsize=(7.6, 5.0))
        ax.set_facecolor(t["bg"]); fig.set_facecolor(t["bg"])
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.tick_params(colors=t["ink2"], length=0, labelsize=10)
        ax.grid(True, color=t["grid"], linewidth=0.8); ax.set_axisbelow(True)
        ax.set_xscale("log"); ax.set_xlim(2, 60); ax.set_ylim(0, 100)
        ax.xaxis.set_major_locator(FixedLocator([2, 5, 10, 20, 50])); ax.xaxis.set_minor_locator(NullLocator())
        ax.set_xticklabels(["2 s", "5 s", "10 s", "20 s", "50 s"])
        ax.set_yticks(range(0, 101, 20)); ax.set_yticklabels([f"{y} %" for y in range(0, 101, 20)])
        for r in rs:
            ax.scatter([r["seconds"]], [r["solved"]], s=64, color=t["dot"][slot(r["name"])], edgecolors=t["bg"],
                       linewidths=2, zorder=3)
            dx, dy, ha = OFF.get(r["name"], (7, 0, "left"))
            ax.annotate(r["name"], (r["seconds"], r["solved"]), xytext=(dx, dy), textcoords="offset points",
                        ha=ha, va="center", fontsize=9, color=t["text"][slot(r["name"])], fontweight="medium")
        ax.set_xlabel(f"seconds per task on an {CARD} (estimated; log scale)", color=t["ink2"], fontsize=10)
        ax.set_ylabel("runs solved", color=t["ink2"], fontsize=10)
        ax.set_title("Quick test, 11 text tasks in English: solved against the wait", loc="left", color=t["ink"],
                     fontsize=11, pad=12)
        fig.tight_layout()
        fig.savefig(ROOT / "docs/images" / f"wait-{theme}.svg", facecolor=t["bg"], metadata={"Date": None})
        plt.close(fig)


if __name__ == "__main__":
    rs = rows()
    for x in sorted(rs, key=lambda x: -(x["solved"] or 0)):
        print(f"| {x['name']} | {round(x['solved'] or 0)} % | {round(x['tokens']):,} | {round(x['tps'] or 0)} t/s | "
              f"{round(x['seconds'] or 0)} | {x['cut']} |   ({x['runs']} runs, limit {x['max_tokens']})")
    if "--table" not in sys.argv:
        draw([r for r in rs if r["seconds"]])
        print("drawn", len([r for r in rs if r["seconds"]]))
