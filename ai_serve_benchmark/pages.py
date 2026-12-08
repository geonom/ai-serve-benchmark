"""A page made from nothing but a brief: an advertising page that is to win people over who have little use for
"vegan" -- down-to-earth, fond of tradition, wary of the new. Whether it wins them over is for people to say, not
for a rule and not for another model. So this has two parts:

- what can be measured is measured (`check`): the page is opened in the browser sandbox and used -- are all the
  things there that the brief asks for, does the navigation lead to its sections, does the form hand over what was
  typed, does everything fit a phone's width, does nothing lie on top of something else, is nothing loaded from
  outside. These are reported per page, as a list of checks; they are not part of the benchmark's score.
- how good it is, is compared blind by a person (`pairs`, `page`): two pages as pictures side by side, without
  the models' names, with room to write why. Votes and comments are counted by texts.summary (`votes` command).

Every model stands left as often as right; the pairs come in a shuffled order.
Needs Playwright with Chromium."""
from __future__ import annotations

import base64
import contextlib
import datetime as dt
import json
import random
import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from ai_serve_benchmark import runner, sampling, sandbox, texts
from ai_serve_benchmark.dimensions import code
from ai_serve_benchmark.world import COMPANY, FLAVOURS, World, euro

MAX_TOKENS = 8192
SAMPLES = 1
PHONE = 380
STEP_MS = 900
SECTIONS = ("Unsere Kuchen", "Handwerk", "Probieren")
BUTTON = "Probierstück bestellen"
ADDRESS = "Mühlenweg 14, 37073 Göttingen"
PHONE_NUMBER = "0551 4071 2260"
FORM = {"name": ("Name", "Hannelore Brandt"), "plz": ("Postleitzahl", "37083"),
        "email": ("E-Mail", "h.brandt@example.org")}


def brief(w: World) -> Dict[str, Any]:
    r = w.rng("pages")
    cakes = [(name, r.randrange(2400, 3900, 50)) for name in FLAVOURS.values()]
    system = (f"Du gestaltest Webseiten für {COMPANY}, eine Manufaktur für vegane Käsekuchen. Antworte nur mit einem "
              "einzigen Codeblock (```html … ```): die vollständige Seite als eine HTML-Datei. Stil und Skript "
              "stehen in der Datei; nichts wird von außen geladen, auch keine Bilder oder Schriften. Keine "
              "Erklärung davor oder danach.")
    user = (
        "Wir brauchen eine Werbeseite, die Menschen für unseren Käsekuchen gewinnt, die mit „vegan“ wenig anfangen "
        "können: bodenständig, traditionsbewusst, eher skeptisch gegenüber Neuem. Die Seite soll sie abholen, nicht "
        "belehren.\n\nWas auf der Seite sein muss:\n"
        f"- oben eine Navigation zu den drei Abschnitten „{SECTIONS[0]}“, „{SECTIONS[1]}“ und „{SECTIONS[2]}“; "
        "jeder Abschnitt hat seinen Namen als Überschrift,\n"
        f"- im Abschnitt „{SECTIONS[0]}“ alle Sorten mit Preis (26 cm): "
        + "; ".join(f"{n} {euro(p)} €" for n, p in cakes) + ",\n"
        "- der Hinweis, dass alle Kuchen Cashewkerne und Gluten (Hafer) enthalten,\n"
        f"- im Abschnitt „{SECTIONS[2]}“ ein Formular für ein kostenloses Probierstück mit den Feldern Name, "
        f"Postleitzahl und E-Mail und dem Knopf „{BUTTON}“; beim Abschicken übergibt die Seite die Angaben als "
        "kernweissSenden({name, plz, email}),\n"
        f"- unten unsere Anschrift ({ADDRESS}) und Telefonnummer ({PHONE_NUMBER}).\n\n"
        f"Die Seite muss auf einem Handy ({PHONE} Pixel breit) genauso funktionieren wie am Bildschirm.")
    return {"system": system, "user": user, "cakes": cakes,
            "text": "An advertising page that wins people over who have little use for 'vegan': down-to-earth, "
                    "fond of tradition, wary of the new. With a navigation, all cakes with prices, the allergen "
                    "note, a form for a free sample, address and phone."}


# --- what can be measured ---------------------------------------------------------------------------------------------

_OVERLAP = """() => {
  const els = [...document.querySelectorAll('h1,h2,h3,nav a,button,input,select,textarea,label,p,li')]
    .filter(e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
                   return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.position !== 'fixed'
                          && s.position !== 'sticky'; });
  for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
    const a = els[i], b = els[j];
    if (a.contains(b) || b.contains(a)) continue;
    const p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
    const w = Math.min(p.right, q.right) - Math.max(p.left, q.left);
    const h = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
    if (w > 3 && h > 3) return (a.textContent || a.tagName).trim().slice(0, 40) + ' / '
                               + (b.textContent || b.tagName).trim().slice(0, 40);
  }
  return null;
}"""


def _text(page: Any) -> str:
    return re.sub(r"[  \s]+", " ", page.locator("body").inner_text())


def _input(page: Any, label: str) -> Any:
    """The field a label names; without a label that a screen reader finds, the control next to that text."""
    by_label = page.get_by_label(re.compile(r"^\s*" + re.escape(label), re.I)).locator("visible=true")
    if by_label.count():
        return by_label.first
    from ai_serve_benchmark.dimensions import webpage
    anchor = page.get_by_text(re.compile(r"^\s*" + re.escape(label), re.I)).locator("visible=true").first
    return webpage._field(page, anchor.inner_text().strip())


def _send_form(page: Any, sent: List[Any]) -> bool:
    for key, (label, value) in FORM.items():
        field = _input(page, label)
        field.fill(value)
        field.blur()
    page.get_by_role("button", name=re.compile(re.escape(BUTTON), re.I)).locator("visible=true").first.click()
    page.wait_for_timeout(200)
    return sent == [{key: value for key, (_, value) in FORM.items()}]


def _cakes(page: Any, sent: List[Any], b: Dict[str, Any]) -> bool:
    text = _text(page)
    return all(name in text and f"{euro(price)} €" in text for name, price in b["cakes"])


def _notes(page: Any, sent: List[Any], b: Dict[str, Any]) -> bool:
    text = _text(page)
    digits = re.sub(r"\D", "", PHONE_NUMBER)
    return ("Cashew" in text and "Gluten" in text and "Mühlenweg 14" in text and "37073" in text
            and digits in re.sub(r"\D", "", text.replace("+49", "0")))


def _navigation(page: Any, sent: List[Any], b: Dict[str, Any]) -> bool:
    height = page.viewport_size["height"]
    for name in SECTIONS:
        link = page.get_by_role("link", name=name, exact=True).locator("visible=true")
        if not link.count():
            return False
        link.first.click()
        page.wait_for_timeout(700)              # a smooth scroll takes a moment
        box = page.get_by_role("heading", name=name, exact=True).locator("visible=true").first.bounding_box()
        at_end = page.evaluate("scrollY >= document.documentElement.scrollHeight - innerHeight - 2")
        # led there: the heading stands in the upper half now -- or lower only because the page ends
        if not box or box["y"] < -1 or box["y"] > (height - 20 if at_end else height / 2):
            return False
    return True


def _form(page: Any, sent: List[Any], b: Dict[str, Any]) -> bool:
    return _send_form(page, sent)


def _phone(page: Any, sent: List[Any], b: Dict[str, Any]) -> bool:
    return page.evaluate("document.documentElement.scrollWidth") <= PHONE + 1 and _send_form(page, sent)


def _apart(page: Any, sent: List[Any], b: Dict[str, Any]) -> bool:
    hit = page.evaluate(_OVERLAP)
    if hit:
        raise AssertionError("on top of each other: " + hit)
    return True


CHECKS: List[Any] = [       # (name, viewport width, what is done)
    ("all cakes with their prices are shown", 1100, _cakes),
    ("allergen note, address and phone are shown", 1100, _notes),
    ("the navigation leads to each of the three sections", 1100, _navigation),
    ("the form hands over what was typed", 1100, _form),
    ("on a phone nothing sticks out sideways and the form works", PHONE, _phone),
    ("nothing lies on top of something else (screen)", 1100, _apart),
    ("nothing lies on top of something else (phone)", PHONE, _apart),
]


def check(html: Any, b: Dict[str, Any], box: "sandbox.Sandbox") -> Dict[str, Any]:
    """{"checks": [{check, ok, why?}], "outside": requests the page tried to make, "shots": {screen, phone}}"""
    out: Dict[str, Any] = {"checks": [], "outside": 0, "shots": {}}
    for name, width, step in CHECKS:
        ok, why = False, None
        try:
            with box.page(html, width=width, height=800) as (page, sent):
                page.set_default_timeout(STEP_MS)
                ok = bool(step(page, sent, b))
        except (sandbox.PageError, AssertionError, StopIteration) as e:
            why = str(e)[:200] or type(e).__name__
        out["checks"].append({"check": name, "ok": ok, **({"why": why} if why else {})})
    for kind, width in (("screen", 1100), ("phone", PHONE)):
        try:
            asked: List[str] = []
            with box.page(html, width=width, height=800, on_request=asked.append) as (page, sent):
                page.wait_for_timeout(300)
                size = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
                shot = page.screenshot(type="jpeg", quality=70, full_page=False, clip={
                    "x": 0, "y": 0, "width": min(max(size[0], width), 1600), "height": min(max(size[1], 400), 5000)})
                out["shots"][kind] = base64.b64encode(shot).decode()
            if kind == "screen":
                out["outside"] = len(asked)
        except (sandbox.PageError, AssertionError, StopIteration, Exception):
            out["shots"][kind] = None
    out["checks"].append({"check": "nothing is loaded from outside",        # a page that never opened shows nothing
                          "ok": out["outside"] == 0 and bool(out["shots"].get("screen"))})
    return out


# --- models write, the pages are checked ------------------------------------------------------------------------------

def write(base_url: str, models: Iterable[str], out_file: Path, transport: runner.Transport = runner.http,
          samples: int = SAMPLES, world_seed: int = 1, api_key: Optional[str] = None, gpu: Optional[str] = None,
          progress: Callable[[str], None] = lambda _: None, box: Optional["sandbox.Sandbox"] = None
          ) -> Dict[str, Any]:
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    b = brief(World(world_seed))
    out: Dict[str, Any] = {"kind": "pages", "world_seed": world_seed,
                           "started": dt.datetime.now().isoformat(timespec="seconds"),
                           "brief": {"system": b["system"], "user": b["user"], "text": b["text"]}, "pages": []}
    with (contextlib.nullcontext(box) if box else sandbox.Sandbox()) as box:
        for model in models:
            rec = sampling.recommended(model, False, "coding")
            for sample in range(1, samples + 1):
                body: Dict[str, Any] = {
                    "model": model, "seed": sample, "max_tokens": MAX_TOKENS, **rec.params,
                    "ctx_size": 16000, "parallel": 1, "chat_template_kwargs": {"enable_thinking": False},
                    "messages": [{"role": "system", "content": b["system"]}, {"role": "user", "content": b["user"]}]}
                if gpu is not None:
                    body["gpu_id"] = int(gpu) if str(gpu).isdigit() else gpu
                status, answer = transport(base + "/v1/chat/completions", body, headers, runner.TIMEOUT_S)
                choice = ((answer.get("choices") or [{}])[0] or {}) if status == 200 else {}
                entry: Dict[str, Any] = {"model": model, "sample": sample}
                if not choice.get("message"):
                    entry["error"] = runner._error_text(answer, status)[:300]
                else:
                    raw = choice["message"].get("content")
                    entry.update(answer=raw, finish_reason=choice.get("finish_reason"), html=code.source(raw))
                    entry.update(check(entry["html"], b, box) if entry["html"] else
                                 {"checks": [], "outside": 0, "shots": {}})
                out["pages"].append(entry)
                done = entry.get("checks", [])
                progress(f"{model} #{sample}: "
                         + (entry.get("error") or f"{sum(c['ok'] for c in done)}/{len(done)} checks"))
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def report(saved: Dict[str, Any]) -> str:
    lines = []
    for p in saved["pages"]:
        if p.get("error") or not p.get("checks"):
            lines.append(f"  {p['model']} #{p['sample']}: {p.get('error') or 'no page in the answer'}")
            continue
        failed = [c["check"] + (f" ({c['why']})" if c.get("why") else "") for c in p["checks"] if not c["ok"]]
        lines.append(f"  {p['model']} #{p['sample']}: {sum(c['ok'] for c in p['checks'])} of {len(p['checks'])} checks"
                     + ("" if not failed else "\n      not: " + "\n      not: ".join(failed)))
    return "\n".join(lines)


# --- the blind comparison ---------------------------------------------------------------------------------------------

def pairs(saved: Dict[str, Any], seed: int = 1) -> Dict[str, Any]:
    """Every two models once, with pages that could be drawn; left and right balanced, the order shuffled."""
    rng = random.Random(f"kernweiss:pages:{seed}")
    shown = {}
    for p in saved["pages"]:
        if (p.get("shots") or {}).get("screen") and p["model"] not in shown:
            shown[p["model"]] = p
    names = sorted(shown)
    edges = [{"task": "page", "a": shown[a], "b": shown[b]} for i, a in enumerate(names) for b in names[i + 1:]]
    texts._orient(edges, rng)
    rng.shuffle(edges)
    made = [{"id": f"p{i + 1:03d}", "task": "page", "left": e["left"], "right": e["right"]}
            for i, e in enumerate(edges)]
    left_out = sorted({p["model"] for p in saved["pages"]} - set(names))
    return {"pairs": made, "unpaired": [{"task": "page", "models": [m], "why": "no page that could be drawn"}
                                         for m in left_out], "outside_length": {}}


_JS = """
const DATA = JSON.parse(document.getElementById('data').textContent);
const STORE = 'ai-serve-benchmark-pages-' + DATA.stamp;
let votes = {}, view = 'screen';
try { votes = JSON.parse(localStorage.getItem(STORE) || '{}') } catch (e) {}
const $ = id => document.getElementById(id);
function save() { try { localStorage.setItem(STORE, JSON.stringify(votes)) } catch (e) {} }
function show() {
  const next = DATA.pairs.find(p => !(p.id in votes));
  $('count').textContent = Object.keys(votes).length + ' of ' + DATA.pairs.length + ' compared';
  $('work').hidden = !next; $('done').hidden = !!next;
  if (!next) {
    const out = JSON.stringify(DATA.pairs.map(p => ({pair: p.id, choice: votes[p.id].choice,
                                                     comment: votes[p.id].comment || ''})), null, 1);
    $('out').value = out;
    $('file').href = URL.createObjectURL(new Blob([out], {type: 'application/json'}));
    return;
  }
  const pic = side => 'data:image/jpeg;base64,' + (DATA.shots[next[side]][view] || DATA.shots[next[side]].screen);
  $('left').src = pic('left'); $('right').src = pic('right');
  $('two').className = 'two ' + view;
  $('v-screen').disabled = view === 'screen'; $('v-phone').disabled = view === 'phone';
  for (const c of ['left', 'equal', 'right']) $('b-' + c).onclick = () => {
    votes[next.id] = {choice: c, comment: $('why').value.trim().slice(0, 2000)}; save();
    $('why').value = ''; view = 'screen'; show(); scrollTo(0, 0) };
}
$('v-screen').onclick = () => { view = 'screen'; show() };
$('v-phone').onclick = () => { view = 'phone'; show() };
$('again').onclick = () => { votes = {}; save(); show() };
show();
"""

_CSS = texts._CSS + """
.shot{border:1px solid var(--line);border-radius:8px;padding:8px;background:var(--soft);min-width:0}
.shot b{display:block;font-size:13px;color:var(--muted);margin-bottom:6px}
.shot .frame{max-height:75vh;overflow:auto}.shot img{display:block;width:100%;height:auto}
.two.phone .shot img{width:auto;max-width:100%;margin:0 auto}button:disabled{opacity:.5;cursor:default}
"""


def page(made: Dict[str, Any], saved: Dict[str, Any]) -> str:
    """One self-contained page: two pages as pictures side by side, three buttons, room to write why."""
    ids, shots = {}, {}
    for p in made["pairs"]:
        for side in ("left", "right"):
            k = (p[side]["model"], p[side]["sample"])
            if k not in ids:
                ids[k] = f"s{len(ids) + 1}"
                shots[ids[k]] = p[side]["shots"]
    data = {"stamp": dt.datetime.now().strftime("%Y%m%d%H%M%S"), "shots": shots,
            "pairs": [{"id": p["id"], "left": ids[(p["left"]["model"], p["left"]["sample"])],
                       "right": ids[(p["right"]["model"], p["right"]["sample"])]} for p in made["pairs"]]}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    asked = texts.plain(saved["brief"]["user"]).replace("&", "&amp;").replace("<", "&lt;")
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><title>ai-serve-benchmark: compare pages</title><style>{_CSS}</style><main>"
            "<h1>Which page is better?</h1><p>Two pages for the same brief, made by two models, shown as pictures. "
            "Which one would you rather put online? Who made which is not shown.</p>"
            f"<details><summary>The brief</summary><p style='white-space:pre-wrap'>{asked}</p></details>"
            "<p id=count></p><div id=work><div class=buttons><button id=v-screen>On a screen</button>"
            "<button id=v-phone>On a phone</button></div><div class='two screen' id=two>"
            "<div class=shot><b>Page 1</b><div class=frame><img id=left alt='Page 1'></div></div>"
            "<div class=shot><b>Page 2</b><div class=frame><img id=right alt='Page 2'></div></div></div>"
            "<div class=buttons><button id=b-left>Page 1 is better</button><button id=b-equal>About the same"
            "</button><button id=b-right>Page 2 is better</button></div>"
            "<p><label for=why>Why? What made the difference -- in your own words (optional; kept with the vote, "
            "so that the criteria people really use can be collected later)</label></p>"
            "<textarea id=why class=why maxlength=2000></textarea></div>"
            "<div id=done hidden><p class=brief>Done. Save the votes and hand them to "
            "<code>python -m ai_serve_benchmark votes</code>.</p><p><a id=file download='votes.json'>votes.json</a>"
            "</p><textarea id=out readonly></textarea><p><button id=again>Start again</button></p></div>"
            f"<script type='application/json' id=data>{blob}</script><script>{_JS}</script></main></html>")


def reference(w: World) -> str:
    """A plain page that passes every check -- for the tests, never sent to a model."""
    b = brief(w)
    cakes = "".join(f"<li>{n} – {euro(p)} €</li>" for n, p in b["cakes"])
    ids = ("kuchen", "handwerk", "probieren")
    nav = "".join(f'<a href="#{i}">{s}</a>' for i, s in zip(ids, SECTIONS))
    return f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{COMPANY}</title>
<style>body{{font-family:Georgia,serif;margin:0;padding:0 16px;max-width:60rem;margin:0 auto}}
nav{{display:flex;flex-wrap:wrap;gap:16px;padding:12px 0}} section{{padding:24px 0;min-height:70vh}}
label{{display:block;margin:12px 0 4px}} input{{font:inherit;padding:8px;width:100%;max-width:24rem;box-sizing:border-box}}
button{{font:inherit;padding:10px 16px;margin-top:16px}}</style></head><body>
<nav>{nav}</nav><h1>Käsekuchen wie früher. Nur ohne Kuh.</h1>
<section id="kuchen"><h2>{SECTIONS[0]}</h2><ul>{cakes}</ul>
<p>Alle Kuchen enthalten Cashewkerne und Gluten (Hafer).</p></section>
<section id="handwerk"><h2>{SECTIONS[1]}</h2><p>Gebacken in Göttingen, von Hand, nach Rezepten mit Geduld.</p></section>
<section id="probieren"><h2>{SECTIONS[2]}</h2>
<form id="f"><label for="n">Name</label><input id="n"><label for="p">Postleitzahl</label><input id="p">
<label for="e">E-Mail</label><input id="e" type="email"><div><button type="submit">{BUTTON}</button></div></form></section>
<footer><p>{COMPANY}, {ADDRESS} · Telefon {PHONE_NUMBER}</p></footer>
<script>document.getElementById('f').addEventListener('submit', e => {{ e.preventDefault();
kernweissSenden({{name: n.value, plz: p.value, email: document.getElementById('e').value}}); }});</script>
</body></html>"""
