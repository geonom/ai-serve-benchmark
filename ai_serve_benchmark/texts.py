"""Texts written for people -- a newsletter, a reply to a complaint, a card for the café, a reminder -- are not
scored by a rule and not by another model. Models write them (`write`), and a person compares two texts at a time
without knowing who wrote which (`pairs`, `page`); the votes are counted afterwards (`summary`).

Against the two biases that spoil such comparisons:
- length: every task names a length. Only texts inside it are compared, and the two texts of a pair differ by at
  most MAX_LENGTH_GAP of the longer one. Texts outside are counted per model and not shown.
- position: over all pairs every model stands left as often as right (one apart at most), and the pairs come in a
  shuffled order. The summary shows how often the rater chose left and right.
The page holds no model name; which pair was which is in a separate key file. Texts are shown as plain text.

With every vote the rater may write why (`comment`). The comments are kept with the votes and listed by the
summary with the pair they belong to -- raw material for finding out later which criteria people really use."""
from __future__ import annotations

import datetime as dt
import json
import random
import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from ai_serve_benchmark import runner, sampling
from ai_serve_benchmark.world import CERTIFICATES, COMPANY, FLAVOURS, PACKAGING, World

MAX_LENGTH_GAP = 0.10
MAX_TOKENS = 700
SAMPLES = 2             # texts per model and task: more to choose from when pairing by length
CHOICES = ("left", "right", "equal")


def words(text: str) -> int:
    return len([w for w in text.split() if any(ch.isalnum() for ch in w)])


def plain(text: str) -> str:
    """Markdown marks taken out and blank lines evened: the way a text is formatted should not tell who wrote it."""
    lines = [re.sub(r"^\s*(#+|[-*•]|\d+[.)])\s+", "", line).rstrip() for line in text.strip().splitlines()]
    out = re.sub(r"[*`_]{1,3}", "", "\n".join(lines))
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def tasks(w: World) -> List[Dict[str, Any]]:
    lo, hi = 80, 120
    length = f"Schreibe {lo} bis {hi} Wörter, nur den Text selbst, ohne Überschrift, ohne Formatierung."
    who = (f"Du schreibst für {COMPANY}, eine Manufaktur für vegane Käsekuchen, die Konditoreien beliefert. "
           f"{w.today_line()}")
    r = w.rng("texts")
    start = w.day(r.randrange(14, 22))
    c, order = w.customer("texts_reply"), w.order_number("texts_reply")
    n, replace = r.choice((2, 3)), w.day(r.randrange(2, 5))
    b, boxes, back = w.customer("texts_boxes"), r.choice((4, 6, 9)), w.day(r.randrange(8, 13))
    made = [
        ("newsletter", "Newsletter an Konditoreien: eine neue Sorte",
         f"Schreibe den Text für unseren Newsletter an die Konditoreien: Ab dem {w.date_long(start)} gibt es die "
         f"neue Sorte {FLAVOURS['mango_maracuja']} in 16, 20 und 26 cm. Der Boden ist wie bei allen Sorten aus "
         f"Hafer und Mandeln, die Creme auf Cashewbasis. Bestellt wird wie immer über den Webshop."),
        ("reply", "Antwort auf eine Reklamation",
         f"Schreibe die Antwort an {c.contact} von {c.name}. Sie hat gemeldet, dass in der Lieferung {order} {n} "
         f"Kuchen eingedrückt ankamen. Wir entschuldigen uns, liefern am {w.date_long(replace)} kostenlos Ersatz "
         f"und holen dabei die beschädigten Kuchen ab. Die {PACKAGING['transportkiste_6']} dieser Tour prüfen wir."),
        ("card", "Ein Aufsteller im Café für die Gäste",
         f"Schreibe den Text für einen kleinen Aufsteller, den Konditoreien neben unseren {FLAVOURS['klassik']}-"
         f"Kuchen stellen. Er richtet sich an die Gäste: Der Kuchen ist vegan, die Creme aus Cashewkernen, der "
         f"Boden aus Hafer und Mandeln; er enthält also Nüsse und Hafer. Wir haben das {CERTIFICATES['vegan']}."),
        ("deposit", "Erinnerung an ausstehende Mehrweg-Boxen",
         f"Schreibe eine Mail an {b.contact} von {b.name}: Aus den letzten Lieferungen sind noch {boxes} "
         f"{PACKAGING['mehrweg_kuehlbox']}en bei ihnen. Bitte bis zum {w.date_long(back)} dem Fahrer mitgeben; "
         f"danach berechnen wir das Pfand von 25 Euro je Box. Freundlich, aber deutlich."),
    ]
    return [{"id": i, "brief": brief, "system": who, "prompt": f"{prompt}\n\n{length}", "min_words": lo,
             "max_words": hi} for i, brief, prompt in made]


# --- writing ----------------------------------------------------------------------------------------------------------

def write(base_url: str, models: Iterable[str], out_file: Path, transport: runner.Transport = runner.http,
          samples: int = SAMPLES, world_seed: int = 1, api_key: Optional[str] = None,
          progress: Callable[[str], None] = lambda _: None) -> Dict[str, Any]:
    """Every model writes every task `samples` times (thinking off, the maker's sampling). Saved to `out_file`."""
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    out: Dict[str, Any] = {"world_seed": world_seed, "started": dt.datetime.now().isoformat(timespec="seconds"),
                           "texts": [], "failed": {}}
    for model in models:
        params = sampling.recommended(model, False, "general").params
        for task in tasks(World(world_seed)):
            for seed in range(1, samples + 1):
                body = {"model": model, "seed": seed, "max_tokens": MAX_TOKENS, **params,
                        "chat_template_kwargs": {"enable_thinking": False},
                        "messages": [{"role": "system", "content": task["system"]},
                                     {"role": "user", "content": task["prompt"]}]}
                status, answer = transport(base + "/v1/chat/completions", body, headers, runner.TIMEOUT_S)
                choice = ((answer.get("choices") or [{}])[0] or {}) if status == 200 else {}
                content = (choice.get("message") or {}).get("content")
                if not isinstance(content, str) or not content.strip():
                    out["failed"][model] = out["failed"].get(model, 0) + 1
                    continue
                out["texts"].append({"task": task["id"], "model": model, "sample": seed, "text": content,
                                     "words": words(plain(content)), "finish_reason": choice.get("finish_reason")})
            progress(f"{model}: {task['id']}")
    Path(out_file).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# --- pairing ----------------------------------------------------------------------------------------------------------

def _orient(edges: List[Dict[str, Any]], rng: random.Random) -> None:
    """Sets every pair's sides so that each model stands left as often as right, one apart at most: walk the pairs
    as closed tours (an extra node joins the models with an odd number of pairs) and take each in walking order."""
    odd: Dict[str, int] = {}
    for e in edges:
        for m in (e["a"]["model"], e["b"]["model"]):
            odd[m] = odd.get(m, 0) + 1
    links = [(e["a"]["model"], e["b"]["model"], e) for e in edges]
    links += [(m, None, None) for m in sorted(odd) if odd[m] % 2]
    at: Dict[Any, List[int]] = {}
    for i, (x, y, _) in enumerate(links):
        at.setdefault(x, []).append(i)
        at.setdefault(y, []).append(i)
    for ids in at.values():
        rng.shuffle(ids)
    used = [False] * len(links)
    for start in sorted(at, key=lambda k: (k is None, str(k))):
        stack = [(start, -1)]
        while stack:
            node, _ = stack[-1]
            while at[node] and used[at[node][-1]]:
                at[node].pop()
            if not at[node]:
                stack.pop()
                continue
            i = at[node].pop()
            used[i] = True
            x, y, e = links[i]
            other = y if node == x else x
            if e is not None:       # walked from `node` to `other`: `node` stands left
                first = e["a"] if e["a"]["model"] == node else e["b"]
                e["left"], e["right"] = first, (e["b"] if first is e["a"] else e["a"])
            stack.append((other, i))


def pairs(texts: List[Dict[str, Any]], task_list: List[Dict[str, Any]], seed: int = 1) -> Dict[str, Any]:
    rng = random.Random(f"kernweiss:texts:{seed}")
    outside: Dict[str, int] = {}
    edges: List[Dict[str, Any]] = []
    unpaired: List[Dict[str, Any]] = []
    for task in task_list:
        by_model: Dict[str, List[Dict[str, Any]]] = {}
        for t in texts:
            if t["task"] != task["id"]:
                continue
            shown = dict(t, text=plain(t["text"]))
            if task["min_words"] <= words(shown["text"]) <= task["max_words"]:
                by_model.setdefault(t["model"], []).append(shown)
            else:
                outside[t["model"]] = outside.get(t["model"], 0) + 1
        names = sorted(by_model)
        for i, m1 in enumerate(names):
            for m2 in names[i + 1:]:
                gap, a, b = min(((abs(words(x["text"]) - words(y["text"])) / max(words(x["text"]), words(y["text"])),
                                  x, y) for x in by_model[m1] for y in by_model[m2]),
                                key=lambda g: (g[0], g[1]["sample"], g[2]["sample"]))
                if gap > MAX_LENGTH_GAP:
                    unpaired.append({"task": task["id"], "models": [m1, m2], "why": "lengths too far apart"})
                else:
                    edges.append({"task": task["id"], "a": a, "b": b})
    _orient(edges, rng)
    rng.shuffle(edges)
    made = [{"id": f"p{i + 1:03d}", "task": e["task"], "left": e["left"], "right": e["right"]}
            for i, e in enumerate(edges)]
    return {"pairs": made, "unpaired": unpaired, "outside_length": outside}


def key(made: Dict[str, Any]) -> Dict[str, Any]:
    return {"pairs": {p["id"]: {"left": p["left"]["model"], "right": p["right"]["model"], "task": p["task"]}
                      for p in made["pairs"]},
            "unpaired": made["unpaired"], "outside_length": made["outside_length"]}


# --- the page ---------------------------------------------------------------------------------------------------------

_CSS = """
:root{--bg:#fbfaf7;--fg:#1f1f1c;--muted:#6b6a64;--line:#dcdad2;--soft:#ecebe5;--bar:#5682b4}
@media (prefers-color-scheme:dark){:root{--bg:#191917;--fg:#e9e7df;--muted:#a09e95;--line:#34332f;--soft:#262522;
--bar:#7aa3d1}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px 16px 60px}h1{font-size:22px;margin:0 0 4px}
p{margin:6px 0;color:var(--muted)}.brief{color:var(--fg);font-weight:600;margin-top:18px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:12px 0}
@media (max-width:760px){.two{grid-template-columns:1fr}}
.text{border:1px solid var(--line);border-radius:8px;padding:14px;white-space:pre-wrap;background:var(--soft)}
.text b{display:block;font-size:13px;color:var(--muted);margin-bottom:6px}
.buttons{display:flex;gap:10px;flex-wrap:wrap}button{font:inherit;padding:9px 16px;border-radius:8px;
border:1px solid var(--line);background:var(--bg);color:var(--fg);cursor:pointer}button:hover{border-color:var(--bar)}
textarea{width:100%;height:180px;font:13px monospace}textarea.why{height:90px;font:inherit;padding:8px;
border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--fg)}label{color:var(--muted)}a{color:var(--bar)}
"""

_JS = """
const DATA = JSON.parse(document.getElementById('data').textContent);
const STORE = 'ai-serve-benchmark-votes-' + DATA.stamp;
let votes = {};
try { votes = JSON.parse(localStorage.getItem(STORE) || '{}') } catch (e) {}
const $ = id => document.getElementById(id);
const choice = v => (v && typeof v === 'object') ? v.choice : v;     // votes saved before comments existed
function save() { try { localStorage.setItem(STORE, JSON.stringify(votes)) } catch (e) {} }
function show() {
  const next = DATA.pairs.find(p => !(p.id in votes));
  $('count').textContent = Object.keys(votes).length + ' of ' + DATA.pairs.length + ' compared';
  $('work').hidden = !next; $('done').hidden = !!next;
  if (!next) {
    const out = JSON.stringify(DATA.pairs.map(p => ({pair: p.id, choice: choice(votes[p.id]),
                                                     comment: (votes[p.id] || {}).comment || ''})), null, 1);
    $('out').value = out;
    $('file').href = URL.createObjectURL(new Blob([out], {type: 'application/json'}));
    return;
  }
  $('brief').textContent = DATA.briefs[next.task];
  $('left').textContent = next.left; $('right').textContent = next.right;
  $('why').value = '';
  for (const c of ['left', 'equal', 'right']) $('b-' + c).onclick = () => {
    votes[next.id] = {choice: c, comment: $('why').value.trim().slice(0, 2000)}; save(); show(); scrollTo(0, 0) };
}
$('again').onclick = () => { votes = {}; save(); show() };
show();
"""


def page(made: Dict[str, Any], task_list: List[Dict[str, Any]]) -> str:
    """One self-contained page: two texts side by side, three buttons, the votes as a file at the end."""
    data = {"stamp": dt.datetime.now().strftime("%Y%m%d%H%M%S"),
            "briefs": {t["id"]: t["brief"] for t in task_list},
            "pairs": [{"id": p["id"], "task": p["task"], "left": p["left"]["text"], "right": p["right"]["text"]}
                      for p in made["pairs"]]}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><title>ai-serve-benchmark: compare texts</title><style>{_CSS}</style><main>"
            "<h1>Which text is better?</h1><p>Two texts for the same task, written by two models. Which one would "
            "you rather send? The length is about the same on purpose; who wrote which is not shown.</p>"
            "<p id=count></p><div id=work><p class=brief id=brief></p><div class=two>"
            "<div class=text><b>Text 1</b><span id=left></span></div>"
            "<div class=text><b>Text 2</b><span id=right></span></div></div><div class=buttons>"
            "<button id=b-left>Text 1 is better</button><button id=b-equal>About the same</button>"
            "<button id=b-right>Text 2 is better</button></div>"
            "<p><label for=why>Why? What made the difference -- in your own words (optional; kept with the "
            "vote, so that the criteria people really use can be collected later)</label></p>"
            "<textarea id=why class=why maxlength=2000></textarea></div>"
            "<div id=done hidden><p class=brief>Done. Save the votes and hand them to "
            "<code>python -m ai_serve_benchmark votes</code>.</p><p><a id=file download='votes.json'>votes.json</a>"
            "</p><textarea id=out readonly></textarea><p><button id=again>Start again</button></p></div>"
            f"<script type='application/json' id=data>{blob}</script><script>{_JS}</script></main></html>")


# --- counting ---------------------------------------------------------------------------------------------------------

def summary(key_file: Dict[str, Any], votes: List[Dict[str, Any]]) -> Dict[str, Any]:
    known = key_file["pairs"]
    models: Dict[str, Dict[str, int]] = {}
    for p in known.values():
        for m in (p["left"], p["right"]):
            models.setdefault(m, {"better": 0, "worse": 0, "equal": 0, "compared": 0})
    seen: Dict[str, str] = {}
    said: Dict[str, str] = {}
    for v in votes:
        if isinstance(v, dict) and v.get("pair") in known and v.get("choice") in CHOICES:
            seen[v["pair"]] = v["choice"]
            said[v["pair"]] = v["comment"].strip()[:2000] if isinstance(v.get("comment"), str) else ""
    for pid, choice in seen.items():
        left, right = models[known[pid]["left"]], models[known[pid]["right"]]
        left["compared"] += 1
        right["compared"] += 1
        if choice == "equal":
            left["equal"] += 1
            right["equal"] += 1
        else:
            (left if choice == "left" else right)["better"] += 1
            (right if choice == "left" else left)["worse"] += 1
    comments = [{"pair": pid, "task": known[pid]["task"], "choice": seen[pid], "comment": text,
                 "better": None if seen[pid] == "equal" else known[pid][seen[pid]],
                 "worse": None if seen[pid] == "equal" else known[pid]["right" if seen[pid] == "left" else "left"]}
                for pid, text in sorted(said.items()) if text]
    return {"models": models, "votes": len(seen), "missing": len(known) - len(seen), "comments": comments,
            "left_chosen": sum(c == "left" for c in seen.values()),
            "right_chosen": sum(c == "right" for c in seen.values())}


def report(s: Dict[str, Any], key_file: Dict[str, Any]) -> str:
    lines = [f"{s['votes']} pairs compared, {s['missing']} not yet. Chosen: left {s['left_chosen']}, right "
             f"{s['right_chosen']}, about the same {s['votes'] - s['left_chosen'] - s['right_chosen']}."]
    for m, c in sorted(s["models"].items(), key=lambda kv: -(kv[1]["better"] - kv[1]["worse"])):
        lines.append(f"  {m:40} better {c['better']:>2}   about the same {c['equal']:>2}   worse {c['worse']:>2}   "
                     f"of {c['compared']}")
    for m, n in sorted((key_file.get("outside_length") or {}).items()):
        lines.append(f"  {m}: {n} text(s) outside the length asked for, not compared")
    for u in key_file.get("unpaired") or []:
        lines.append(f"  no pair for {' / '.join(u['models'])} on {u['task']}: {u['why']}")
    if s.get("comments"):
        lines.append("What the rater wrote:")
        for c in s["comments"]:
            who = "about the same" if not c["better"] else f"{c['better']} over {c['worse']}"
            lines.append(f"  {c['pair']} ({c['task']}; {who}): {c['comment']}")
    return "\n".join(lines)

