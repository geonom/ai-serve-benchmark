"""Code (IT): small JavaScript functions for the web shop -- write one, or repair a broken one. The answer is the
source text itself, in one code block; it runs in the browser sandbox (sandbox.py) against test calls, and an item
is solved when every call returns the expected value. What the code looks like is not judged.

Until 2026-12-04 the answer was `{"code": "..."}` under a JSON schema. An audit of the saved answers found that
most failed code runs of the larger models were not wrong code: the function's closing brace was lost in the JSON
string's own quoting, or commented answers were cut at the token limit. Code inside a JSON string is a second task
on top of the one asked, so it is plain text now and the limit is MAX_TOKENS. Old answers are still read.

Easy first: a price; a format check; whole crates; a German amount parsed; sums per flavour. Harder: a
shelf-life date across a month end and a summer-time change; money summed without floating-point drift; a delivery
date that skips Sundays (a given function with a bug); an invoice with a discount and two tax rates, rounded
per rate; the next delivery days without Sundays and holidays.

Needs Playwright with Chromium; without it the dimension is skipped."""
from __future__ import annotations

import datetime as dt
import math
from typing import Any, Dict, List

from ai_serve_benchmark import sandbox
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import COMPANY, FLAVOURS, World, days, euro

ID = "code"
TITLE = "Code schreiben und reparieren"
SAMPLING_TASK = "coding"      # which of the maker's recommended sampling sets applies (sampling.py)
SCHEMA: Dict[str, Any] = {}     # no answer schema: the answer is source text
MAX_TOKENS = 16384             # with thinking 8192 cut 18 of 45 answers of Qwen3.8-27B (2026-12-07); without, ~1000


def available() -> str:
    return sandbox.available()


def system(w: World) -> str:
    return (f"Du programmierst für den Webshop von {COMPANY}, einer Manufaktur für vegane Käsekuchen. Schreibe "
            "JavaScript ohne Bibliotheken. Antworte nur mit einem einzigen Codeblock (```js … ```): der "
            "vollständige Quelltext der verlangten Funktion als normale Funktionsdeklaration "
            "(`function name(...) {...}`; Hilfsfunktionen sind erlaubt) – kein `export`, kein `window`, kein DOM, "
            "keine Erklärung davor oder danach.")


def _js(v: Any) -> str:
    import json
    return json.dumps(v, ensure_ascii=False)


# ONE task on three levels (owner, 2026-12-04: few tasks, clearly different in difficulty; no handholding): the
# function that totals an order for the web shop. A depth keeps every rule of the depths below and adds one; the
# hidden test calls grow with it. Depths:
#   1  net = pieces x price, 7 % tax, gross -- all in whole cents
#   2  + lines whose quantity is not a positive whole number do not count
#   3  + a quantity discount in two tiers, rounded to the cent
#   4  + each line has its tax rate (7 or 19); discount and its tier look at the 7 % lines only; tax per rate
#   5  + freight below a net value, taxed at 19 %
#   6  + a line may carry its own discount, taken off that line first and rounded per line
# Every run draws its own prices, tiers and thresholds, so the calls and results differ from run to run.
# build_all() keeps the earlier single tasks; they are not part of a run.
DEPTHS = (2, 4, 6)
STEPS = ("leicht: Netto, 7 % Steuer und Brutto in Cent; ungültige Zeilen zählen nicht",
         "mittel: dazu Mengenrabatt in zwei Stufen und zwei Steuersätze je Zeile",
         "schwer: dazu Fracht unter einem Bestellwert und ein eigener Rabatt einzelner Zeilen")


def _half_up(a: int, pct: int) -> int:
    """a * pct / 100, rounded to the whole cent, half a cent upwards -- in whole numbers."""
    return (a * pct + 50) // 100


def _bill_case(w: World, seed: int) -> Dict[str, Any]:
    r = w.rng(f"code_case:{seed}")
    return {"r1": r.choice((10, 12)), "r2": r.choice((20, 24)), "p1": r.choice((3, 5)), "p2": r.choice((8, 10)),
            "freight": r.choice((1290, 1490, 1690)), "free": r.choice((20000, 25000, 30000)),
            "prices": r.sample((1850, 2190, 2450, 2650, 2890, 3150), 3), "box": r.choice((95, 120, 145))}


def _bill(case: Dict[str, Any], depth: int, lines: List[Dict[str, Any]]) -> Dict[str, int]:
    n7 = n19 = pieces = 0
    for p in lines:
        q = p["stueck"]
        if depth >= 2 and not (isinstance(q, int) and not isinstance(q, bool) and q > 0):
            continue
        net = q * p["preis_cent"]
        if depth >= 6 and p.get("rabatt_prozent"):
            net -= _half_up(net, p["rabatt_prozent"])
        if depth >= 4 and p.get("steuersatz") == 19:
            n19 += net
        else:
            n7 += net
            pieces += q
    if depth >= 3:
        n7 -= _half_up(n7, case["p2"] if pieces >= case["r2"] else case["p1"] if pieces >= case["r1"] else 0)
    if depth >= 5 and n7 + n19 < case["free"]:
        n19 += case["freight"]
    tax = _half_up(n7, 7) + _half_up(n19, 19)
    return {"netto_cent": n7 + n19, "steuer_cent": tax, "brutto_cent": n7 + n19 + tax}


def _bill_task(case: Dict[str, Any], depth: int, example: List[Dict[str, Any]]) -> str:
    line = "{artikel, stueck, preis_cent" + (", steuersatz" if depth >= 4 else "") + (
        ", rabatt_prozent}" if depth >= 6 else "}")
    rules = ["Das Netto ist die Summe aus stueck × preis_cent über alle Zeilen."]
    if depth >= 2:
        rules.append("Zeilen, deren stueck keine positive ganze Zahl ist, zählen nicht.")
    if depth >= 4:
        rules.append("steuersatz ist 7 (Kuchen) oder 19 (alles andere).")
    if depth >= 6:
        rules.append("rabatt_prozent ist nicht in jeder Zeile gesetzt. Wo es gesetzt ist, wird der Betrag dieser "
                     "Zeile zuerst um diesen Satz gekürzt (der Rabattbetrag je Zeile gerundet); alles Weitere rechnet mit dem "
                     "gekürzten Betrag.")
    if depth >= 3:
        on = " der Zeilen mit 7 %" if depth >= 4 else ""
        rules.append(f"Mengenrabatt: Ab {case['r1']} Stück{on} gibt es {case['p1']} %, ab {case['r2']} Stück "
                     f"{case['p2']} % Rabatt auf das Netto{on}.")
    if depth >= 5:
        rules.append(f"Liegt das Netto nach allen Rabatten unter {case['free']} Cent, kommen {case['freight']} Cent Fracht "
                     f"zum Netto dazu; die Fracht hat 19 % Steuer.")
    rules.append("Die Steuer wird je Steuersatz auf die Summe dieses Satzes gerechnet." if depth >= 4 else
                 "Die Steuer ist 7 % vom Netto.")
    # what the result's netto_cent holds: without this line rule 1 read literally (the plain sum) spoke against
    # the tests, and models that followed it failed every call with a discount (found 2026-12-05)
    if depth >= 3:
        rules.append("Im Ergebnis ist netto_cent das Netto nach Abzug des Rabatts"
                     + (" und mit der Fracht" if depth >= 5 else "") + "; die Steuer rechnet mit diesem Netto. "
                     "brutto_cent ist netto_cent plus steuer_cent.")
    else:
        rules.append("brutto_cent ist netto_cent plus steuer_cent.")
    rules.append("Alle Beträge sind ganze Cent; gerundet wird kaufmännisch (ab einem halben Cent aufwärts)"
                 + (", der Rabatt und die Steuer je Satz jeweils für sich." if depth >= 3 else "."))
    return (f"Schreibe `rechnung(positionen)`. `positionen` ist ein Array von Zeilen `{line}`. Gib ein Objekt "
            "`{netto_cent, steuer_cent, brutto_cent}` zurück.\n\n" + "\n".join("- " + x for x in rules)
            + f"\n\nBeispiel: `rechnung({_js(example)})` ergibt `{_js(_bill(case, depth, example))}`.")


def _bill_solution(case: Dict[str, Any], depth: int) -> str:
    skip = "if (!(Number.isInteger(p.stueck) && p.stueck > 0)) continue; " if depth >= 2 else ""
    split = ("if (p.steuersatz === 19) { n19 += net; } else { n7 += net; pieces += p.stueck; }" if depth >= 4
             else "n7 += net; pieces += p.stueck;")
    discount = (f"n7 -= half(n7, pieces >= {case['r2']} ? {case['p2']} : pieces >= {case['r1']} ? {case['p1']} : 0); "
                if depth >= 3 else "")
    freight = f"if (n7 + n19 < {case['free']}) n19 += {case['freight']}; " if depth >= 5 else ""
    return ("function rechnung(positionen) { const half = (a, pct) => Math.floor((a * pct + 50) / 100); "
            "let n7 = 0, n19 = 0, pieces = 0; for (const p of positionen) { " + skip
            + ("let" if depth >= 6 else "const") + " net = p.stueck * p.preis_cent; "
            + ("if (p.rabatt_prozent) net -= half(net, p.rabatt_prozent); " if depth >= 6 else "") + split + " } " + discount + freight
            + "const steuer = half(n7, 7) + half(n19, 19); "
            "return {netto_cent: n7 + n19, steuer_cent: steuer, brutto_cent: n7 + n19 + steuer}; }")


def _bill_calls(w: World, seed: int, depth: int) -> List[List[Dict[str, Any]]]:
    """The orders the function is called with: a few drawn ones and one aimed at each rule up to this depth."""
    case, r = _bill_case(w, seed), w.rng(f"code_calls:{seed}")
    flavours, prices = list(FLAVOURS), case["prices"]

    def cake(n: Any, i: int = 0) -> Dict[str, Any]:
        p = {"artikel": FLAVOURS[flavours[i]], "stueck": n, "preis_cent": prices[i % 3]}
        return dict(p, steuersatz=7) if depth >= 4 else p

    def box(n: int) -> Dict[str, Any]:
        return {"artikel": "Mehrweg-Kühlbox", "stueck": n, "preis_cent": case["box"] * 10, "steuersatz": 19}
    calls = [[cake(r.randrange(1, 7), 0)], [cake(r.randrange(2, 6), 0), cake(r.randrange(1, 5), 1)], []]
    if depth >= 2:
        calls += [[cake(3, 0), cake(0, 1), cake(-2, 2)], [cake(2.5, 0), cake(4, 1)], [cake(None, 0)]]
    if depth >= 3:              # just below and on each tier; a discount that ends on half a cent
        calls += [[cake(case["r1"] - 1, 0)], [cake(case["r1"], 0)], [cake(case["r2"] - 1, 1)],
                  [cake(case["r2"] - 4, 1), cake(4, 2)], [cake(case["r1"] - 3, 2), cake(3, 0), cake(0, 1)]]
    if depth >= 4:              # boxes do not count for the tier and get no discount
        calls += [[cake(case["r1"] - 1, 0), box(3)], [cake(case["r2"], 1), box(2)], [box(4)],
                  [cake(case["r1"], 2), box(1), cake(1.5, 0)]]
    if depth >= 5:              # just under and over the value from which delivery is free
        big = case["free"] // prices[0] + 1
        calls = [c for c in calls if any(isinstance(p["stueck"], int) and p["stueck"] > 0 for p in c)]
        calls += [[cake(big, 0)], [cake(1, 1), box(1)], [cake(big - 2, 0), box(1)]]
    if depth >= 6:              # a line's own discount, also one that ends on half a cent, with and without tier
        odd = dict(cake(1, 0), preis_cent=prices[0] + 5, rabatt_prozent=10)         # ...5 cents x 10 % = x.5
        calls += [[dict(cake(2, 1), rabatt_prozent=15)], [odd], [odd, cake(case["r1"], 1)],
                  [dict(cake(case["r2"], 2), rabatt_prozent=50), box(1)], [dict(box(2), rabatt_prozent=25), cake(3, 0)]]
    return calls


def build(w: World) -> List[Item]:
    if available():
        return []
    from ai_serve_benchmark.item import ladder
    sys = system(w)

    def make(seed: int, depth: int) -> Item:
        case, calls = _bill_case(w, seed), _bill_calls(w, seed, depth)
        tests = [{"call": f"rechnung({_js(c)})", "expect": _bill(case, depth, c)} for c in calls]
        return Item("", ID, "", sys, _bill_task(case, depth, calls[1]), SCHEMA,
                    expected={"tests_passed": len(tests)}, tests=tests, reference=_bill_solution(case, depth))
    return ladder(ID, STEPS, DEPTHS, make)


def build_all(w: World) -> List[Item]:
    sys, items = system(w), []

    def add(name: str, title: str, task: str, tests: List[Dict[str, Any]], solution: str) -> None:
        items.append(Item(f"{ID}/{name}", ID, title, sys, task, SCHEMA, expected={"tests_passed": len(tests)},
                          tests=tests, reference=solution))

    def t(call: str, expect: Any) -> Dict[str, Any]:
        return {"call": call, "expect": expect}

    # 1 -- a price
    r = w.rng("code_price")
    unit = r.choice((2450, 2650, 2850))
    add("price", "Ein Preis",
        f"Schreibe `gesamtPreis(stueck)`: Ein Kuchen kostet {euro(unit)} Euro. Gib den Gesamtpreis in Cent als "
        f"ganze Zahl zurück.",
        [t(f"gesamtPreis({n})", n * unit) for n in (1, 3, 12)] + [t("gesamtPreis(0)", 0)],
        f"function gesamtPreis(stueck) {{ return stueck * {unit}; }}")

    # 3 -- a format check
    add("order_number", "Ein Format prüfen",
        "Schreibe `istBestellnummer(text)`: gibt `true` zurück, wenn der Text genau das Format einer Bestellnummer "
        "hat – die Buchstaben `KW`, ein Bindestrich, genau fünf Ziffern (z. B. `KW-48213`) –, sonst `false`. Kein "
        "Leerzeichen davor oder danach, keine Kleinbuchstaben.",
        [t("istBestellnummer('KW-48213')", True), t("istBestellnummer('KW-4821')", False),
         t("istBestellnummer('KW-482133')", False), t("istBestellnummer('kw-48213')", False),
         t("istBestellnummer(' KW-48213')", False), t("istBestellnummer('KW 48213')", False),
         t("istBestellnummer('RE-48213')", False), t("istBestellnummer('KW-4821a')", False),
         # audit 2026-12-04: these wrong variants passed -- a trailing space or newline, a number that isn't digits
         t("istBestellnummer('KW-48213 ')", False), t("istBestellnummer('KW-48213\\n')", False),
         t("istBestellnummer('KW-4.821')", False), t("istBestellnummer('KW-+4821')", False),
         t("istBestellnummer('KW48213')", False), t("istBestellnummer('')", False),
         t("istBestellnummer('KW-00000')", True)],
        "function istBestellnummer(text) { return /^KW-\\d{5}$/.test(text); }")

    # 4 -- whole crates
    add("crates", "Auf ganze Kisten aufrunden",
        "Schreibe `kisten(stueck20, stueck26)`: Eine Transportkiste fasst sechs Kuchen mit 20 cm oder vier Kuchen "
        "mit 26 cm; die Größen werden nicht gemischt. Gib zurück, wie viele Kisten insgesamt nötig sind.",
        [t(f"kisten({a}, {b})", math.ceil(a / 6) + math.ceil(b / 4))
         for a, b in ((6, 4), (7, 0), (0, 9), (14, 10), (0, 0), (1, 1))],
        "function kisten(a, b) { return Math.ceil(a / 6) + Math.ceil(b / 4); }")

    # 5 -- a German amount
    add("parse_amount", "Einen deutschen Geldbetrag lesen",
        "Schreibe `betragInCent(text)`: Der Text ist ein Geldbetrag in deutscher Schreibweise, mit oder ohne "
        "Tausenderpunkt, mit oder ohne Euro-Zeichen und Leerzeichen, mit zwei Nachkommastellen oder ganz ohne (z. B. `1.284,50 €`, `12,90`, `7 €`, `0,05€`). "
        "Gib den Betrag in Cent als ganze Zahl zurück.",
        [t("betragInCent('1.284,50 €')", 128450), t("betragInCent('12,90')", 1290), t("betragInCent('7 €')", 700),
         t("betragInCent('0,05€')", 5), t("betragInCent('12.000,00 €')", 1200000), t("betragInCent('19,90')", 1990),
         t("betragInCent('1,15')", 115),
         t("betragInCent(' 2.217,00 € ')", 221700)],
        "function betragInCent(text) { const s = text.replace(/[€\\s.]/g, '').replace(',', '.');"
        " return Math.round(parseFloat(s) * 100); }")

    # 6 -- sums per flavour
    r = w.rng("code_group")
    fl = r.sample(list(FLAVOURS), 3)
    pos = [{"sorte": fl[0], "stueck": 4}, {"sorte": fl[1], "stueck": 2}, {"sorte": fl[0], "stueck": 6},
           {"sorte": fl[2], "stueck": 1}, {"sorte": fl[1], "stueck": 5}]
    add("sum_per_flavour", "Summen je Sorte",
        "Schreibe `summeJeSorte(positionen)`: `positionen` ist ein Array von Objekten wie "
        '`{sorte: "klassik", stueck: 4}`. Gib ein Objekt zurück, das je Sorte die Summe der Stückzahlen enthält, '
        'z. B. `{klassik: 10, blaubeere: 2}`. Für ein leeres Array ein leeres Objekt.',
        [t(f"summeJeSorte({_js(pos)})", {fl[0]: 10, fl[1]: 7, fl[2]: 1}), t("summeJeSorte([])", {}),
         t(f"summeJeSorte({_js(pos[:1])})", {fl[0]: 4})],
        "function summeJeSorte(p) { const o = {}; for (const x of p) o[x.sorte] = (o[x.sorte] || 0) + x.stueck;"
        " return o; }")

    # --- harder -----------------------------------------------------------------------------------------------------

    # 7 -- a date across a month end and the change to summer time (28 March 2027, Europe/Berlin)
    def last_day(iso: str, n: int) -> str:
        return (dt.date.fromisoformat(iso) + days(n - 1)).isoformat()
    cases = [("2027-03-10", 5), ("2027-03-26", 7), ("2027-03-28", 3), ("2027-10-29", 6), ("2027-12-28", 9),
             ("2028-02-25", 6)]
    add("shelf_life_date", "Ein Datum über Monatsende und Zeitumstellung",
        "Schreibe `letzterTag(lieferdatum, tage)`: `lieferdatum` ist ein Datum als Text `YYYY-MM-DD`, `tage` die "
        "Haltbarkeit in Tagen, wobei der Liefertag als Tag 1 zählt. Gib den letzten Tag der Haltbarkeit als Text "
        "`YYYY-MM-DD` zurück. Beispiel: `letzterTag('2027-03-10', 5)` ergibt `'2027-03-14'`.",
        [t(f"letzterTag('{d}', {n})", last_day(d, n)) for d, n in cases],
        "function letzterTag(iso, tage) { const [y, m, d] = iso.split('-').map(Number);"
        " const x = new Date(Date.UTC(y, m - 1, d + tage - 1)); return x.toISOString().slice(0, 10); }")

    # 8 -- money without floating-point drift
    add("sum_money", "Geld summieren ohne Rundungsfehler",
        "Schreibe `summeEuro(betraege)`: `betraege` ist ein Array von Euro-Beträgen als Zahlen mit höchstens zwei "
        "Nachkommastellen (z. B. `[0.1, 0.2]`). Gib die Summe als Zahl zurück, exakt auf den Cent – "
        "`summeEuro([0.1, 0.2])` muss genau `0.3` ergeben. Für ein leeres Array `0`.",
        [t("summeEuro([0.1, 0.2])", 0.3), t("summeEuro([19.99, 5.01, 0.1])", 25.1), t("summeEuro([])", 0),
         t("summeEuro([1.15, 2.35, 3.2])", 6.7), t("summeEuro([0.07, 0.07, 0.07])", 0.21),
         t("summeEuro([1234.56, 0.44])", 1235)],
        "function summeEuro(b) { return b.reduce((s, x) => s + Math.round(x * 100), 0) / 100; }")

    # 9 -- a given function with a bug: the earliest delivery day must skip Sundays
    def earliest(iso: str) -> str:
        d = dt.date.fromisoformat(iso) + days(2)
        return (d + days(1) if d.weekday() == 6 else d).isoformat()
    cases = ["2027-03-08", "2027-03-11", "2027-03-12", "2027-03-26", "2027-03-30", "2027-12-31", "2028-02-27"]
    add("fix_delivery_day", "Einen Fehler finden: frühester Liefertag ohne Sonntage",
        "Diese Funktion soll den frühesten Liefertag liefern: zwei Tage nach dem Bestelltag; fällt das auf einen "
        "Sonntag, dann der Montag danach. Ein- und Ausgabe sind Texte `YYYY-MM-DD`. Sie liefert aber manchmal ein "
        "falsches Datum. Repariere sie und gib die ganze korrigierte Funktion zurück.\n\n"
        "```js\nfunction fruehesterLiefertag(bestelltag) {\n"
        "  const teile = bestelltag.split('-');\n"
        "  let tag = Number(teile[2]) + 2;\n"
        "  const datum = new Date(bestelltag);\n"
        "  if (datum.getDay() === 5) tag = tag + 1;\n"
        "  return teile[0] + '-' + teile[1] + '-' + String(tag).padStart(2, '0');\n"
        "}\n```",
        [t(f"fruehesterLiefertag('{d}')", earliest(d)) for d in cases],
        "function fruehesterLiefertag(iso) { const [y, m, d] = iso.split('-').map(Number);"
        " const x = new Date(Date.UTC(y, m - 1, d + 2)); if (x.getUTCDay() === 0) x.setUTCDate(x.getUTCDate() + 1);"
        " return x.toISOString().slice(0, 10); }")
    # 10 -- an invoice: discount and tax per rate, each rounded to whole cents
    def half_up(a: int, pct: int) -> int:
        return (a * pct + 50) // 100

    def invoice(pos: List[Dict[str, int]], rabatt: int) -> Dict[str, int]:
        netto = steuer = 0
        for rate in (7, 19):
            n = sum(x["stueck"] * x["preisCent"] for x in pos if x["steuersatz"] == rate)
            n -= half_up(n, rabatt)
            netto, steuer = netto + n, steuer + half_up(n, rate)
        return {"netto": netto, "steuer": steuer, "brutto": netto + steuer}
    r = w.rng("code_invoice")
    cake, box_price = r.choice((2450, 2650, 2850)), r.choice((335, 345, 355))
    mk = lambda n, price, rate: {"stueck": n, "preisCent": price, "steuersatz": rate}      # noqa: E731
    sets = [([mk(3, cake, 7)], 0), ([mk(3, cake, 7), mk(1, box_price, 19)], 0),
            ([mk(7, cake, 7), mk(3, box_price, 19), mk(2, cake - 300, 7)], 3),
            ([mk(1, 995, 7), mk(1, 995, 19)], 5), ([mk(11, cake + 15, 7), mk(7, 135, 19)], 15), ([], 10),
            ([mk(1, 50, 19), mk(1, 50, 7)], 0)]
    add("invoice", "Eine Rechnung mit Rabatt und zwei Steuersätzen",
        "Schreibe `rechnung(positionen, rabattProzent)`. `positionen` ist ein Array von Objekten wie "
        "`{stueck: 3, preisCent: 2650, steuersatz: 7}`; `steuersatz` ist 7 oder 19 (Prozent), `rabattProzent` eine "
        "ganze Zahl von 0 bis 100. So wird gerechnet, alles in ganzen Cent:\n"
        "1. Nettosumme je Steuersatz: Summe aus `stueck * preisCent`.\n"
        "2. Rabatt je Steuersatz: Nettosumme mal `rabattProzent` Prozent, kaufmännisch auf ganze Cent gerundet "
        "(ab einem halben Cent aufrunden). Er wird von der Nettosumme abgezogen.\n"
        "3. Steuer je Steuersatz: die Nettosumme nach Rabatt mal Steuersatz, kaufmännisch auf ganze Cent gerundet.\n"
        "Gib `{netto, steuer, brutto}` zurück: die Summe der Nettosummen nach Rabatt, die Summe der Steuern und "
        "beides zusammen. Für ein leeres Array sind alle drei 0.",
        [t(f"rechnung({_js(pos)}, {rab})", invoice(pos, rab)) for pos, rab in sets],
        "function rechnung(p, r) { const hu = (a, pct) => Math.floor((a * pct + 50) / 100); let netto = 0, steuer = 0;"
        " for (const rate of [7, 19]) { let n = 0; for (const x of p) if (x.steuersatz === rate) n += x.stueck *"
        " x.preisCent; n -= hu(n, r); netto += n; steuer += hu(n, rate); }"
        " return {netto: netto, steuer: steuer, brutto: netto + steuer}; }")

    # 11 -- the next delivery days: from two days after the order, no Sundays, no holidays
    def delivery_days(iso: str, n: int, holidays: List[str]) -> List[str]:
        d, out = dt.date.fromisoformat(iso) + days(2), []
        while len(out) < n:
            if d.weekday() != 6 and d.isoformat() not in holidays:
                out.append(d.isoformat())
            d += days(1)
        return out
    cases = [("2027-03-08", 3, []), ("2027-03-25", 4, ["2027-03-29"]), ("2027-12-22", 5, ["2027-12-25", "2028-01-01"]),
             ("2027-12-30", 2, ["2028-01-01"]), ("2028-02-26", 3, ["2028-02-29"]), ("2027-10-28", 4, []),
             ("2027-05-12", 0, []), ("2027-05-12", 1, ["2027-05-14", "2027-05-15", "2027-05-17"])]
    add("delivery_days", "Die nächsten Liefertage ohne Sonn- und Feiertage",
        "Schreibe `liefertage(bestelltag, anzahl, feiertage)`. `bestelltag` ist ein Datum als Text `YYYY-MM-DD`, "
        "`feiertage` ein Array solcher Texte. Der früheste Liefertag ist zwei Tage nach dem Bestelltag; an "
        "Sonntagen und an Feiertagen wird nicht geliefert. Gib die ersten `anzahl` möglichen Liefertage als Array "
        "von Texten `YYYY-MM-DD` zurück, aufsteigend. Für `anzahl` 0 ein leeres Array. Beispiel: "
        "`liefertage('2027-03-08', 3, [])` ergibt `['2027-03-10', '2027-03-11', '2027-03-12']`.",
        [t(f"liefertage('{d}', {n}, {_js(h)})", delivery_days(d, n, h)) for d, n, h in cases],
        "function liefertage(iso, n, frei) { const [y, m, d] = iso.split('-').map(Number); const out = [];"
        " for (let i = 2; out.length < n; i++) { const x = new Date(Date.UTC(y, m - 1, d + i));"
        " const s = x.toISOString().slice(0, 10); if (x.getUTCDay() !== 0 && !frei.includes(s)) out.push(s); }"
        " return out; }")
    return items


def source(raw: Any) -> Any:
    """The code of an answer: the first code block if there is one, else the whole text; None when there is none.
    An answer in the old form `{"code": "..."}` is read as before."""
    import json
    import re
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.startswith("{") or text.startswith("```json"):
        from ai_serve_benchmark import item as I
        old = I.parse(text)
        if old is not None:
            return old["code"] if isinstance(old.get("code"), str) and old["code"].strip() else None
    block = re.search(r"```[A-Za-z]*[ \t]*\n(.*?)```", text, re.DOTALL)
    if block:
        return block.group(1) if block.group(1).strip() else None
    cut = re.match(r"```[A-Za-z]*[ \t]*\n(.*)", text, re.DOTALL)        # a block that was never closed (cut off)
    return cut.group(1) if cut else text


def check(item: Item, raw: Any, box: "sandbox.Sandbox") -> Dict[str, Any]:
    """Runs the answer's code in the sandbox against the item's test calls."""
    code = source(raw)
    if code is None:
        return {"passed": False, "invalid_json": True, "fields": []}       # nothing that could be run
    out = box.run(code, item.tests)
    n = sum(out["results"])
    return {"passed": n == len(item.tests), "invalid_json": False, "code_error": out["error"],
            "tests": out["results"],
            "fields": [{"field": "tests_passed", "ok": n == len(item.tests), "expected": len(item.tests), "got": n}]}
