"""Pictures made by a model: a picture model gets a description (`make`), and a fixed list of yes/no questions
about each picture is ticked twice -- by a person on a blind page (`sheet`: shuffled, no model names, the key in a
separate file) and by a vision model that answers the same list as structured data (`look`). `count` adds the ticks
up per picture model and shows how often person and vision model agree: only then is it known how far the
automatic ticks can be trusted. Beauty is not judged.

Every task is asked in German and in English and counted apart. Models that take positions (ai-serve lists them
with `layout: true`, e.g. MOSS-Image) get a third version: the English text plus a layout -- boxes with a caption
each -- to see whether stating the places exactly gives better pictures (owner, 2026-12-04). The server needs OpenAI's `/v1/images/generations` with `response_format: b64_json`; `seed` is sent along."""
from __future__ import annotations

import base64
import datetime as dt
import json
import random
import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from ai_serve_benchmark import runner

PER_TASK = 4
LANGUAGES = ("de", "en")    # every task is asked in German (the company's language) and in English (owner, 2026-12-04)
TIMEOUT_S = 900


def _checks(*pairs: Tuple[str, str]) -> List[Dict[str, str]]:
    return [{"id": i, "question": q} for i, q in pairs]


TASKS: List[Dict[str, Any]] = [
    # the owner's task (2026-12-04): a word with an umlaut, four placements, an attribute each, a style
    {"id": "kueche", "title": "„Küche“ mit Pferd, Frau und Schlange",
     "prompt": ("In der Bildmitte steht in großen Buchstaben das Wort „Küche“. Auf dem Buchstaben e steht ein Pferd. "
                "Unter dem Buchstaben c sitzt eine ältere Frau mit einem zugeklappten Regenschirm. Direkt links vom K "
                "schlängelt sich eine Schlange von unten nach oben; sie trägt einen Partyhut. Der Hintergrund "
                "besteht aus psychedelischen, verschwommenen Farbflächen in Polka-Dot-Optik."),
     "prompt_en": ("In the centre of the picture, in large letters, is the word “Küche”. A horse is standing on "
                   "the letter e. Below the letter c sits an elderly woman holding a closed umbrella. Directly to the "
                   "left of the K a snake winds its way from bottom to top; it is wearing a party hat. The background "
                   "consists of psychedelic, blurred areas of colour in a polka-dot look."),
     "layout": [
         {"kind": "text", "text": "Küche", "box": [0.20, 0.38, 0.80, 0.62], "caption": "the word in large bold letters"},
         {"kind": "object", "box": [0.64, 0.14, 0.86, 0.40], "caption": "a horse standing on top of the letter e"},
         {"kind": "character", "box": [0.40, 0.62, 0.62, 0.96],
          "caption": "an elderly woman sitting below the letter c, holding a closed, folded umbrella"},
         {"kind": "object", "box": [0.05, 0.22, 0.19, 0.82],
          "caption": "a snake winding upwards from bottom to top, wearing a party hat on its head"}],
     "checks": _checks(
         ("wort", "Steht groß in der Bildmitte genau das Wort „Küche“, richtig geschrieben, mit ü?"),
         ("pferd", "Steht ein Pferd auf dem Buchstaben e?"),
         ("frau", "Sitzt unter dem Buchstaben c eine ältere Frau?"),
         ("schirm", "Hat die Frau einen Regenschirm, und ist er zugeklappt?"),
         ("schlange", "Ist direkt links vom K eine Schlange, die sich von unten nach oben schlängelt?"),
         ("hut", "Trägt die Schlange einen Partyhut?"),
         ("hintergrund", "Besteht der Hintergrund aus verschwommenen, psychedelisch bunten Farbflächen mit Punkten "
                         "(Polka Dots)?"),
         ("nichts_doppelt", "Gibt es genau ein Pferd, genau eine Frau und genau eine Schlange?"))},
    # from the company: a counted arrangement and a short text on a sign
    {"id": "theke", "title": "Drei Kuchen in der Theke mit Schild",
     "prompt": ("Ein Foto einer Kuchentheke von vorn: Nebeneinander stehen genau drei runde Käsekuchen auf weißen "
                "Tortenplatten. Der linke Kuchen ist mit Blaubeeren belegt, der mittlere ist schlicht weiß, der "
                "rechte ist mit Mangostücken belegt. Vor dem mittleren Kuchen steht ein kleines Schild mit der "
                "Aufschrift „Klassik 26 cm“. Aus dem mittleren Kuchen fehlt ein Stück."),
     "prompt_en": ("A photo of a cake counter seen from the front: exactly three round cheesecakes stand side by "
                   "side on white cake plates. The left cake is topped with blueberries, the middle one is plain "
                   "white, the right one is topped with pieces of mango. In front of the middle cake stands a small "
                   "sign that reads “Klassik 26 cm”. One slice is missing from the middle cake."),
     "layout": [
         {"kind": "object", "box": [0.04, 0.34, 0.34, 0.70],
          "caption": "a round cheesecake topped with blueberries on a white cake plate"},
         {"kind": "object", "box": [0.35, 0.34, 0.65, 0.70],
          "caption": "a plain white round cheesecake with one slice missing, on a white cake plate"},
         {"kind": "object", "box": [0.66, 0.34, 0.96, 0.70],
          "caption": "a round cheesecake topped with pieces of mango on a white cake plate"},
         {"kind": "text", "text": "Klassik 26 cm", "box": [0.38, 0.72, 0.62, 0.84],
          "caption": "a small sign standing in front of the middle cake"}],
     "checks": _checks(
         ("drei", "Sind genau drei Kuchen zu sehen?"),
         ("links", "Ist der linke Kuchen mit Blaubeeren belegt?"),
         ("mitte", "Ist der mittlere Kuchen schlicht weiß, ohne Belag?"),
         ("rechts", "Ist der rechte Kuchen mit Mangostücken belegt?"),
         ("schild", "Steht vor dem mittleren Kuchen ein Schild mit genau der Aufschrift „Klassik 26 cm“?"),
         ("stueck", "Fehlt aus dem mittleren Kuchen ein Stück – und aus keinem anderen?"))},
]


def _slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)[:60]


def make(base_url: str, models: Iterable[str], out_dir: Path, transport: runner.Transport = runner.http,
         per_task: int = PER_TASK, api_key: Optional[str] = None,
         progress: Callable[[str], None] = lambda _: None) -> Dict[str, Any]:
    """Every model draws every task `per_task` times (seeds 1..n). PNG files and pictures.json land in `out_dir`."""
    base, out_dir = base_url.rstrip("/"), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    models = list(models)
    out: Dict[str, Any] = {"started": dt.datetime.now().isoformat(timespec="seconds"), "pictures": [], "failed": {}}
    try:        # a folder may be filled in several goes: other models' pictures stay, these models' are replaced
        before = json.loads((out_dir / "pictures.json").read_text(encoding="utf-8"))
        out["pictures"] = [p for p in before.get("pictures") or [] if p.get("model") not in models]
        out["failed"] = {m: n for m, n in (before.get("failed") or {}).items() if m not in models}
    except (OSError, ValueError):
        pass
    status, catalog = transport(base + "/v1/images/models", None, headers, 30)
    with_layout = {m.get("id") for m in (catalog.get("data") or []) if isinstance(m, dict) and m.get("layout")} \
        if status == 200 and isinstance(catalog, dict) else set()
    for model in models:
        versions = LANGUAGES + (("layout",) if model in with_layout else ())
        for task, lang in ((t, lg) for t in TASKS for lg in versions):
            for seed in range(1, per_task + 1):
                body = {"model": model, "prompt": task["prompt" if lang == "de" else "prompt_en"], "n": 1,
                        "size": "1024x1024", "seed": seed, "response_format": "b64_json"}
                if lang == "layout":
                    body["layout"] = task["layout"]
                t0 = dt.datetime.now()
                status, answer = transport(base + "/v1/images/generations", body, headers, TIMEOUT_S)
                data = ((answer.get("data") or [{}])[0] or {}).get("b64_json") if status == 200 else None
                try:
                    raw = base64.b64decode(data, validate=True) if data else b""
                except ValueError:
                    raw = b""
                if not raw:
                    out["failed"][model] = out["failed"].get(model, 0) + 1
                    progress(f"{model}: {task['id']} {lang} seed {seed}: no picture ({runner._error_text(answer, status)[:120]})")
                    continue
                name = f"{_slug(model)}-{task['id']}-{lang}-{seed}.png"
                (out_dir / name).write_bytes(raw)
                out["pictures"].append({"model": model, "task": task["id"], "lang": lang, "seed": seed, "file": name,
                                        "seconds": round((dt.datetime.now() - t0).total_seconds(), 1)})
                progress(f"{model}: {task['id']} {lang} seed {seed}")
    (out_dir / "pictures.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def _shown(raw: bytes) -> Tuple[str, str]:
    """(mime, base64) for the page: a JPEG when Pillow is there (a page of PNGs gets very large), else as it is."""
    try:
        import io

        from PIL import Image
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((1024, 1024))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        return "image/jpeg", base64.b64encode(buf.getvalue()).decode()
    except Exception:       # no Pillow, or not a picture Pillow reads
        return "image/png", base64.b64encode(raw).decode()


_CSS = """
:root{--bg:#fbfaf7;--fg:#1f1f1c;--muted:#6b6a64;--line:#dcdad2;--soft:#ecebe5;--bar:#5682b4}
@media (prefers-color-scheme:dark){:root{--bg:#191917;--fg:#e9e7df;--muted:#a09e95;--line:#34332f;--soft:#262522;
--bar:#7aa3d1}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
main{max-width:1150px;margin:0 auto;padding:24px 16px 60px}h1{font-size:22px;margin:0 0 4px}
p{margin:6px 0;color:var(--muted)}.two{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:18px}
@media (max-width:820px){.two{grid-template-columns:1fr}}img{width:100%;border-radius:8px;border:1px solid var(--line)}
.asked{background:var(--soft);border-radius:8px;padding:10px 12px;font-size:14px;margin-bottom:10px}
.q{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px solid var(--line)}
.q span{flex:1}.q button{min-width:58px}button{font:inherit;padding:7px 12px;border-radius:8px;
border:1px solid var(--line);background:var(--bg);color:var(--fg);cursor:pointer}
button.on{background:var(--bar);color:#fff;border-color:var(--bar)}button:disabled{opacity:.45;cursor:default}
textarea{width:100%;height:180px;font:13px monospace}a{color:var(--bar)}
"""

_JS = """
const DATA = JSON.parse(document.getElementById('data').textContent);
const STORE = 'ai-serve-benchmark-ticks-' + DATA.stamp;
let ticks = {}, now = {};
try { ticks = JSON.parse(localStorage.getItem(STORE) || '{}') } catch (e) {}
const $ = id => document.getElementById(id);
function save() { try { localStorage.setItem(STORE, JSON.stringify(ticks)) } catch (e) {} }
function show() {
  const next = DATA.pictures.find(p => !(p.id in ticks));
  $('count').textContent = Object.keys(ticks).length + ' of ' + DATA.pictures.length + ' pictures';
  $('work').hidden = !next; $('done').hidden = !!next;
  if (!next) {
    const out = JSON.stringify(DATA.pictures.map(p => ({picture: p.id, ticks: ticks[p.id]})), null, 1);
    $('out').value = out;
    $('file').href = URL.createObjectURL(new Blob([out], {type: 'application/json'}));
    return;
  }
  const task = DATA.tasks[next.task];
  now = {};
  $('pic').src = 'data:' + next.mime + ';base64,' + next.b64;
  $('asked').textContent = task.prompt[next.lang] || task.prompt.en;
  const list = $('list'); list.textContent = '';
  for (const c of task.checks) {
    const row = document.createElement('div'); row.className = 'q';
    const q = document.createElement('span'); q.textContent = c.question; row.appendChild(q);
    for (const [label, value] of [['yes', true], ['no', false]]) {
      const b = document.createElement('button'); b.textContent = label;
      b.onclick = () => { now[c.id] = value; for (const x of row.querySelectorAll('button')) x.className = '';
        b.className = 'on'; $('next').disabled = Object.keys(now).length < task.checks.length };
      row.appendChild(b);
    }
    list.appendChild(row);
  }
  $('next').disabled = true;
  $('next').onclick = () => { ticks[next.id] = now; save(); show(); scrollTo(0, 0) };
}
$('again').onclick = () => { ticks = {}; save(); show() };
show();
"""


def sheet(made: Dict[str, Any], folder: Path, seed: int = 1) -> Tuple[str, Dict[str, Any]]:
    """(the page, its key). The page shows one picture at a time in a shuffled order with its list of questions."""
    rng = random.Random(f"kernweiss:pictures:{seed}")
    order = list(made["pictures"])
    rng.shuffle(order)
    names = rng.sample(range(1000, 10000), len(order))             # ids that say nothing about model or order
    key: Dict[str, Any] = {"pictures": {}, "failed": made.get("failed") or {}}
    shown = []
    for n, p in zip(names, order):
        pid = f"x{n}"
        mime, b64 = _shown((Path(folder) / p["file"]).read_bytes())
        key["pictures"][pid] = {"model": p["model"], "task": p["task"], "lang": p.get("lang", "de"),
                                "seed": p["seed"], "file": p["file"]}
        shown.append({"id": pid, "task": p["task"], "lang": p.get("lang", "de"), "mime": mime, "b64": b64})
    data = {"stamp": dt.datetime.now().strftime("%Y%m%d%H%M%S"), "pictures": shown,
            "tasks": {t["id"]: {"prompt": {"de": t["prompt"], **{lg: t["prompt_" + lg] for lg in LANGUAGES if lg != "de"}},
                                "checks": t["checks"]} for t in TASKS}}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    page = ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><title>ai-serve-benchmark: check pictures</title><style>{_CSS}</style><main>"
            "<h1>Is it in the picture?</h1><p>A model drew this from the description. Answer every question with "
            "yes or no – only what is asked, not whether the picture is beautiful. Who drew it is not shown.</p>"
            "<p id=count></p><div id=work class=two><div><img id=pic alt='the picture to check'></div><div>"
            "<div class=asked id=asked></div><div id=list></div><p><button id=next>Next picture</button></p></div>"
            "</div><div id=done hidden><p>Done. Save the ticks and hand them to "
            "<code>python -m ai_serve_benchmark ticks</code>.</p><p><a id=file download='ticks.json'>ticks.json</a>"
            "</p><textarea id=out readonly></textarea><p><button id=again>Start again</button></p></div>"
            f"<script type='application/json' id=data>{blob}</script><script>{_JS}</script></main></html>")
    return page, key


def look(base_url: str, vision_model: str, key: Dict[str, Any], folder: Path,
         transport: runner.Transport = runner.http, api_key: Optional[str] = None,
         progress: Callable[[str], None] = lambda _: None) -> List[Dict[str, Any]]:
    """A vision model answers every picture's list: [{picture, ticks: {check: bool}}], pictures it failed on left out."""
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    tasks = {t["id"]: t for t in TASKS}
    out = []
    for pid, p in key["pictures"].items():
        task = tasks[p["task"]]
        schema = {"type": "object", "additionalProperties": False, "required": [c["id"] for c in task["checks"]],
                  "properties": {c["id"]: {"type": "boolean"} for c in task["checks"]}}
        raw = (Path(folder) / p["file"]).read_bytes()
        questions = "\n".join(f"- {c['id']}: {c['question']}" for c in task["checks"])
        body = {"model": vision_model, "seed": 1, "max_tokens": 400, "chat_template_kwargs": {"enable_thinking": False},
                "messages": [
                    {"role": "system", "content": "Du prüfst ein Bild. Beantworte jede Frage nur nach dem, was im "
                     "Bild wirklich zu sehen ist, mit true (ja) oder false (nein). Im Zweifel false. Antworte nur "
                     "mit dem JSON-Objekt."},
                    {"role": "user", "content": [
                        {"type": "image_url", "image_url": {"url": "data:image/png;base64,"
                                                            + base64.b64encode(raw).decode()}},
                        {"type": "text", "text": questions}]}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "ticks", "strict": True,
                                                                           "schema": schema}}}
        status, answer = transport(base + "/v1/chat/completions", body, headers, runner.TIMEOUT_S)
        content = (((answer.get("choices") or [{}])[0] or {}).get("message") or {}).get("content") if status == 200 else None
        try:
            got = json.loads(content or "")
        except ValueError:
            got = None
        if isinstance(got, dict) and all(isinstance(got.get(c["id"]), bool) for c in task["checks"]):
            out.append({"picture": pid, "ticks": {c["id"]: got[c["id"]] for c in task["checks"]}})
        progress(pid)
    return out


def _valid(key: Dict[str, Any], ticks: List[Dict[str, Any]]) -> Dict[str, Dict[str, bool]]:
    tasks = {t["id"]: [c["id"] for c in t["checks"]] for t in TASKS}
    out = {}
    for t in ticks or []:
        p = key["pictures"].get(t.get("picture")) if isinstance(t, dict) else None
        got = t.get("ticks") if p else None
        if isinstance(got, dict) and all(isinstance(got.get(c), bool) for c in tasks[p["task"]]):
            out[t["picture"]] = {c: got[c] for c in tasks[p["task"]]}
    return out


def count(key: Dict[str, Any], ticks: List[Dict[str, Any]], other: Optional[List[Dict[str, Any]]] = None
          ) -> Dict[str, Any]:
    """Per picture model: questions answered yes of all asked, and per question. With `other` (a second set of
    ticks, e.g. a vision model's): how often the two say the same."""
    mine = _valid(key, ticks)
    models: Dict[str, Dict[str, Any]] = {}
    for pid, got in mine.items():
        p = key["pictures"][pid]
        m = models.setdefault(p["model"] + (f" [{p['lang']}]" if p.get("lang") else ""),
                              {"pictures": 0, "met": 0, "of": 0, "checks": {}})
        m["pictures"] += 1
        for c, yes in got.items():
            one = m["checks"].setdefault(c, {"met": 0, "of": 0})
            one["met"] += yes
            one["of"] += 1
            m["met"] += yes
            m["of"] += 1
    out: Dict[str, Any] = {"models": models, "missing": len(key["pictures"]) - len(mine)}
    if other is not None:
        theirs = _valid(key, other)
        agree: Dict[str, Any] = {"same": 0, "of": 0, "checks": {}}
        for pid in mine.keys() & theirs.keys():
            for c, yes in mine[pid].items():
                one = agree["checks"].setdefault(c, {"same": 0, "of": 0})
                same = yes == theirs[pid][c]
                one["same"] += same
                one["of"] += 1
                agree["same"] += same
                agree["of"] += 1
        out["agreement"] = agree
    return out


def report(c: Dict[str, Any], who: str = "") -> str:
    lines = [f"Questions answered yes{' by ' + who if who else ''} ({c['missing']} picture(s) without ticks):"]
    for m, v in sorted(c["models"].items(), key=lambda kv: -(kv[1]["met"] / max(kv[1]["of"], 1))):
        per = ", ".join(f"{k} {x['met']}/{x['of']}" for k, x in v["checks"].items())
        lines.append(f"  {m:34} {v['met']:>3} of {v['of']:<3} in {v['pictures']} pictures   {per}")
    a = c.get("agreement")
    if a:
        lines.append(f"Both sets of ticks say the same in {a['same']} of {a['of']} answers:")
        lines.append("  " + ", ".join(f"{k} {x['same']}/{x['of']}" for k, x in a["checks"].items()))
    return "\n".join(lines)


def gallery(key: Dict[str, Any], folder: Path, ticks: Dict[str, List[Dict[str, Any]]]) -> str:
    """One page with every picture next to the description it was drawn from and the ticks it got -- from each
    set of ticks given (`{"who ticked": ticks}`), so every count on the results page can be looked up."""
    import html
    e = lambda x: html.escape(str(x), quote=True)      # noqa: E731
    tasks = {t["id"]: t for t in TASKS}
    sets = {who: _valid(key, got) for who, got in ticks.items()}
    out = ["<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
           f"initial-scale=1'><title>ai-serve-benchmark: pictures</title><style>{_CSS}"
           ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px}"
           ".card{border:1px solid var(--line);border-radius:8px;padding:8px;font-size:13px}"
           ".y{color:var(--bar)}.n{color:#b3541e}h2{font-size:18px;margin:30px 0 6px}h3{font-size:15px;margin:18px 0 6px}"
           "table{border-collapse:collapse;margin:8px 0}td,th{padding:4px 9px;border-bottom:1px solid var(--line);"
           "text-align:left;font-size:14px}</style><main><h1>Pictures made by models</h1>"
           "<p>Each picture with the description it was drawn from and, per question, the answer of everyone who "
           "ticked it. Nothing is judged for beauty.</p>"]
    for who, got in ticks.items():
        c = count(key, got)
        out.append(f"<h2>Questions answered yes – ticked by {e(who)}</h2><table><tr><th>Model [version]</th>"
                   "<th>yes</th><th>of</th><th>pictures</th></tr>")
        for m, v in sorted(c["models"].items(), key=lambda kv: -(kv[1]["met"] / max(kv[1]["of"], 1))):
            out.append(f"<tr><td>{e(m)}</td><td>{v['met']}</td><td>{v['of']}</td><td>{v['pictures']}</td></tr>")
        out.append("</table>" + (f"<p>{c['missing']} picture(s) without ticks.</p>" if c["missing"] else ""))
    names = list(ticks)
    for a in range(len(names)):
        for b in range(a + 1, len(names)):
            agree = count(key, ticks[names[a]], ticks[names[b]])["agreement"]
            out.append(f"<p>{e(names[a])} and {e(names[b])} give the same answer in {agree['same']} of "
                       f"{agree['of']} questions: " + ", ".join(f"{e(k)} {x['same']}/{x['of']}"
                                                                for k, x in agree["checks"].items()) + ".</p>")
    groups: Dict[Tuple[str, str, str], List[str]] = {}
    for pid, p in key["pictures"].items():
        groups.setdefault((p["task"], p["model"], p.get("lang", "de")), []).append(pid)
    for task_id, task in tasks.items():
        if not any(g[0] == task_id for g in groups):
            continue
        out.append(f"<h2>{e(task['title'])}</h2><details><summary>The descriptions and the questions</summary>"
                   f"<div class=asked>{e(task['prompt'])}</div><div class=asked>{e(task['prompt_en'])}</div>"
                   "<div class=asked>layout: " + e(json.dumps(task["layout"], ensure_ascii=False)) + "</div>"
                   + "".join(f"<div><b>{e(c['id'])}</b>: {e(c['question'])}</div>" for c in task["checks"])
                   + "</details>")
        for (tid, model, lang), pids in sorted(groups.items()):
            if tid != task_id:
                continue
            out.append(f"<h3>{e(model)} [{e(lang)}]</h3><div class=grid>")
            for pid in sorted(pids, key=lambda x: key["pictures"][x]["seed"]):
                mime, b64 = _shown((Path(folder) / key["pictures"][pid]["file"]).read_bytes())
                rows = []
                for c in task["checks"]:
                    marks = " ".join(f"<span class={'y' if s[pid][c['id']] else 'n'}>{e(who)}: "
                                     f"{'yes' if s[pid][c['id']] else 'no'}</span>"
                                     for who, s in sets.items() if pid in s)
                    rows.append(f"<div><b>{e(c['id'])}</b> {marks or 'not ticked'}</div>")
                out.append(f'<div class=card><img alt="picture" src="data:{mime};base64,{b64}">'
                           f"<div>seed {key['pictures'][pid]['seed']}</div>{''.join(rows)}</div>")
            out.append("</div>")
    return "".join(out) + "</main></html>"
