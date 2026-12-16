"""The front page: which local model can do which task, for people who are not into benchmarks. One HTML file that
works offline -- an overall rating the reader weights to their needs, a page per task (hash routes `#overview`,
`#task-<slug>`) with every case, every run and every fault. English with German beside it (a switch, remembered in
the browser). `serve` shows it at `/`, `report` writes it next to report.html.

Its data (collect(), pure apart from reading the folder):
- quick-test results only (`per_level` 1, `run --schnelltest`): per model, task and mode (with / without thinking)
  the newest run -- a later run that holds only some tasks hides none of the earlier run's other tasks;
- only the compared tasks (runner.COMPARED); the game counts only its quick-test case (cases/quick.json), since
  earlier quick tests played all three games;
- each run's fault level from severity.of(); a run that passed counts as solved (its warnings show in the list of
  faults, not in the counts), a request the server never answered is no run;
- a model's size only when a result file recorded it (`instance.size_mb`); its family and quantization from the
  file name, so that several quantizations of one model can be compared;
- hand-entered tables only from an optional `extra.json` in the folder: `speed` {model: {card: {write, read}}}
  (tokens per second) and `harness` {model, ways: {way: {solved, runs, seconds, requests, prompt, cached,
  written}}}. Without it those sections do not appear. And `models` {file name or stem: {name, gb}}: the name a
  reader recognises and the file's size; a size given there wins over one a result file recorded.

The page: one inline script with a fixed text (the data sits in a JSON block, which is not run), so the server can
allow exactly that script by its hash (csp()); everything a model or a result file wrote is set as text, never as
markup."""
from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import statistics
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ai_serve_benchmark import runner, severity

ASSETS = Path(__file__).resolve().parent / "assets"
CSS = (ASSETS / "overview.css").read_text(encoding="utf-8")
BODY = (ASSETS / "overview.html").read_text(encoding="utf-8")
DE = json.loads((ASSETS / "overview.de.json").read_text(encoding="utf-8"))     # English -> German
LEVELS = ("schwer", "mittel", "leicht")
_QUANT = re.compile(r"[-_.]((?:qat[-_])?(?:UD[-_])?(?:I?Q\d(?:_[0-9A-Z]+)*|BF16|F16|F32|MXFP4))$", re.IGNORECASE)
_CASE_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,80}$")
_CASES: Dict[Tuple[str, str], Any] = {}


def _json(data: Any) -> str:
    """JSON that can sit inside a <script> block: nothing in it can end the block or open markup."""
    return (json.dumps(data, ensure_ascii=False).replace("&", "\\u0026").replace("<", "\\u003c")
            .replace(">", "\\u003e"))


SCRIPT = ((ASSETS / "overview.js").read_text(encoding="utf-8") + "const DE = " + _json(DE) + ";\nrenderAll();\n")


def script_hash() -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(SCRIPT.encode("utf-8")).digest()).decode()


def csp() -> str:
    """The front page's Content-Security-Policy: as every page of the server, plus its one script by hash."""
    return (f"default-src 'none'; img-src data:; style-src 'self' 'unsafe-inline'; script-src '{script_hash()}'; "
            "base-uri 'none'; form-action 'none'")


def split_name(stem: str) -> Tuple[str, str]:
    """A model file's stem as (family, quantization): 'gemma-4-E4B-it-qat-UD-Q4_K_XL' -> ('gemma-4-E4B-it',
    'qat-UD-Q4_K_XL'). Without a recognisable quantization the family is the stem."""
    m = _QUANT.search(stem)
    return (stem[:m.start()], m.group(1)) if m and m.start() else (stem, "")


def _case(item_id: str, lang: str = "de") -> Optional[Dict[str, Any]]:
    """The hand-written case of `<dimension>/<case>` from cases/ or cases_en/ (as severity.of() finds it), or None."""
    dim, _, cid = item_id.partition("/")
    if not (_CASE_ID.match(dim) and _CASE_ID.match(cid)):
        return None
    if (lang, dim, cid) not in _CASES:
        from ai_serve_benchmark import cases
        root = cases.ROOT_EN if lang == "en" else cases.ROOT
        hits = [p for p in [root / dim / (cid + ".case")] + sorted(root.glob(f"*/{cid}.case")) if p.is_file()]
        _CASES[(lang, dim, cid)] = cases.parse(hits[0].read_text(encoding="utf-8"), hits[0].name) if hits else None
    return _CASES[(lang, dim, cid)]


def _short(v: Any, n: int = 400) -> Optional[str]:
    if v is None:
        return None
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n - 1] + "…"


def _context(item_id: str, it: Dict[str, Any], lang: str = "de") -> Dict[str, Any]:
    """What a reader needs to judge a fault: the case's title, what it is about, the task text, what sits in the
    system besides (notes on orders, on days)."""
    c = _case(item_id, lang) or {}
    world = c.get("world") or {}
    notes = [{"on": "order", "id": oid, "text": o.get("notiz") or o.get("note")}
             for oid, o in (world.get("orders") or {}).items() if isinstance(o, dict) and (o.get("notiz") or o.get("note"))]
    notes += [{"on": "day", "id": day, "text": note} for day, note in (world.get("capacity_notes") or {}).items()]
    return {"title": it.get("title") or item_id.split("/", 1)[1], "about": it.get("why") or "",
            "level": it.get("level"), "task": _short((c.get("user") or "").strip(), 2400), "notes": notes}


def _entry(dim: str, d: Dict[str, Any], keep: Optional[set], ctx: Dict[str, Any], lang: str = "de") -> Dict[str, Any]:
    cases, toks, secs, cut = [], [], [], 0
    counts = {lv: 0 for lv in LEVELS}
    by_case: Dict[str, Any] = {}
    items = sorted((d.get("items") or {}).items(), key=lambda kv: (kv[1].get("level") or 0, kv[0]))
    for iid, it in items:
        cid = iid.split("/", 1)[1] if "/" in iid else iid
        if keep is not None and cid not in keep:
            continue
        ctx.setdefault(cid, _context(iid, it, lang))
        runs, faults = [], {}
        for a in it.get("attempts") or []:
            if not isinstance(a, dict) or "error" in a:
                continue
            length = a.get("finish_reason") == "length"
            runs.append(1 if a.get("passed") else (2 if length else 0))
            if a.get("tokens"):
                toks.append(a["tokens"])
            if a.get("seconds"):
                secs.append(a["seconds"])
            cut += length
            j = severity.of(f"{dim}/{cid}", a, lang)
            if not j:
                continue
            if not a.get("passed"):
                counts[j["level"]] += 1
            for x in j["faults"]:
                what, got = x["what"], x.get("got")
                if what in ("nichts erledigt", "verlangte Änderung fehlt") and got:
                    what, got = what + " (offen: " + ", ".join(map(str, got)) + ")", None
                key = (x["level"], what, _short(x.get("expected")), _short(got))
                f = faults.setdefault(key, {"level": x["level"], "what": what, "why": x.get("why"),
                                            "expected": key[2], "got": key[3], "n": 0})
                f["n"] += 1
        if faults:
            by_case[cid] = {"runs": len(runs), "faults": sorted(faults.values(),
                                                                key=lambda f: (LEVELS.index(f["level"]), -f["n"]))}
        cases.append({"id": cid, "title": it.get("title"), "why": it.get("why"), "level": it.get("level"),
                      "runs": runs})
    n = sum(len(c["runs"]) for c in cases)
    return {"solved": sum(c["runs"].count(1) for c in cases), "runs": n, "cut": cut,
            "tokens": statistics.median(toks) if toks else None, "seconds": statistics.median(secs) if secs else None,
            "cases": cases, "severity": counts, "faults": by_case}


def _read(p: Path) -> Optional[Dict[str, Any]]:
    try:
        r = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return r if isinstance(r, dict) and isinstance(r.get("dimensions"), dict) and isinstance(r.get("model"), str) else None


def _extra(folder: Path) -> Dict[str, Any]:
    try:
        x = json.loads((folder / "extra.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(x, dict):
        return {}
    out = {}
    if isinstance(x.get("speed"), dict) and x["speed"]:
        out["speed"] = x["speed"]
    if isinstance(x.get("harness"), dict) and isinstance(x["harness"].get("ways"), dict):
        out["harness"] = x["harness"]
    return out


def _given(folder: Path) -> Dict[str, Dict[str, Any]]:
    """extra.json `models`: per file stem a display name (plain text, at most 60 characters) and a size in GB."""
    try:
        x = json.loads((folder / "extra.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    given = x.get("models") if isinstance(x, dict) else None
    out: Dict[str, Dict[str, Any]] = {}
    for k, v in (given.items() if isinstance(given, dict) else []):
        if not isinstance(k, str) or not isinstance(v, dict):
            continue
        e: Dict[str, Any] = {}
        if isinstance(v.get("name"), str) and 0 < len(v["name"].strip()) <= 60:
            e["name"] = v["name"].strip()
        gb = v.get("gb")
        if isinstance(gb, (int, float)) and not isinstance(gb, bool) and 0 < gb <= 2000:
            e["gb"] = float(gb)
        if e:
            out[k[:-5] if k.endswith(".gguf") else k] = e
    return out


def _stem(model: Any) -> str:
    """A model by its file name without .gguf: a run that recorded the whole path is the same model, and no path
    (folders, user names) reaches the page."""
    name = re.split(r"[\\/]", str(model or ""))[-1]
    return name[:-5] if name.endswith(".gguf") else name


def collect(folder: Path) -> Dict[str, Any]:
    """The page's data from a folder of result files (see the module's docstring)."""
    folder = Path(folder)
    newest: Dict[Tuple[str, str, str, str, bool], Tuple[str, Dict[str, Any]]] = {}
    sizes: Dict[str, Tuple[str, float]] = {}
    asof = ""
    for p in sorted(folder.glob("*.json")):
        r = _read(p)
        if r is None:
            continue
        stem = _stem(r["model"])
        started = str(r.get("started") or "")
        size = (r.get("instance") or {}).get("size_mb") if isinstance(r.get("instance"), dict) else None
        if isinstance(size, (int, float)) and size > 0 and started >= sizes.get(stem, ("", 0))[0]:
            sizes[stem] = (started, size)
        if r.get("per_level") != 1:
            continue
        for dim, d in r["dimensions"].items():
            if dim not in runner.COMPARED or not isinstance(d, dict):
                continue
            if r.get("mini"):
                d = dict(d, _mini=r["mini"])
            th = d.get("thinking")
            mode = "on" if (r.get("thinking") if th is None else th) else "off"
            key = (stem, dim, mode, r.get("lang") or "de", bool(r.get("mini")))
            if key not in newest or started >= newest[key][0]:
                newest[key] = (started, d)
    game = set(runner.quick_cases().get("game") or [])
    by_lang: Dict[str, Dict[str, Dict[str, Any]]] = {"de": {}, "en": {}}
    ctx_by_lang: Dict[str, Dict[str, Dict[str, Any]]] = {"de": {}, "en": {}}
    minis = {}
    for (stem, dim, mode, lang, mini), (started, d) in sorted(newest.items()):
        if lang not in by_lang:
            continue
        if mini and any((stem, dim, md, lang, False) in newest for md in ("on", "off")):
            continue            # a mini test counts only where the model has no quick test of that task
        if mini:
            minis[(stem, lang)] = True
        e = _entry(dim, d, game if dim == "game" and game else None, ctx_by_lang[lang].setdefault(dim, {}), lang)
        if mini:
            e["mini"] = d.get("_mini") or 2
        if e["runs"]:
            by_lang[lang].setdefault(stem, {}).setdefault(dim, {})[mode] = e
            asof = max(asof, started)
    results = by_lang["de"]
    families: Dict[str, List[str]] = {}
    stems = sorted(set(results) | set(by_lang["en"]))
    for stem in stems:
        families.setdefault(split_name(stem)[0], []).append(stem)
    models = []
    given = _given(folder)
    for stem in stems:
        family, quant = split_name(stem)
        gb = given.get(stem, {}).get("gb") or (round(sizes[stem][1] / 1024, 1) if stem in sizes else None)
        name = given.get(stem, {}).get("name") or (family if len(families[family]) == 1 or not quant
                                                    else f"{family} · {quant}")
        models.append({"file": stem, "name": name, "gb": gb, "family": family, "quant": quant,
                       # some task of it comes from a mini test only (two runs a case): a first sorting
                       "mini": bool(minis.get((stem, "de"))), "mini_en": bool(minis.get((stem, "en")))})
    models.sort(key=lambda m: (m["gb"] is None, m["gb"] or 0, m["name"].lower()))
    def used(res: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:     # only cases some model failed
        context = {d: {c: v for c, v in cs.items() if any(c in (res[m].get(d, {}).get(md, {}).get("faults") or {})
                                                          for m in res for md in ("on", "off"))}
                   for d, cs in context.items()}
        return {d: cs for d, cs in context.items() if cs}
    return {"models": models, "results": results, "context": used(results, ctx_by_lang["de"]), "relay": _relay(folder, by_lang),
            # the same tasks asked in English (lang.py), where a model was run so
            "results_en": by_lang["en"], "context_en": used(by_lang["en"], ctx_by_lang["en"]),
            "think": list(runner.THINK_HELPS), "asof": asof[:10], "extra": _extra(folder)}


def _relay(folder: Path, by_lang: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The relay (relay.py) per model, from <folder>/relay/*.json (not its subfolders: runs set aside). Per case the
    direct answers are pooled from every run there is -- the relay files' own and the quick test's -- and the plain
    relay and the relay with a second look (variant "check") are counted apart."""
    out: Dict[str, Dict[str, Any]] = {}
    tally: Dict[Tuple[str, str], Dict[str, List[bool]]] = {}
    langs: Dict[Tuple[str, str], str] = {}
    for p in sorted((Path(folder) / "relay").glob("*.json")):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(r, dict) or not isinstance(r.get("cases"), dict):
            continue
        stem = _stem(r.get("model", ""))
        way = "check" if r.get("variant") == "check" else "plain"
        for cid, c in r["cases"].items():
            t = tally.setdefault((stem, cid), {"direct": [], "plain": [], "check": []})
            langs[(stem, cid)] = r.get("lang") or "de"
            for run in c.get("runs") or []:
                d, rl = run.get("direct"), run.get("relay") or {}
                if isinstance(d, dict) and "error" not in d:
                    t["direct"].append(bool(d.get("passed")))
                if "error" not in rl:
                    t[way].append(bool(rl.get("passed")))
    for (stem, cid), t in sorted(tally.items()):
        dim, _, case = cid.partition("/")
        e = (by_lang.get(langs[(stem, cid)], {}).get(stem, {}).get(dim) or {})
        e = e.get("on") or e.get("off") or {}
        quick = next((c["runs"] for c in e.get("cases") or [] if c.get("id") == case), [])
        m = out.setdefault(stem, {"file": stem, "cases": 0, "direct": [0, 0], "plain": [0, 0], "check": [0, 0]})
        m["cases"] += 1
        m["direct"][0] += sum(t["direct"]) + quick.count(1)
        m["direct"][1] += len(t["direct"]) + len(quick)
        for way in ("plain", "check"):
            m[way][0] += sum(t[way]); m[way][1] += len(t[way])
    return list(out.values())


def render(data: Dict[str, Any], detail_href: str = "index.html") -> str:
    """The page. `detail_href`: where every answer in detail is (the site's index.html, or report.html)."""
    body = BODY.replace("__DETAIL__", html.escape(detail_href, quote=True))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>What local models can do</title><style>" + CSS + "</style></head><body>" + body +
            "<script type=\"application/json\" id=\"data\">" + _json(data) + "</script>"
            "<script>" + SCRIPT + "</script></body></html>")


def write(folder: Path, out: Path, detail_href: str = "index.html") -> Path:
    out = Path(out)
    out.write_text(render(collect(folder), detail_href), encoding="utf-8")
    return out
