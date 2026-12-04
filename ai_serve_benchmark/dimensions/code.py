"""Code (IT): small JavaScript functions for the web shop -- write one, or repair a broken one. The answer is
`{"code": "..."}`; the code runs in the browser sandbox (sandbox.py) against test calls, and an item is solved when
every call returns the expected value. What the code looks like is not judged.

Easy first: a price; tier prices; a format check; whole crates; a German amount parsed; sums per flavour. Harder: a
shelf-life date across a month end and a summer-time change; money summed without floating-point drift; a delivery
date that skips Sundays (a given function with a bug).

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
SCHEMA: Dict[str, Any] = {"type": "object", "additionalProperties": False, "required": ["code"],
                          "properties": {"code": {"type": "string"}}}


def available() -> str:
    return sandbox.available()


def system(w: World) -> str:
    return (f"Du programmierst für den Webshop von {COMPANY}, einer Manufaktur für vegane Käsekuchen. Schreibe "
            "JavaScript ohne Bibliotheken. Antworte nur mit dem JSON-Objekt "
            '{"code": "..."}: der vollständige Quelltext der verlangten Funktion als normale Funktionsdeklaration '
            "(`function name(...) {...}`; Hilfsfunktionen sind erlaubt) – kein `export`, kein `window`, kein DOM, "
            "ohne Erklärung, ohne Markdown.")


def _js(v: Any) -> str:
    import json
    return json.dumps(v, ensure_ascii=False)


def build(w: World) -> List[Item]:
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

    # 2 -- tier prices
    r = w.rng("code_tier")
    p1, p2, p3 = r.choice((2450, 2650)), r.choice((2290, 2390)), r.choice((2090, 2190))
    tier = lambda n: p1 if n < 10 else p2 if n < 20 else p3      # noqa: E731
    add("tier_price", "Staffelpreise",
        f"Schreibe `stueckPreis(stueck)`: Stückpreis in Cent je Kuchen nach Bestellmenge – 1 bis 9 Stück: {p1}, "
        f"10 bis 19 Stück: {p2}, ab 20 Stück: {p3}.",
        [t(f"stueckPreis({n})", tier(n)) for n in (1, 9, 10, 19, 20, 75)],
        f"function stueckPreis(n) {{ return n < 10 ? {p1} : n < 20 ? {p2} : {p3}; }}")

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
    return items


def check(item: Item, raw: Any, box: "sandbox.Sandbox") -> Dict[str, Any]:
    """Runs the answer's code in the sandbox against the item's test calls."""
    from ai_serve_benchmark import item as I
    answer = I.parse(raw)
    if answer is None or not isinstance(answer.get("code"), str):
        return {"passed": False, "invalid_json": True, "fields": []}
    out = box.run(answer["code"], item.tests)
    n = sum(out["results"])
    return {"passed": n == len(item.tests), "invalid_json": False, "code_error": out["error"],
            "fields": [{"field": "tests_passed", "ok": n == len(item.tests), "expected": len(item.tests), "got": n}]}
