"""Small charts for the result pages, as inline SVG and plain HTML: no script, nothing from outside. A hover shows
the figure behind a mark (the SVG's own <title>). Colours come from the stylesheet (classes s1..s3 for up to three
models side by side, `seq` for one hue that gets stronger with the value), so light and dark follow the page.

- radar(): one to three models over the dimensions -- the shape of what a model can do, at a glance. More than
  three models are not drawn into one web (they cover each other); the overview uses grid() for all of them.
- grid(): models x dimensions as cells, darker = more solved, the figure in each cell.
- levels(): a dimension's levels as bars with the range the true share lies in (stats.wilson).
- scatter(): score against speed -- which model gives how much for how long a wait; with `families` each model
  family (the letters its file name starts with: gemma, qwen, ...) gets one of eight colours for its dot, tie and
  name; families with more models first, any past the eighth grey.

Nothing a model wrote is put into these; names are escaped all the same."""
from __future__ import annotations

import math
import re
from html import escape as _e
from typing import List, Optional, Sequence, Tuple

from ai_serve_benchmark import stats

CSS = """
.chart{max-width:100%;height:auto}.chart text{font:12px system-ui,sans-serif;fill:var(--muted)}
.chart .name{fill:var(--fg)}.chart .ring,.chart .spoke,.chart .axis{stroke:var(--line);fill:none;stroke-width:1}
:root{--s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a}
@media (prefers-color-scheme:dark){:root{--s1:#3987e5;--s2:#d95926;--s3:#199e70}}
.chart .s1{stroke:var(--s1);fill:var(--s1)}.chart .s2{stroke:var(--s2);fill:var(--s2)}
.chart .s3{stroke:var(--s3);fill:var(--s3)}.chart .web{fill-opacity:.12;stroke-width:2;stroke-linejoin:round}
.chart .dot{stroke:var(--bg);stroke-width:2}.legend{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;margin:4px 0 10px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}
.legend .s1{background:var(--s1)}.legend .s2{background:var(--s2)}.legend .s3{background:var(--s3)}
table.grid{border-collapse:separate;border-spacing:2px}table.grid td.cell{text-align:center;min-width:44px;
padding:6px 4px;border-radius:4px;font-variant-numeric:tabular-nums}
table.grid th{font-weight:500;font-size:12.5px;color:var(--muted);text-align:left;padding:4px 8px 4px 0}
table.grid th.col{text-align:center;vertical-align:bottom;padding:4px 3px;width:90px;min-width:90px;max-width:90px;
overflow-wrap:break-word;line-height:1.25}table.grid td.total{white-space:nowrap;text-align:left;
padding-left:10px}table.grid td.total span{color:var(--muted);font-size:12.5px}
.lv{display:grid;grid-template-columns:minmax(120px,1fr) minmax(140px,2fr) auto;gap:4px 12px;align-items:center;
font-size:13.5px;margin:6px 0}.lv .track{position:relative;height:10px;border-radius:5px;background:var(--line)}
.lv .fill{position:absolute;left:0;top:0;bottom:0;border-radius:5px;background:var(--bar)}
.lv .range{position:absolute;top:-3px;bottom:-3px;border-left:2px solid var(--fg);border-right:2px solid var(--fg)}
.lv .range::after{content:"";position:absolute;left:0;right:0;top:50%;border-top:2px solid var(--fg)}
.lv .num{font-variant-numeric:tabular-nums;color:var(--muted);white-space:nowrap}
"""


def _f(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def legend(names: Sequence[str]) -> str:
    """Who is which colour -- always there for two or more, so no model is told by colour alone."""
    if len(names) < 2:
        return ""
    return '<div class="legend">' + "".join(f'<span><i class="s{i + 1}"></i>{_e(n)}</span>'
                                              for i, n in enumerate(names[:3])) + "</div>"


def radar(axes: Sequence[str], series: Sequence[Tuple[str, Sequence[Optional[float]]]], top: float = 3.0,
          size: int = 380) -> str:
    """A web with one spoke per axis; a value None (not run, e.g. no pictures) leaves the spoke at 0 and says so
    in the hover. At most three series are drawn."""
    pad = 90                            # room left and right of the web: the labels stand there
    n, c, r, cx = len(axes), size / 2, size / 2 - 52, size / 2 + pad
    if n < 3:
        return ""

    def at(i: int, share: float) -> Tuple[float, float]:
        a = -math.pi / 2 + 2 * math.pi * i / n
        return cx + r * share * math.cos(a), c + r * share * math.sin(a)
    out = [f'<svg class="chart" viewBox="0 0 {size + 2 * pad} {size}" width="{size + 2 * pad}" height="{size}" role="img" '
           f'aria-label="{_e(", ".join(name for name, _ in series[:3]))}: score per dimension">']
    for ring in range(1, int(top) + 1):
        pts = " ".join(f"{_f(x)},{_f(y)}" for x, y in (at(i, ring / top) for i in range(n)))
        out.append(f'<polygon class="ring" points="{pts}"/>')
    for i, label in enumerate(axes):
        x, y = at(i, 1)
        out.append(f'<line class="spoke" x1="{_f(cx)}" y1="{_f(c)}" x2="{_f(x)}" y2="{_f(y)}"/>')
        lx, ly = at(i, 1.13)
        anchor = "middle" if abs(lx - cx) < 12 else "start" if lx > cx else "end"
        words = label.split(" ")
        lines = [label] if len(label) <= 14 or len(words) < 2 else [" ".join(words[:len(words) // 2 + len(words) % 2]),
                                                                    " ".join(words[len(words) // 2 + len(words) % 2:])]
        for k, text in enumerate(lines):
            out.append(f'<text class="name" x="{_f(lx)}" y="{_f(ly + 4 + 14 * (k - (len(lines) - 1) / 2))}" '
                       f'text-anchor="{anchor}">{_e(text)}</text>')
    for s, (name, values) in enumerate(series[:3], start=1):
        pts = [at(i, max(0.0, min(top, v or 0.0)) / top) for i, v in enumerate(values)]
        out.append(f'<polygon class="web s{s}" points="' + " ".join(f"{_f(x)},{_f(y)}" for x, y in pts) + '"/>')
        for (x, y), v, label in zip(pts, values, axes):
            said = "not run" if v is None else f"{v:.1f} of {_f(top)}"
            out.append(f'<circle class="dot s{s}" cx="{_f(x)}" cy="{_f(y)}" r="4"><title>{_e(name)} – {_e(label)}: '
                       f'{said}</title></circle>')
    out.append("</svg>")
    return "".join(out)


def grid(rows: Sequence[Tuple[str, str, Sequence[Optional[float]]]], cols: Sequence[Tuple[str, str]],
         top: float = 3.0) -> str:
    """rows: (name as HTML, link or "", values); cols: (title, link). A darker cell is a higher score; the figure
    stands in it, so the colour is never the only carrier. None = not run: an empty cell with a dash."""
    head = "<tr><th></th>" + "".join(
        f'<th class="col" lang="de">{f"<a class=plain href={chr(34)}{_e(h)}{chr(34)}>{_e(t)}</a>" if h else _e(t)}</th>'
        for t, h in cols) + '<th class="col">total</th></tr>'
    body = []
    for name, href, values in rows:
        cells = []
        for v in values:
            if v is None:
                cells.append('<td class="cell" title="not run">–</td>')
                continue
            share = max(0.0, min(1.0, v / top))
            ink = "var(--bg)" if share > 0.55 else "var(--fg)"
            cells.append(f'<td class="cell" style="background:color-mix(in srgb,var(--bar) {round(8 + 92 * share)}%,'
                         f'transparent);color:{ink}">{v:.1f}</td>')
        ran = [v for v in values if v is not None]
        label = f'<a class=plain href="{_e(href)}">{name}</a>' if href else name
        body.append(f"<tr><th>{label}</th>{''.join(cells)}<td class=\"cell total\"><b>{sum(ran):.1f}</b>"
                    f"<span> of {_f(top * len(ran))}</span></td></tr>")
    return f'<div style="overflow-x:auto"><table class="grid">{head}{"".join(body)}</table></div>'


def levels(rows: Sequence[Tuple[Any, ...]]) -> str:
    """rows: (label, solved, runs). The bar is the share solved; the bracket is the range the true share lies in
    with twelve or so runs -- two bars whose brackets overlap are not shown to differ."""
    out = ['<div class="lv">']
    for label, k, n, *given in rows:
        share = k / n if n else 0.0
        if given:               # the range was worked out by the caller (hand-written cases: runs drawn anew per case)
            low, high = given
            said = f"{k} of {n}; between {low:.0%} and {high:.0%} when each case's runs are drawn anew"
        else:
            low, high = stats.wilson(k, n)
            said = f"{k} of {n}; with this few runs the true share lies between {low:.0%} and {high:.0%}"
        out.append(f"<div>{_e(label)}</div><div class=\"track\" title=\"{said}\">"
                   f"<div class=\"fill\" style=\"width:{share:.1%}\">"
                   f"</div><div class=\"range\" style=\"left:{low:.1%};width:{high - low:.1%}\"></div></div>"
                   f"<div class=\"num\">{k}/{n}</div>")
    out.append("</div>")
    return "".join(out)


FAMILY_COLOURS = 8


def family(name: str) -> str:
    """A model's family: the letters its name starts with, in lower case (gemma-4-12b and Gemma 4 E4B: gemma)."""
    m = re.match(r"[A-Za-z]+", re.split(r"[\\/]", name.strip())[-1])
    return m.group(0).lower() if m else ""


def scatter(points: Sequence[Tuple[str, float, float]], x_label: str, y_label: str, y_top: float,
            width: int = 760, height: int = 360, y_unit: str = "", hollow: Sequence[str] = (),
            families: bool = False) -> str:
    """points: (name, x, y). Every point is labelled by name (they are few); both axes start at 0. Labels that
    would cover each other are moved apart and tied to their point by a thin line."""
    pts = [(n, x, y) for n, x, y in points if x is not None and y is not None]
    if not pts:
        return ""
    left, right, top, bottom = 52, 270, 26, 44
    raw = max(x for _, x, _ in pts) or 1.0
    unit = 10 ** math.floor(math.log10(raw))
    step_x = next(m * unit for m in (0.2, 0.5, 1, 2, 5, 10) if raw / (m * unit) <= 6)
    x_top = math.ceil(raw / step_x) * step_x
    px = lambda x: left + (width - left - right) * x / x_top                  # noqa: E731
    py = lambda y: height - bottom - (height - top - bottom) * y / y_top       # noqa: E731
    out = [f'<svg class="chart" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
           f'aria-label="{_e(y_label)} against {_e(x_label)}">']
    for i in range(0, 5):
        y = py(y_top * i / 4)
        out.append(f'<line class="{"axis" if i == 0 else "ring"}" x1="{left}" y1="{_f(y)}" x2="{width - right}" '
                   f'y2="{_f(y)}"/><text x="{left - 8}" y="{_f(y + 4)}" text-anchor="end">'
                   f'{_f(y_top * i / 4)}{_e(y_unit)}</text>')
    k = 0
    while k * step_x <= x_top + 1e-9:
        x = px(k * step_x)
        out.append(f'<line class="axis" x1="{_f(x)}" y1="{_f(py(0))}" x2="{_f(x)}" y2="{_f(py(0) + 4)}"/>'
                   f'<text x="{_f(x)}" y="{_f(py(0) + 18)}" text-anchor="middle">{_f(k * step_x)}</text>')
        k += 1
    out.append(f'<text x="{left}" y="{height - 6}">{_e(x_label)}</text>'
               f'<text x="{left - 44}" y="12">{_e(y_label)}</text>')
    size = {f: sum(family(n) == f for n, _, _ in pts) for f in {family(n) for n, _, _ in pts}}
    fams = sorted(size, key=lambda f: (-size[f], f))   # families with several models first, then by name

    def fcls(n: str) -> str:
        i = fams.index(family(n)) + 1
        return (f"f{i}" if i <= FAMILY_COLOURS else "f0") if families else ""   # past the eighth: grey
    placed: List[float] = []                    # label heights already taken, top to bottom
    for name, x, y in sorted(pts, key=lambda p: -p[2]):
        ly = py(y) + 4
        while any(abs(ly - other) < 15 for other in placed):
            ly += 3
        placed.append(ly)
        lx = width - right + 14
        f = fcls(name)
        tie = f"tie {f}" if f else "ring"
        dot = "hollow" if name in hollow else "dot " + (f or "s1")
        label = f"name {f}" if f else "name"
        out.append(f'<line class="{tie}" x1="{_f(px(x) + 6)}" y1="{_f(py(y))}" x2="{_f(lx - 4)}" y2="{_f(ly - 4)}"/>'
                   f'<circle class="{dot}" cx="{_f(px(x))}" cy="{_f(py(y))}" r="5">'
                   f'<title>{_e(name)}: '
                   f'{_e(y_label)} {_f(y)}{_e(y_unit)}, {_e(x_label)} {_f(x)}</title></circle>'
                   f'<text class="{label}" x="{_f(lx)}" y="{_f(ly)}">{_e(name)}</text>')
    out.append("</svg>")
    return "".join(out)


CSS += """
:root{--f0:#8a8f98;--f1:#2a78d6;--f2:#eb6834;--f3:#1baf7a;--f4:#eda100;--f5:#e87ba4;--f6:#008300;--f7:#6250d6;
--f8:#e34948}@media (prefers-color-scheme:dark){:root{--f1:#3987e5;--f2:#d95926;--f3:#199e70;--f4:#c98500;
--f5:#d55181;--f6:#0ca30c;--f7:#9085e9;--f8:#e66767}}
.chart .f0{--fc:var(--f0)}.chart .f1{--fc:var(--f1)}.chart .f2{--fc:var(--f2)}.chart .f3{--fc:var(--f3)}
.chart .f4{--fc:var(--f4)}.chart .f5{--fc:var(--f5)}.chart .f6{--fc:var(--f6)}.chart .f7{--fc:var(--f7)}
.chart .f8{--fc:var(--f8)}.chart circle.dot[class*=" f"]{fill:var(--fc)}.chart .tie{stroke:var(--fc);
stroke-opacity:.6;fill:none;stroke-width:1}.chart text.name[class*=" f"]{fill:var(--fc);font-weight:500}
table.lgrid{border-collapse:separate;border-spacing:3px}table.lgrid th{font-weight:500;font-size:12.5px;
color:var(--muted);text-align:left;padding:4px 10px 4px 0}table.lgrid th.col{text-align:center;vertical-align:bottom;
padding:4px 2px;width:92px;min-width:92px;max-width:92px;overflow-wrap:break-word;line-height:1.25}
table.lgrid td{padding:0;text-align:center}table.lgrid td.total{white-space:nowrap;text-align:left;padding-left:10px}
table.lgrid td.total span{color:var(--muted);font-size:12.5px}.chart .cellbg{fill:var(--line);fill-opacity:.55}
.chart .slot{fill:var(--bg)}.chart .barfill{fill:var(--bar)}.chart .num{fill:var(--fg);font-size:11.5px}
.chart .mark{stroke:var(--bar);fill:var(--bar)}.chart .hollow{fill:var(--bg);stroke:var(--fg);stroke-width:1.6}
.chart .solid{fill:var(--fg);stroke:var(--bg);stroke-width:1.5}.chart .up{stroke:var(--s3)}.chart .down{stroke:var(--s2)}
.chart .flat{stroke:var(--muted)}table.cases{border-collapse:collapse}table.cases td{padding:1px 2px}
table.cases td.who{padding-right:10px;white-space:nowrap;font-size:12.5px}table.cases th{font-weight:400;
font-size:11.5px;color:var(--muted);text-align:center;padding:0 2px}table.cases td.gap{width:16px;min-width:16px}
table.cases th.lvl{font-size:13.5px;font-weight:600;color:var(--fg);text-align:left;padding:0 2px 2px}
.sq{display:block;width:13px;height:13px;border-radius:3px;background:var(--line)}.sq.on{background:var(--bar)}
.casegrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:14px 22px}
"""


def level_grid(rows: Sequence[Tuple[str, str, Sequence[Optional[Tuple[float, Sequence[Tuple[int, int]]]]]]],
               cols: Sequence[Tuple[str, str]], words: Sequence[str] = ("easy", "medium", "hard")) -> str:
    """Models x dimensions; a cell holds one bar per level (how many runs were solved there) and the dimension's
    score under them. rows: (name as HTML, link or "", cells); a cell is None (not run) or (score, [(solved, runs)
    per level]). The total says of how many points -- a model that could not run a dimension has fewer."""
    head = "<tr><th></th>" + "".join(
        f'<th class="col">{f"<a class=plain href={chr(34)}{_e(h)}{chr(34)}>{_e(t)}</a>" if h else _e(t)}</th>'
        for t, h in cols) + '<th class="col">total</th></tr>'
    body = []
    for name, href, cells in rows:
        tds, total, of = [], 0.0, 0
        for cell in cells:
            if cell is None:
                tds.append('<td title="not run">–</td>')
                continue
            score, levels_ = cell
            total, of = total + score, of + len(levels_)
            said = ", ".join(f"{words[i] if i < len(words) else i + 1} {k}/{n}" for i, (k, n) in enumerate(levels_))
            w = 14 * len(levels_) + 3 * (len(levels_) - 1)
            x0 = (78 - w) / 2
            bars = []
            for i, (k, n) in enumerate(levels_):
                h, x = (26 * k / n if n else 0.0), x0 + 17 * i
                bars.append(f'<rect class="slot" x="{_f(x)}" y="6" width="14" height="26" rx="3"/>'
                            + (f'<rect class="barfill" x="{_f(x)}" y="{_f(32 - h)}" width="14" height="{_f(h)}" '
                               f'rx="3"/>' if h > 0 else ""))
            tds.append(f'<td><svg class="chart" viewBox="0 0 78 50" width="78" height="50" role="img" '
                       f'aria-label="{score:.1f}: {said}"><title>{score:.1f} of {len(levels_)} – {said}</title>'
                       f'<rect class="cellbg" width="78" height="50" rx="5"/>{"".join(bars)}'
                       f'<text class="num" x="39" y="45" text-anchor="middle">{score:.1f}</text></svg></td>')
        label = f'<a class=plain href="{_e(href)}">{name}</a>' if href else name
        body.append(f"<tr><th>{label}</th>{''.join(tds)}<td class=\"total\"><b>{(total / of if of else 0):.0%}</b>"
                    f"<span> solved</span></td></tr>")
    return f'<div style="overflow-x:auto"><table class="lgrid">{head}{"".join(body)}</table></div>'


def ranking(rows: Sequence[Tuple[str, float, float, float, str]], width: int = 760) -> str:
    """rows: (name, share, low, high, text at the right), shares 0..1, best first. The dot is the share solved,
    the bar the range it lies in when the runs are drawn anew; two bars that overlap are no settled order."""
    if not rows:
        return ""
    left, right, rh, top = 250, 110, 28, 22
    height = top + rh * len(rows) + 8
    x = lambda t: left + (width - left - right) * max(0.0, min(1.0, t))        # noqa: E731
    out = [f'<svg class="chart" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
           f'aria-label="share solved with its range, per model">']
    for i in range(5):
        out.append(f'<line class="ring" x1="{_f(x(i / 4))}" y1="{top - 4}" x2="{_f(x(i / 4))}" y2="{height - 6}"/>'
                   f'<text x="{_f(x(i / 4))}" y="12" text-anchor="middle">{25 * i} %</text>')
    for r, (name, share, low, high, text) in enumerate(rows):
        y = top + r * rh + rh / 2
        out.append(f'<text class="name" x="{left - 12}" y="{_f(y + 4)}" text-anchor="end">{_e(name)}</text>'
                   f'<g class="mark" stroke-width="2"><line x1="{_f(x(low))}" y1="{_f(y)}" x2="{_f(x(high))}" '
                   f'y2="{_f(y)}"/><line x1="{_f(x(low))}" y1="{_f(y - 5)}" x2="{_f(x(low))}" y2="{_f(y + 5)}"/>'
                   f'<line x1="{_f(x(high))}" y1="{_f(y - 5)}" x2="{_f(x(high))}" y2="{_f(y + 5)}"/></g>'
                   f'<circle class="dot s1" cx="{_f(x(share))}" cy="{_f(y)}" r="5.5"><title>{_e(name)}: '
                   f'{share:.0%}, range {low:.0%} – {high:.0%}</title></circle>'
                   f'<text x="{width - right + 12}" y="{_f(y + 4)}">{_e(text)}</text>')
    out.append("</svg>")
    return "".join(out)


def dumbbell(rows: Sequence[Tuple[str, Optional[float], Optional[float]]], top: float = 3.0, width: int = 460,
             before: str = "without", after: str = "with") -> str:
    """rows: (label, value before, value after). A hollow dot is before, a filled one after; the line between
    them is green when after is higher, orange when lower. Each value stands beside its own dot -- the left one to
    its left, the right one to its right -- and the difference at the far right."""
    if not rows:
        return ""
    left, right, rh, t0 = 240, 86, 22, 6
    height = t0 + rh * len(rows) + 22
    x = lambda v: left + (width - left - right) * max(0.0, min(top, v)) / top       # noqa: E731
    out = [f'<svg class="chart" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
           f'aria-label="{_e(before)} against {_e(after)}, per dimension">']
    for i in range(int(top) + 1):
        out.append(f'<line class="ring" x1="{_f(x(i))}" y1="{t0}" x2="{_f(x(i))}" y2="{height - 20}"/>'
                   f'<text x="{_f(x(i))}" y="{height - 6}" text-anchor="middle">{i}</text>')
    for r, (label, a, b) in enumerate(rows):
        y = t0 + r * rh + rh / 2
        out.append(f'<text class="name" x="{left - 40}" y="{_f(y + 4)}" text-anchor="end">{_e(label)}</text>')
        if a is None or b is None:
            out.append(f'<text x="{_f(x(0) + 4)}" y="{_f(y + 4)}">not run</text>')
            continue
        d = b - a
        kind = "flat" if abs(d) < 0.25 else "up" if d > 0 else "down"
        sign = "+" if d > 0.04 else "−" if d < -0.04 else "±"
        out.append(f'<line class="{kind}" x1="{_f(x(a))}" y1="{_f(y)}" x2="{_f(x(b))}" y2="{_f(y)}" '
                   f'stroke-width="2.5" stroke-linecap="round"/>'
                   f'<circle class="hollow" cx="{_f(x(a))}" cy="{_f(y)}" r="4.5"><title>{_e(label)}, {_e(before)}: '
                   f'{a:.1f}</title></circle><circle class="solid" cx="{_f(x(b))}" cy="{_f(y)}" r="4.5"><title>'
                   f'{_e(label)}, {_e(after)}: {b:.1f}</title></circle>'
                   f'<text class="name" x="{width - right + 44}" y="{_f(y + 4)}">{sign}{abs(d):.1f}</text>')
        lo, hi = min(a, b), max(a, b)                # each figure beside its own dot: the left one left of it
        if f"{lo:.1f}" != f"{hi:.1f}":
            out.append(f'<text class="value" x="{_f(x(lo) - 8)}" y="{_f(y + 4)}" text-anchor="end">{lo:.1f}</text>')
        out.append(f'<text class="value" x="{_f(x(hi) + 8)}" y="{_f(y + 4)}">{hi:.1f}</text>')
    out.append("</svg>")
    return "".join(out)


def cases(rows: Sequence[Tuple[str, Sequence[Sequence[Optional[bool]]]]], heads: Sequence[str] = ()) -> str:
    """rows: (name as HTML, per level the cases: solved, failed, or None for no answer); heads: the levels' names
    as HTML. One column per case and the levels side by side, so a case nobody solves shows as an empty column --
    the place to look for a flaw in the task -- and a case that only falls on the harder level shows as well."""
    groups = max((len(r) for _, r in rows), default=0)
    sizes = [max((len(r[g]) for _, r in rows if g < len(r)), default=0) for g in range(groups)]
    if not sum(sizes):
        return ""
    gap = '<td class="gap"></td>'
    out = ['<div style="overflow-x:auto"><table class="cases">']
    if heads:
        out.append("<tr><th></th>" + "".join(f'{gap}<th class="lvl" colspan="{n}">{heads[g] if g < len(heads) else ""}'
                                             f"</th>" for g, n in enumerate(sizes)) + "</tr>")
    out.append("<tr><th></th>" + "".join(gap + "".join(f"<th>{i + 1}</th>" for i in range(n)) for n in sizes)
               + "</tr>")
    for name, levels_ in rows:
        cells = []
        for g, n in enumerate(sizes):
            runs = list(levels_[g]) if g < len(levels_) else []
            cells.append(gap + "".join(
                "<td></td>" if i >= len(runs) or runs[i] is None else
                f'<td><span class="sq{" on" if runs[i] else ""}" title="case {i + 1}: '
                f'{"solved" if runs[i] else "not solved"}"></span></td>' for i in range(n)))
        out.append(f'<tr><td class="who">{name}</td>{"".join(cells)}</tr>')
    out.append("</table></div>")
    return "".join(out)


CSS += """
.chart .ln{fill:none;stroke:var(--s1);stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
"""


def lines(series: Sequence[Tuple[str, Sequence[Tuple[float, float]]]], x_label: str, y_label: str,
          width: int = 760, height: int = 340) -> str:
    """series: (name, [(x, y), ...]). One line each over a logarithmic x axis, the y axis from 0; every line is
    named at its right end (names that would cover each other are moved apart), so no line is told by colour."""
    data = [(n, sorted((x, y) for x, y in pts if x and x > 0 and y is not None)) for n, pts in series]
    data = [(n, pts) for n, pts in data if pts]
    if not data:
        return ""
    left, right, top, bottom = 56, 270, 26, 44
    xs = [x for _, pts in data for x, _ in pts]
    lo, hi = math.log10(min(xs)), math.log10(max(xs))
    if hi - lo < 1e-9:
        lo, hi = lo - 0.5, hi + 0.5
    raw = max(y for _, pts in data for _, y in pts) or 1.0
    unit = 10 ** math.floor(math.log10(raw))
    step = next(m * unit for m in (0.2, 0.5, 1, 2, 5, 10) if raw / (m * unit) <= 5)
    y_top = math.ceil(raw / step) * step
    px = lambda x: left + (width - left - right) * (math.log10(x) - lo) / (hi - lo)     # noqa: E731
    py = lambda y: height - bottom - (height - top - bottom) * y / y_top               # noqa: E731
    out = [f'<svg class="chart" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
           f'aria-label="{_e(y_label)} against {_e(x_label)}">']
    k = 0
    while k * step <= y_top + 1e-9:
        y = py(k * step)
        out.append(f'<line class="{"axis" if k == 0 else "ring"}" x1="{left}" y1="{_f(y)}" x2="{width - right}" '
                   f'y2="{_f(y)}"/><text x="{left - 8}" y="{_f(y + 4)}" text-anchor="end">{_f(k * step)}</text>')
        k += 1
    last = -100.0
    for x in sorted(set(xs)):                    # a tick at every measured size that has room for its number
        if px(x) - last < 44:
            continue
        last = px(x)
        words = f"{x / 1000:.0f}k" if x >= 10000 else (f"{x / 1000:.1f}k" if x >= 1000 else f"{x:.0f}")
        out.append(f'<line class="axis" x1="{_f(px(x))}" y1="{_f(py(0))}" x2="{_f(px(x))}" y2="{_f(py(0) + 4)}"/>'
                   f'<text x="{_f(px(x))}" y="{_f(py(0) + 18)}" text-anchor="middle">{words}</text>')
    out.append(f'<text x="{left}" y="{height - 6}">{_e(x_label)}</text>'
               f'<text x="{left - 48}" y="12">{_e(y_label)}</text>')
    placed: List[float] = []
    for name, pts in sorted(data, key=lambda s: -s[1][-1][1]):
        out.append('<polyline class="ln" points="' + " ".join(f"{_f(px(x))},{_f(py(y))}" for x, y in pts) + '"/>')
        for x, y in pts:
            out.append(f'<circle class="dot s1" cx="{_f(px(x))}" cy="{_f(py(y))}" r="4"><title>{_e(name)}: '
                       f'{_f(y)} {_e(y_label)} at {x:.0f} {_e(x_label)}</title></circle>')
        ex, ey = pts[-1]
        ly = py(ey) + 4
        while any(abs(ly - other) < 15 for other in placed):
            ly += 3
        placed.append(ly)
        lx = width - right + 14
        out.append(f'<line class="ring" x1="{_f(px(ex) + 6)}" y1="{_f(py(ey))}" x2="{_f(lx - 4)}" y2="{_f(ly - 4)}"/>'
                   f'<text class="name" x="{_f(lx)}" y="{_f(ly)}">{_e(name)}</text>')
    out.append("</svg>")
    return "".join(out)
