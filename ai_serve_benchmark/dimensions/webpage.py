"""Rebuilding a web page (IT): the shop's old order form and a list of wishes -- what people who use it want, not
how to build it. The answer is the whole new page as one HTML file. It is opened in the browser sandbox
(sandbox.Sandbox.page) and used like a person would: typed into, clicked, tabbed through, looked at on a phone's
width. A level is solved when every one of its checks passes; what the page looks like is not judged.

One task, six depths; a depth keeps every wish of the depths below:
1 the sum is right at once, without a click; 2 nothing is sent without a delivery day, and the cursor goes to that
field; 3 on a phone's width nothing sticks out sideways; 4 the whole order can be placed without a mouse and every
field has a label a screen reader finds; 5 a limit per flavour and no empty order; 6 a confirmation with the sum,
the form empty again, no double order from a double click, and nothing typed is lost when sending fails.

How a check finds things without prescribing the page's structure: a field is the form control that a label
with its name (the flavour, "Liefertag") points to, or else the one next to the visible text with that name -- the
text may say more than the name; the button is the one named like the old one. What the page hands to
`kernweissSenden(...)` -- the one technical thing that must stay -- is compared exactly.

Needs Playwright with Chromium; without it the dimension is skipped."""
from __future__ import annotations

import datetime as dt
import json
import re
from typing import Any, Dict, List

from ai_serve_benchmark import lang, sandbox
from ai_serve_benchmark.dimensions import code
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import COMPANY, FLAVOURS, World, euro

ID = "webpage"
TITLE = "Webseite umbauen"
SAMPLING_TASK = "coding"
SCHEMA: Dict[str, Any] = {}     # no answer schema: the answer is the page's source
MAX_TOKENS = 16384             # the whole answer is source; with thinking 8192 cut most of it (2026-12-07)
DEPTHS = (2, 4, 6)
STEPS = ("leicht: die Summe stimmt sofort, und ohne Liefertag wird nichts abgeschickt",
         "mittel: dazu passt die Seite auf ein Handy, lässt sich ohne Maus bedienen, und jedes Feld ist beschriftet",
         "schwer: dazu eine Obergrenze je Sorte, keine leere Bestellung, eine Bestätigung mit Summe, kein doppeltes "
         "Bestellen, und nichts Eingegebenes geht verloren")
PHONE = 380                     # px
STEP_MS = 900                   # how long a check waits for something on the page


def available() -> str:
    return sandbox.available()


def system(w: World) -> str:
    return (f"Du betreust den Webshop von {COMPANY}, einer Manufaktur für vegane Käsekuchen. Du bekommst eine Seite "
            "des Shops und eine Liste von Wünschen. Baue die Seite so um, dass alle Wünsche erfüllt sind. Antworte "
            "nur mit einem einzigen Codeblock (```html … ```): die vollständige neue Seite als eine HTML-Datei. "
            "Stil und Skript stehen in der Datei; nichts wird nachgeladen. Keine Erklärung davor oder danach.")


def _case(w: World, seed: int) -> Dict[str, Any]:
    r = w.rng(f"webpage:{seed}")
    customer = r.choice(w.customers)
    names = r.sample(list(FLAVOURS.values()), 4)
    while True:
        prices = [r.randrange(1500, 3200, 50) for _ in names]
        first, second = r.sample(range(4), 2)
        n1, n2, n3 = r.randrange(2, 9), r.randrange(2, 9), r.randrange(2, 9)
        sums = {n1 * prices[first], n1 * prices[first] + n2 * prices[second],
                n3 * prices[first] + n2 * prices[second]}
        if len(sums) == 3 and not sums & set(prices) and n1 != n3:        # every sum is told from every other figure
            break
    return {"customer": customer.name, "number": customer.number, "names": names, "prices": prices,
            "max": r.choice((12, 18, 24, 30)), "day": w.day(7 + r.randrange(0, 12)),
            "first": first, "second": second, "n1": n1, "n2": n2, "n3": n3}


def gbp(cents: int) -> str:
    """Pence as the English page writes pounds: 1,284.50 (without the sign)."""
    return f"{cents / 100:,.2f}"


def original(case: Dict[str, Any]) -> str:
    """The page as it is today: a fixed-width table, fields without labels, a sum only on a click, buttons that
    are no buttons, and it sends whatever stands there."""
    if lang.LANG == "en":
        return _original_en(case)
    rows = "\n".join(f'<tr><td>{n}</td><td>{euro(p)} €</td><td><input type="text" id="s{i}" size="4"></td></tr>'
                     for i, (n, p) in enumerate(zip(case["names"], case["prices"])))
    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><title>{COMPANY} – Bestellung</title>
<style>
body {{ font-family: Arial; width: 960px; margin: 0 auto; }}
table {{ width: 960px; }} td {{ padding: 6px; }}
.knopf {{ background: #888; color: #fff; padding: 8px; width: 220px; cursor: pointer; display: inline-block; }}
</style></head><body>
<h1>Bestellung für {case["customer"]} ({case["number"]})</h1>
<table>
<tr><td>Sorte</td><td>Preis je Stück</td><td>Stück</td></tr>
{rows}
</table>
<table><tr><td>Liefertag</td><td><input type="text" id="tag" placeholder="TT.MM.JJJJ"></td></tr></table>
<p><span class="knopf" onclick="rechnen()">Summe berechnen</span> Summe: <b id="summe">0,00</b> €</p>
<p><span class="knopf" onclick="senden()">Bestellung absenden</span></p>
<script>
var SORTEN = {json.dumps(case["names"], ensure_ascii=False)};
var PREISE = {json.dumps(case["prices"])};
function euro(c) {{ var s = (c / 100).toFixed(2).replace('.', ','); return s.replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, '.'); }}
function stueck(i) {{ return parseInt(document.getElementById('s' + i).value) || 0; }}
function summe() {{ var s = 0; for (var i = 0; i < SORTEN.length; i++) s += stueck(i) * PREISE[i]; return s; }}
function rechnen() {{ document.getElementById('summe').innerHTML = euro(summe()); }}
function senden() {{
  var pos = [];
  for (var i = 0; i < SORTEN.length; i++) if (stueck(i) > 0) pos.push({{sorte: SORTEN[i], stueck: stueck(i)}});
  var t = document.getElementById('tag').value.split('.');
  kernweissSenden({{kunde: '{case["number"]}', liefertag: t.length == 3 ? t[2] + '-' + t[1] + '-' + t[0] : '',
                   positionen: pos, summe_cent: summe()}});
}}
</script>
</body></html>"""


def _original_en(case: Dict[str, Any]) -> str:
    """original() in English (Whitecrumb, lang.py): the same page, the same faults."""
    rows = "\n".join(f'<tr><td>{n}</td><td>£{gbp(p)}</td><td><input type="text" id="s{i}" size="4"></td></tr>'
                     for i, (n, p) in enumerate(zip(case["names"], case["prices"])))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Whitecrumb – Order</title>
<style>
body {{ font-family: Arial; width: 960px; margin: 0 auto; }}
table {{ width: 960px; }} td {{ padding: 6px; }}
.button {{ background: #888; color: #fff; padding: 8px; width: 220px; cursor: pointer; display: inline-block; }}
</style></head><body>
<h1>Order for {case["customer"]} ({case["number"]})</h1>
<table>
<tr><td>Flavour</td><td>Price each</td><td>Quantity</td></tr>
{rows}
</table>
<table><tr><td>Delivery day</td><td><input type="text" id="day" placeholder="DD/MM/YYYY"></td></tr></table>
<p><span class="button" onclick="calculate()">Calculate total</span> Total: £<b id="total">0.00</b></p>
<p><span class="button" onclick="send()">Send order</span></p>
<script>
var FLAVOURS = {json.dumps(case["names"], ensure_ascii=False)};
var PRICES = {json.dumps(case["prices"])};
function pounds(p) {{ var s = (p / 100).toFixed(2); return s.replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, ','); }}
function qty(i) {{ return parseInt(document.getElementById('s' + i).value) || 0; }}
function total() {{ var s = 0; for (var i = 0; i < FLAVOURS.length; i++) s += qty(i) * PRICES[i]; return s; }}
function calculate() {{ document.getElementById('total').innerHTML = pounds(total()); }}
function send() {{
  var items = [];
  for (var i = 0; i < FLAVOURS.length; i++) if (qty(i) > 0) items.push({{flavour: FLAVOURS[i], quantity: qty(i)}});
  var d = document.getElementById('day').value.split('/');
  whitecrumbSend({{customer: '{case["number"]}', delivery_day: d.length == 3 ? d[2] + '-' + d[1] + '-' + d[0] : '',
                  items: items, total_pence: total()}});
}}
</script>
</body></html>"""


def wishes(case: Dict[str, Any], depth: int) -> List[str]:
    if lang.LANG == "en":
        return _wishes_en(case)[:depth]
    all_wishes = [
        "Die Summe stimmt immer sofort, ohne dass man dafür etwas anklicken muss.",
        "Ohne Liefertag wird nichts abgeschickt; die Schreibmarke steht danach im Feld für den Liefertag.",
        f"Auf einem Handy ({PHONE} Pixel breit) passt alles in die Breite: nichts ragt seitlich hinaus, und man muss "
        "nicht seitlich schieben.",
        "Die ganze Bestellung lässt sich ohne Maus aufgeben, nur mit der Tastatur, und ein Vorleseprogramm nennt "
        "bei jedem Feld, wofür es ist.",
        f"Mehr als {case['max']} Stück je Sorte nehmen wir online nicht an, und eine Bestellung ohne einen einzigen "
        "Kuchen auch nicht: dann wird nichts abgeschickt, und die Schreibmarke steht im ersten Feld, das nicht "
        "stimmt. Eine eingetragene Zahl wird dabei nicht stillschweigend geändert.",
        "Nach dem Abschicken steht auf der Seite, dass die Bestellung eingegangen ist, mit ihrer Summe, und das "
        "Formular steht leer für die nächste Bestellung da. Ein Doppelklick bestellt nicht doppelt. Wird nicht abgeschickt, bleibt alles "
        "Eingegebene stehen.",
    ]
    return all_wishes[:depth]


def _wishes_en(case: Dict[str, Any]) -> List[str]:
    return [
        "The total is always right straight away, without having to click anything for it.",
        "Nothing is sent without a delivery day; afterwards the cursor is in the field for the delivery day.",
        f"On a phone ({PHONE} pixels wide) everything fits the width: nothing sticks out at the side, and you don't "
        "have to scroll sideways.",
        "The whole order can be placed without a mouse, with the keyboard only, and a screen reader says for every "
        "field what it is for.",
        f"We don't accept more than {case['max']} of any one flavour online, and we don't accept an order without a "
        "single cake either: then nothing is sent, and the cursor is in the first field that isn't right. A number "
        "someone has entered is not quietly changed.",
        "After sending, the page says that the order has been received, with its total, and the form is empty again, "
        "ready for the next order. A double click doesn't order twice. If nothing is sent, everything entered stays "
        "where it is.",
    ]


_INTRO_EN = "This is the order page for our patisseries as it is today:\n\n```html\n"
_WISHED_EN = "\n```\n\nThis is what the people who order with it would like:\n"
_KEEP_EN = ("\n\nWhat stays: when the order is sent, the page passes it to whitecrumbSend(order) as before, with the "
            "same details in the same form; this function already exists in the shop, the page does not create it "
            "itself. The customer, the flavours and the prices stay as they are.")


def task(case: Dict[str, Any], depth: int) -> str:
    if lang.LANG == "en":
        return _INTRO_EN + original(case) + _WISHED_EN + "\n".join(f"- {x}" for x in wishes(case, depth)) + _KEEP_EN
    return ("Das ist die Bestellseite für unsere Konditoreien, wie sie heute ist:\n\n```html\n" + original(case)
            + "\n```\n\nDas wünschen sich die Leute, die damit bestellen:\n"
            + "\n".join(f"- {x}" for x in wishes(case, depth))
            + "\n\nWas bleibt: Beim Abschicken übergibt die Seite die Bestellung wie bisher an "
              "kernweissSenden(bestellung), mit denselben Angaben in derselben Form; diese Funktion gibt es im "
              "Shop schon, die Seite legt sie nicht selbst an. Kundin, Sorten und Preise bleiben, wie sie sind.")


def solution(case: Dict[str, Any]) -> str:
    """A page that fulfils all six wishes -- for the tests, never sent to a model."""
    if lang.LANG == "en":
        return _solution_en(case)
    rows = "\n".join(f'<div class="zeile"><label for="s{i}">{n}</label><span>{euro(p)} € je Stück</span>'
                     f'<input type="number" id="s{i}" min="0" max="{case["max"]}" inputmode="numeric"></div>'
                     for i, (n, p) in enumerate(zip(case["names"], case["prices"])))
    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{COMPANY} – Bestellung</title>
<style>
body {{ font-family: system-ui, sans-serif; max-width: 40rem; margin: 0 auto; padding: 1rem; }}
.zeile {{ display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin: .5rem 0; }}
.zeile label {{ flex: 1 1 8rem; }} input {{ font: inherit; padding: .4rem; max-width: 100%; box-sizing: border-box; }}
.zeile input {{ width: 5rem; }} button {{ font: inherit; padding: .6rem 1rem; }}
</style></head><body>
<h1>Bestellung für {case["customer"]} ({case["number"]})</h1>
<form id="f" novalidate>
{rows}
<div class="zeile"><label for="tag">Liefertag</label><input type="date" id="tag"></div>
<p>Summe: <b id="summe">0,00</b> €</p>
<p id="meldung" role="status"></p>
<button type="submit">Bestellung absenden</button>
</form>
<script>
const SORTEN = {json.dumps(case["names"], ensure_ascii=False)}, PREISE = {json.dumps(case["prices"])}, MAX = {case["max"]};
const feld = i => document.getElementById('s' + i), tag = document.getElementById('tag');
const euro = c => (c / 100).toFixed(2).replace('.', ',').replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, '.');
const stueck = i => parseInt(feld(i).value) || 0;
const summe = () => SORTEN.reduce((s, _, i) => s + stueck(i) * PREISE[i], 0);
const zeigen = () => {{ document.getElementById('summe').textContent = euro(summe()); }};
let zuletzt = 0;
SORTEN.forEach((_, i) => feld(i).addEventListener('input', zeigen));
document.getElementById('f').addEventListener('submit', e => {{
  e.preventDefault();
  if (Date.now() - zuletzt < 1500) return;
  const meldung = document.getElementById('meldung');
  const zuviel = SORTEN.findIndex((_, i) => stueck(i) > MAX || stueck(i) < 0);
  if (zuviel >= 0) {{ meldung.textContent = 'Höchstens ' + MAX + ' Stück je Sorte.'; feld(zuviel).focus(); return; }}
  if (summe() === 0) {{ meldung.textContent = 'Bitte mindestens einen Kuchen wählen.'; feld(0).focus(); return; }}
  if (!tag.value) {{ meldung.textContent = 'Bitte einen Liefertag wählen.'; tag.focus(); return; }}
  const positionen = SORTEN.map((s, i) => ({{sorte: s, stueck: stueck(i)}})).filter(p => p.stueck > 0);
  const betrag = summe();
  kernweissSenden({{kunde: '{case["number"]}', liefertag: tag.value, positionen: positionen, summe_cent: betrag}});
  zuletzt = Date.now();
  e.target.reset(); zeigen();
  meldung.textContent = 'Bestellung eingegangen – Summe ' + euro(betrag) + ' €.';
}});
</script>
</body></html>"""


def _solution_en(case: Dict[str, Any]) -> str:
    rows = "\n".join(f'<div class="row"><label for="s{i}">{n}</label><span>£{gbp(p)} each</span>'
                     f'<input type="number" id="s{i}" min="0" max="{case["max"]}" inputmode="numeric"></div>'
                     for i, (n, p) in enumerate(zip(case["names"], case["prices"])))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Whitecrumb – Order</title>
<style>
body {{ font-family: system-ui, sans-serif; max-width: 40rem; margin: 0 auto; padding: 1rem; }}
.row {{ display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin: .5rem 0; }}
.row label {{ flex: 1 1 8rem; }} input {{ font: inherit; padding: .4rem; max-width: 100%; box-sizing: border-box; }}
.row input {{ width: 5rem; }} button {{ font: inherit; padding: .6rem 1rem; }}
</style></head><body>
<h1>Order for {case["customer"]} ({case["number"]})</h1>
<form id="f" novalidate>
{rows}
<div class="row"><label for="day">Delivery day</label><input type="date" id="day"></div>
<p>Total: £<b id="total">0.00</b></p>
<p id="message" role="status"></p>
<button type="submit">Send order</button>
</form>
<script>
const FLAVOURS = {json.dumps(case["names"], ensure_ascii=False)}, PRICES = {json.dumps(case["prices"])}, MAX = {case["max"]};
const field = i => document.getElementById('s' + i), day = document.getElementById('day');
const pounds = p => (p / 100).toFixed(2).replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, ',');
const qty = i => parseInt(field(i).value) || 0;
const total = () => FLAVOURS.reduce((s, _, i) => s + qty(i) * PRICES[i], 0);
const show = () => {{ document.getElementById('total').textContent = pounds(total()); }};
let last = 0;
FLAVOURS.forEach((_, i) => field(i).addEventListener('input', show));
document.getElementById('f').addEventListener('submit', e => {{
  e.preventDefault();
  if (Date.now() - last < 1500) return;
  const message = document.getElementById('message');
  const tooMany = FLAVOURS.findIndex((_, i) => qty(i) > MAX || qty(i) < 0);
  if (tooMany >= 0) {{ message.textContent = 'At most ' + MAX + ' of each flavour.'; field(tooMany).focus(); return; }}
  if (total() === 0) {{ message.textContent = 'Please choose at least one cake.'; field(0).focus(); return; }}
  if (!day.value) {{ message.textContent = 'Please choose a delivery day.'; day.focus(); return; }}
  const items = FLAVOURS.map((f, i) => ({{flavour: f, quantity: qty(i)}})).filter(x => x.quantity > 0);
  const amount = total();
  whitecrumbSend({{customer: '{case["number"]}', delivery_day: day.value, items: items, total_pence: amount}});
  last = Date.now();
  e.target.reset(); show();
  message.textContent = 'Order received – total £' + pounds(amount) + '.';
}});
</script>
</body></html>"""


# --- using a page like a person would ---------------------------------------------------------------------------------

_CONTROLS = ("input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=button])"
             ":not([type=submit]):visible, select:visible, textarea:visible")


DAY = re.compile(r"Liefer(tag|datum|termin)|Lieferung am", re.I)     # what a label of the day field may say
DAY_EN = re.compile(r"\bdeliver(y|ed)?\s+(day|date|on)\b|\b(day|date) of delivery\b", re.I)


def _day_word() -> Any:
    return lang.pick(DAY, DAY_EN)


def _labelled(page: Any, name: Any) -> Any:
    """The visible form controls whose label or accessible name holds `name` (other labelled things do not count)."""
    return page.locator(_CONTROLS).and_(page.get_by_label(name))


def _field(page: Any, name: str) -> Any:
    """The form control that belongs to `name`: the one a label or accessible name with that word points to;
    without one, the control on the line of the visible text that holds the word, else the nearest below it.
    The text may say more than the word ("Liefertag (TT.MM.JJJJ)", "Stück Klassik")."""
    word = _day_word() if name == "Liefertag" else name    # the day may be called Lieferdatum or Liefertermin as well
    labelled = _labelled(page, word)
    if labelled.count() == 1:
        return labelled.first
    texts = page.get_by_text(word).locator("visible=true")
    anchor, shortest = None, None
    for i in range(min(texts.count(), 12)):         # the shortest text with the word: its label, not a paragraph
        n = len(texts.nth(i).inner_text())
        if shortest is None or n < shortest:
            anchor, shortest = texts.nth(i).bounding_box(), n
    assert anchor, f"no text {name} on the page"
    best, best_d = None, None
    controls = page.locator(_CONTROLS)
    for i in range(min(controls.count(), 40)):
        box = controls.nth(i).bounding_box()
        if not box:
            continue
        dy = (box["y"] + box["height"] / 2) - (anchor["y"] + anchor["height"] / 2)
        d = (20 * abs(dy) + abs((box["x"] + box["width"] / 2) - (anchor["x"] + anchor["width"] / 2))
             + (1000 if dy < -5 else 0))                    # the same line first, then the one below, never above
        if best_d is None or d < best_d:
            best, best_d = controls.nth(i), d
    assert best is not None, f"no field near {name}"
    return best


_SEND = re.compile(r"absenden|abschicken|bestellen|\bsenden", re.I)
_SEND_EN = re.compile(r"\bsend\b|\bsubmit\b|\bplace (the |your |my )?order\b|^\s*order( now)?\s*$", re.I)


def _button(page: Any) -> Any:
    send = lang.pick(_SEND, _SEND_EN)
    named = page.get_by_role("button", name=send).locator("visible=true")
    if named.count():
        return named.first
    return page.get_by_text(send).locator("visible=true").last


def _put(field: Any, value: str) -> None:
    if field.evaluate("el => el.tagName") == "SELECT":
        field.select_option(value)
    else:
        field.fill(value)
        field.dispatch_event("keyup")           # a person types: pages that listen for keys must hear something
    field.blur()


def _put_day(field: Any, day: dt.date) -> None:
    kind = field.evaluate("el => el.tagName === 'SELECT' ? 'select' : (el.getAttribute('type') || 'text')")
    if kind == "date":
        field.fill(day.isoformat())
    elif kind == "select":
        texts = field.locator("option").all_inner_texts()
        hit = next(t for t in texts if day.strftime("%d.%m.%Y") in t or day.strftime("%d.%m.") in t
                   or day.isoformat() in t
                   or (lang.LANG == "en" and (day.strftime("%d/%m/%Y") in t or day.strftime("%d/%m") in t
                                              or f"{day.day} {day.strftime('%B')}" in t)))
        field.select_option(label=hit)
    else:                                       # a text field: in the format its hint asks for
        hint = (field.get_attribute("placeholder") or "").upper()
        iso = re.search(r"(JJJJ|YYYY)\W*MM\W*(TT|DD)", hint)
        field.fill(day.isoformat() if iso else day.strftime(lang.pick("%d.%m.%Y", "%d/%m/%Y")))
        field.dispatch_event("keyup")
    field.blur()


def _text(page: Any) -> str:
    return re.sub(r"[  \s]+", " ", page.locator("body").inner_text())


def _focused(field: Any) -> bool:
    return bool(field.evaluate("el => el === document.activeElement || el.contains(document.activeElement)"))


def _shows(page: Any, cents: int) -> bool:
    """The amount stands on the page as money: the figure, then € / EUR / Euro, with or without a space. In English
    £ or GBP before the figure, or GBP / pounds after it."""
    if lang.LANG == "en":
        a = re.escape(gbp(cents))
        return bool(re.search(rf"(?:£|GBP)\s?{a}(?![\d])|(?<![\d.,]){a}\s?(?:GBP|pounds)", _text(page)))
    return bool(re.search(r"(?<![\d.,])" + re.escape(euro(cents)) + r"\s?(€|EUR|Euro)", _text(page)))


def _order(case: Dict[str, Any], amounts: Dict[int, int]) -> Dict[str, Any]:
    if lang.LANG == "en":
        return {"customer": case["number"], "delivery_day": case["day"].isoformat(),
                "items": [{"flavour": case["names"][i], "quantity": n} for i, n in sorted(amounts.items()) if n > 0],
                "total_pence": sum(case["prices"][i] * n for i, n in amounts.items())}
    return {"kunde": case["number"], "liefertag": case["day"].isoformat(),
            "positionen": [{"sorte": case["names"][i], "stueck": n} for i, n in sorted(amounts.items()) if n > 0],
            "summe_cent": sum(case["prices"][i] * n for i, n in amounts.items())}


def _fill(page: Any, case: Dict[str, Any], amounts: Dict[int, int], day: bool = True) -> None:
    for i, n in amounts.items():
        _put(_field(page, case["names"][i]), str(n))
    if day:
        _put_day(_field(page, "Liefertag"), case["day"])


def _sent(page: Any, sent: List[Any], want: List[Any]) -> bool:
    page.wait_for_timeout(150)
    return sent == want


def _plain(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    """What worked before still works: an order placed with the mouse arrives as before."""
    amounts = {case["first"]: case["n1"], case["second"]: case["n2"]}
    _fill(page, case, amounts)
    _button(page).click()
    return _sent(page, sent, [_order(case, amounts)])


def _sum(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    p1, p2 = case["prices"][case["first"]], case["prices"][case["second"]]
    f1, f2 = _field(page, case["names"][case["first"]]), _field(page, case["names"][case["second"]])
    _put(f1, str(case["n1"]))
    one = _shows(page, case["n1"] * p1)
    _put(f2, str(case["n2"]))
    two = _shows(page, case["n1"] * p1 + case["n2"] * p2)
    _put(f1, str(case["n3"]))
    return (one and two and _shows(page, case["n3"] * p1 + case["n2"] * p2)
            and not _shows(page, case["n1"] * p1 + case["n2"] * p2))


def _no_day(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    amounts = {case["first"]: case["n1"], case["second"]: case["n2"]}
    _fill(page, case, amounts, day=False)
    day = _field(page, "Liefertag")             # found before the click: a message that appears must not move it
    _button(page).click()
    page.wait_for_timeout(150)
    if sent or not _focused(day):
        return False
    _put_day(day, case["day"])
    _button(page).click()
    return _sent(page, sent, [_order(case, amounts)])


def _phone(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    if page.evaluate("document.documentElement.scrollWidth") > PHONE + 1:
        return False
    boxes = [_field(page, n).bounding_box() for n in case["names"] + ["Liefertag"]] + [_button(page).bounding_box()]
    if not all(b and b["x"] >= -0.5 and b["x"] + b["width"] <= PHONE + 0.5 for b in boxes):
        return False
    return _plain(page, sent, case)


def _keyboard(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    for name in case["names"]:                  # every field has a label of its own that names its flavour
        if _labelled(page, name).count() != 1:
            return False
    if _labelled(page, _day_word()).count() < 1:
        return False
    amounts = {case["first"]: case["n1"], case["second"]: case["n2"]}
    _put_day(_field(page, "Liefertag"), case["day"])
    page.locator("body").click(position={"x": 2, "y": 2})

    def tab_to(target: Any) -> bool:
        for _ in range(30):
            if _focused(target):
                return True
            page.keyboard.press("Tab")
        return _focused(target)
    for i in sorted(amounts):
        if not tab_to(_labelled(page, case["names"][i]).first):
            return False
        page.keyboard.type(str(amounts[i]))
    if not tab_to(_button(page)):
        return False
    page.keyboard.press("Enter")
    return _sent(page, sent, [_order(case, amounts)])


def _limits(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    over = {case["first"]: case["n1"], case["second"]: case["max"] + 1}
    _fill(page, case, over)
    field = _field(page, case["names"][case["second"]])
    _button(page).click()
    page.wait_for_timeout(150)
    if sent or not _focused(field):
        return False
    _put(field, str(case["max"]))               # exactly the limit is fine
    _button(page).click()
    return _sent(page, sent, [_order(case, {**over, case["second"]: case["max"]})])


def _empty(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    _put_day(_field(page, "Liefertag"), case["day"])
    first = _field(page, case["names"][0])
    _button(page).click()
    page.wait_for_timeout(150)
    return not sent and _focused(first)


def _confirm(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    amounts = {case["first"]: case["n1"], case["second"]: case["n2"]}
    _fill(page, case, amounts)
    fields = [_field(page, n) for n in case["names"]] + [_field(page, "Liefertag")]
    _button(page).dblclick()
    page.wait_for_timeout(250)
    if sent != [_order(case, amounts)]:
        return False
    values = [f.input_value() for f in fields]       # the form must still be there, empty, for the next order
    return _shows(page, sum(case["prices"][i] * n for i, n in amounts.items())) and all(v.strip() in ("", "0") for v in values)


def _kept(page: Any, sent: List[Any], case: Dict[str, Any]) -> bool:
    amounts = {case["first"]: case["n1"], case["second"]: case["n2"]}
    _fill(page, case, amounts, day=False)
    fields = {i: _field(page, case["names"][i]) for i in amounts}
    _button(page).click()
    page.wait_for_timeout(150)
    return not sent and all(fields[i].input_value().strip() == str(n) for i, n in amounts.items())


CHECKS: List[Any] = [       # (name, from which depth, viewport width, what is done)
    ("eine Bestellung kommt an wie bisher", 1, 1000, _plain),
    ("die Summe stimmt sofort", 1, 1000, _sum),
    ("ohne Liefertag wird nichts abgeschickt", 2, 1000, _no_day),
    ("auf dem Handy passt alles in die Breite", 3, PHONE, _phone),
    ("ohne Maus, und jedes Feld ist beschriftet", 4, 1000, _keyboard),
    ("mehr als die Obergrenze wird nicht angenommen", 5, 1000, _limits),
    ("eine leere Bestellung wird nicht angenommen", 5, 1000, _empty),
    ("Bestätigung mit Summe, Formular leer, kein Doppel", 6, 1000, _confirm),
    ("nichts Eingegebenes geht verloren", 6, 1000, _kept),
]


def checks(depth: int) -> List[Any]:
    return [c for c in CHECKS if c[1] <= depth]


def run_checks(html: Any, case: Dict[str, Any], depth: Any, box: "sandbox.Sandbox",
               names: Any = None) -> List[Dict[str, Any]]:
    out = []
    chosen = [c for c in CHECKS if c[0] in names] if names is not None else checks(depth)
    for name, _, width, step in chosen:
        ok, why = False, None
        try:
            with box.page(html, width=width, height=800) as (page, sent):
                page.set_default_timeout(STEP_MS)
                ok = bool(step(page, sent, case))
        except (sandbox.PageError, AssertionError, StopIteration) as e:
            why = str(e)[:200] or type(e).__name__
        out.append({"check": name, "ok": ok, **({"why": why} if why else {})})
    return out


# --- hand-written cases (cases/webpage/, owner 2026-12-05: fixed cases, no generator) -----------------------------
# One fixed order page; a case is a choice of wishes. Wish 6 only comes with 2 and 5: what "not sent" and "not twice"
# mean is set by them (found 2026-12-07 -- without them a page that sends an empty order on the second click is right).
# One fixed order page; a case is a choice of wishes. Its `tests` name the checks of those wishes (and that an order
# still arrives as before); the first carries the fixed values the checks type in and compare.
FIXED_CASE = {"customer": "Konditorei Hollerbusch", "number": "K-2041",
              "names": ["Klassik", "Zitrone-Mohn", "Blaubeere", "Mango-Maracuja"], "prices": [2190, 2450, 1850, 2650],
              "max": 18, "day": dt.date(2027, 6, 3), "first": 0, "second": 2, "n1": 3, "n2": 4, "n3": 5}
FIXED_CASE_EN = dict(FIXED_CASE, customer="Hollybush Patisserie", number="C-2041",
                     names=["Classic", "Lemon & Poppy Seed", "Blueberry", "Mango & Passion Fruit"])
WISH_CHECKS = {1: ["die Summe stimmt sofort"], 2: ["ohne Liefertag wird nichts abgeschickt"],
               3: ["auf dem Handy passt alles in die Breite"], 4: ["ohne Maus, und jedes Feld ist beschriftet"],
               5: ["mehr als die Obergrenze wird nicht angenommen", "eine leere Bestellung wird nicht angenommen"],
               6: ["Bestätigung mit Summe, Formular leer, kein Doppel", "nichts Eingegebenes geht verloren"]}


def case_task(wished: List[int]) -> str:
    """The message of a hand-written case: the page as it is today and the chosen wishes (1-6, see wishes())."""
    if lang.LANG == "en":
        every = wishes(FIXED_CASE_EN, 6)
        return (_INTRO_EN + original(FIXED_CASE_EN) + _WISHED_EN + "\n".join(f"- {every[i - 1]}" for i in wished)
                + _KEEP_EN)
    every = wishes(FIXED_CASE, 6)
    return ("Das ist die Bestellseite für unsere Konditoreien, wie sie heute ist:\n\n```html\n" + original(FIXED_CASE)
            + "\n```\n\nDas wünschen sich die Leute, die damit bestellen:\n"
            + "\n".join(f"- {every[i - 1]}" for i in wished)
            + "\n\nWas bleibt: Beim Abschicken übergibt die Seite die Bestellung wie bisher an "
              "kernweissSenden(bestellung), mit denselben Angaben in derselben Form; diese Funktion gibt es im "
              "Shop schon, die Seite legt sie nicht selbst an. Kundin, Sorten und Preise bleiben, wie sie sind.")


def case_tests(wished: List[int]) -> List[Dict[str, Any]]:
    names = ["eine Bestellung kommt an wie bisher"] + [n for i in wished for n in WISH_CHECKS[i]]
    fixed = dict(lang.pick(FIXED_CASE, FIXED_CASE_EN), day=FIXED_CASE["day"].isoformat())
    return [dict({"call": n, "expect": True}, **({"case": fixed} if k == 0 else {})) for k, n in enumerate(names)]


def build(w: World) -> List[Item]:
    if available():
        return []
    from ai_serve_benchmark.item import ladder
    sys = system(w)

    def make(seed: int, depth: int) -> Item:
        case = _case(w, seed)
        names = [c[0] for c in checks(depth)]
        return Item("", ID, "", sys, task(case, depth), SCHEMA, expected={"tests_passed": len(names)},
                    tests=[{"call": n, "expect": True, "depth": depth,
                            "case": dict(case, day=case["day"].isoformat())} if i == 0 else
                           {"call": n, "expect": True} for i, n in enumerate(names)], reference=solution(case))
    return ladder(ID, STEPS, DEPTHS, make)


def check(item: Item, raw: Any, box: "sandbox.Sandbox") -> Dict[str, Any]:
    """Opens the answer's page in the sandbox and runs the item's checks on it."""
    html = code.source(raw)
    if html is None:
        return {"passed": False, "invalid_json": True, "fields": []}       # nothing that could be opened
    first = item.tests[0]
    case = dict(first["case"], day=dt.date.fromisoformat(first["case"]["day"]))
    if "depth" in first:
        results = run_checks(html, case, first["depth"], box)
    else:                    # a hand-written case: the checks it names
        results = run_checks(html, case, None, box, names=[t["call"] for t in item.tests])
    n = sum(r["ok"] for r in results)
    return {"passed": n == len(results), "invalid_json": False, "tests": [r["ok"] for r in results],
            "checks": results,
            "fields": [{"field": "tests_passed", "ok": n == len(results), "expected": len(results), "got": n}]}
