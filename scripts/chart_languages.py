"""docs/images/languages-{light,dark}.svg (README.md, docs/OPTIMISING.md): runs solved in German and in English per
model, over the tasks and thinking modes both quick tests have (overview.collect: the newest quick-test run per
model, task and mode in results/).

    uv run --no-project --with matplotlib==3.11.2 python scripts/chart_languages.py     # from the repository root
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ai_serve_benchmark import overview  # noqa: E402

THEMES = {
    "light": dict(bg="#fcfcfb", ink="#0b0b0b", ink2="#52514e", grid="#e1e0d9", s=["#2a78d6", "#eb6834"]),
    "dark": dict(bg="#1a1a19", ink="#f0efec", ink2="#c3c2b7", grid="#383835", s=["#3987e5", "#d95926"]),
}
# file stem -> name in the chart
NAMES = {"Qwen3-0.6B-Q8_0": "Qwen3 0.6B", "MiniCPM5-2B-Q8_0": "MiniCPM5 2B", "gemma-4-E4B-it-qat-UD-Q4_K_XL": "Gemma 4 E4B",
         "granite-4.2-8b-Q6_K": "Granite 4.2 8B", "gemma-4-12b-it-qat-q4_0": "Gemma 4 12B",
         "Ministral-3-14B-Instruct-2512-UD-Q4_K_XL": "Ministral 3 14B", "gpt-oss-20b-Q8_0": "gpt-oss 20B",
         "gemma-4-26B-A4B-it-UD-Q4_K_M": "Gemma 4 26B", "Qwen3.8-27B-UD-Q4_K_XL": "Qwen3.8 27B",
         "Qwen4-35B-A3B-UD-Q4_K_XL": "Qwen4 35B-A3B", "Muse-Glimmer-1.5-30B-UD-Q4_K_XL": "Muse Glimmer 1.5 30B"}


def rows():
    d = overview.collect(ROOT / "results")
    out = []
    for stem, name in NAMES.items():
        de, en = d["results"].get(stem), d["results_en"].get(stem)
        if not (de and en):
            print(f"{name}: not in both languages", file=sys.stderr)
            continue
        a = b = n1 = n2 = 0
        for dim in set(de) & set(en):
            for md in ("off", "on"):
                x, y = de[dim].get(md), en[dim].get(md)
                if x and y:
                    a += x["solved"]; n1 += x["runs"]; b += y["solved"]; n2 += y["runs"]
        out.append((name, 100 * a / n1, 100 * b / n2))
    return sorted(out, key=lambda r: r[1])


def draw(rs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for theme, t in THEMES.items():
        fig, ax = plt.subplots(figsize=(7.6, 0.42 * len(rs) + 1.2))
        ax.set_facecolor(t["bg"]); fig.set_facecolor(t["bg"])
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.tick_params(colors=t["ink2"], length=0, labelsize=10)
        ax.xaxis.grid(True, color=t["grid"], linewidth=0.8); ax.set_axisbelow(True)
        for i, (name, de, en) in enumerate(rs):
            ax.plot([de, en], [i, i], color=t["grid"], linewidth=2, zorder=1)
            ax.scatter([de], [i], s=64, color=t["s"][0], zorder=2, edgecolors=t["bg"], linewidths=2)
            ax.scatter([en], [i], s=64, color=t["s"][1], zorder=2, edgecolors=t["bg"], linewidths=2)
            dd = round(en) - round(de)
            ax.text(max(de, en) + 2, i, f"{'+' if dd > 0 else '−' if dd < 0 else '±'}{abs(dd)}", va="center",
                    fontsize=9, color=t["ink2"])
        ax.set_yticks(range(len(rs))); ax.set_yticklabels([r[0] for r in rs], color=t["ink"])
        ax.set_xlim(0, 100); ax.set_xticks(range(0, 101, 20)); ax.set_xticklabels([f"{x} %" for x in range(0, 101, 20)])
        ax.scatter([], [], s=64, color=t["s"][0], label="German"); ax.scatter([], [], s=64, color=t["s"][1], label="English")
        ax.legend(loc="lower right", frameon=False, fontsize=9, labelcolor=t["ink"])
        ax.set_title("Quick test, runs solved: the same tasks in German and in English", loc="left", color=t["ink"],
                     fontsize=11, pad=12)
        fig.tight_layout()
        fig.savefig(ROOT / "docs/images" / f"languages-{theme}.svg", facecolor=t["bg"], metadata={"Date": None})
        plt.close(fig)


if __name__ == "__main__":
    rs = rows()
    for name, de, en in rs:
        print(f"{name:22} German {de:5.1f} %  English {en:5.1f} %  {round(en) - round(de):+d}")
    if "--print" not in sys.argv:
        draw(rs)
