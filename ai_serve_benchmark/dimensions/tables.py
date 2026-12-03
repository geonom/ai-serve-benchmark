"""Computing from tables (Produktion, Einkauf): a recipe, a week plan, a price list or the stock is given, the model
returns numbers. Every expected value is computed when the table is built.

Easy first: scaling a recipe; summing a column; a tier price; a date from a shelf life; stock against demand;
rounding up to whole crates; oven runs with a changeover; two suppliers compared with freight."""
from __future__ import annotations

import math
from typing import Any, Dict, List

from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import COMPANY, FLAVOURS, WEEKDAYS, World, days, euro

ID = "tables"
TITLE = "Rechnen aus Tabellen"
SAMPLING_TASK = "reasoning"      # which of the maker's recommended sampling sets applies (sampling.py)


def system(w: World) -> str:
    return (f"Du arbeitest in der Produktionsplanung von {COMPANY}, einer Manufaktur für vegane Käsekuchen. "
            f"{w.today_line()}\n\nRechne genau mit den angegebenen Zahlen. Geldbeträge in Euro mit zwei "
            "Nachkommastellen, Daten als YYYY-MM-DD. Antworte nur mit dem JSON-Objekt.")


def _obj(**props: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


NUM, INT, DATE = {"type": "number"}, {"type": "integer"}, {"type": "string", "description": "YYYY-MM-DD"}


def build(w: World) -> List[Item]:
    sys, items = system(w), []

    def add(name: str, title: str, text: str, schema: Dict[str, Any], expected: Dict[str, Any]) -> None:
        items.append(Item(f"{ID}/{name}", ID, title, sys, text, schema, expected))

    # 1 -- scaling a recipe
    r = w.rng("tab_recipe")
    cashew, oil, cakes = r.choice((380, 420, 460)), r.choice((90, 110, 130)), r.choice((35, 45, 60))
    add("recipe", "Ein Rezept hochrechnen",
        f"Rezept für einen Kuchen mit 26 cm:\n| Zutat | Menge |\n|---|---|\n| Cashewkerne | {cashew} g |\n"
        f"| Kokosöl | {oil} g |\n| Zitronensaft | 60 ml |\n\nWie viel Kilogramm Cashewkerne und wie viel Kilogramm "
        f"Kokosöl brauchen wir für {cakes} Kuchen?",
        _obj(cashew_kg=NUM, kokosoel_kg=NUM), {"cashew_kg": cashew * cakes / 1000, "kokosoel_kg": oil * cakes / 1000})

    # 2 -- a week plan: a column sum and the busiest day
    r = w.rng("tab_week")
    flav = r.sample(list(FLAVOURS), 3)
    plan = [[r.randrange(4, 30) for _ in flav] for _ in range(5)]
    busiest = max(range(5), key=lambda i: sum(plan[i]))
    while sorted(map(sum, plan))[-1] == sorted(map(sum, plan))[-2]:      # no tie for the busiest day
        plan[busiest][0] += 1
    rows = "\n".join(f"| {WEEKDAYS[i]} | " + " | ".join(map(str, plan[i])) + " |" for i in range(5))
    add("week_plan", "Eine Spalte summieren, den stärksten Tag finden",
        f"Wochenplan (Stück je Tag):\n| Tag | {' | '.join(FLAVOURS[f] for f in flav)} |\n|---|---|---|---|\n{rows}\n\n"
        f"Wie viele {FLAVOURS[flav[1]]} produzieren wir in der Woche insgesamt? An welchem Tag produzieren wir "
        f"insgesamt die meisten Kuchen, und wie viele sind es an diesem Tag?",
        _obj(summe_sorte=INT, staerkster_tag={"type": "string", "enum": list(WEEKDAYS[:5])}, stueck_am_tag=INT),
        {"summe_sorte": sum(row[1] for row in plan), "staerkster_tag": WEEKDAYS[busiest],
         "stueck_am_tag": sum(plan[busiest])})

    # 3 -- tier prices
    r = w.rng("tab_tier")
    base, t2, t3, n = r.choice((2450, 2650, 2890)), r.choice((2290, 2390)), r.choice((2090, 2190)), r.choice((12, 18, 24))
    unit = base if n < 10 else t2 if n < 20 else t3
    add("tier_price", "Staffelpreise anwenden",
        f"Preisliste Kuchen 26 cm (netto je Stück):\n| Menge je Bestellung | Preis |\n|---|---|\n| 1–9 Stück | "
        f"{euro(base)} € |\n| 10–19 Stück | {euro(t2)} € |\n| ab 20 Stück | {euro(t3)} € |\n\nEine Konditorei "
        f"bestellt {n} Stück. Wie hoch ist der Stückpreis, und wie hoch ist der Nettobetrag der Bestellung?",
        _obj(stueckpreis_eur=NUM, netto_eur=NUM), {"stueckpreis_eur": unit / 100, "netto_eur": unit * n / 100})

    # 4 -- a date from a shelf life
    r = w.rng("tab_shelf")
    made, life, lead = w.today + days(r.randrange(1, 5)), r.choice((6, 7, 9)), 1
    add("shelf_date", "Ein Datum aus der Haltbarkeit",
        f"Eine Charge Blaubeere wird am {w.date_long(made)} hergestellt und am Tag danach ausgeliefert. Gekühlt ist "
        f"sie {life} Tage ab Lieferung haltbar (der Liefertag zählt als Tag 1).\n\nAn welchem Datum wird geliefert, "
        f"und was ist der letzte Tag der Haltbarkeit?",
        _obj(liefertag=DATE, letzter_tag=DATE),
        {"liefertag": (made + days(lead)).isoformat(), "letzter_tag": (made + days(lead + life - 1)).isoformat()})

    # 5 -- stock against demand
    r = w.rng("tab_stock")
    stock, per_cake, orders = r.choice((38, 46, 52)), r.choice((0.42, 0.46)), r.choice((110, 125, 140))
    need = round(orders * per_cake, 2)
    add("stock", "Reicht der Lagerbestand?",
        f"Lager: {stock} kg Cashewkerne. Bedarf je Kuchen: {str(per_cake).replace('.', ',')} kg. Für nächste Woche "
        f"sind {orders} Kuchen bestellt.\n\nWie viel Kilogramm Cashewkerne brauchen wir, reicht der Bestand, und "
        f"wie viel Kilogramm fehlen (0, wenn nichts fehlt)?",
        _obj(bedarf_kg=NUM, reicht={"type": "boolean"}, fehlmenge_kg=NUM),
        {"bedarf_kg": need, "reicht": need <= stock, "fehlmenge_kg": round(max(0.0, need - stock), 2)})

    # 6 -- whole crates
    r = w.rng("tab_crates")
    small, large = r.choice((14, 20, 26)), r.choice((9, 10, 14))
    add("crates", "Auf ganze Kisten aufrunden",
        f"Eine 6er-Transportkiste fasst sechs Kuchen bis 20 cm oder vier Kuchen mit 26 cm. Größen werden nicht "
        f"gemischt.\n\nBestellung: {small} Kuchen mit 20 cm und {large} Kuchen mit 26 cm. Wie viele Kisten brauchen "
        f"wir für die kleinen, wie viele für die großen und wie viele insgesamt?",
        _obj(kisten_20cm=INT, kisten_26cm=INT, kisten_gesamt=INT),
        {"kisten_20cm": math.ceil(small / 6), "kisten_26cm": math.ceil(large / 4),
         "kisten_gesamt": math.ceil(small / 6) + math.ceil(large / 4)})

    # 7 -- oven runs with a changeover between runs
    r = w.rng("tab_oven")
    bases, per_run, bake, change = r.choice((50, 64, 78)), r.choice((12, 18)), 14, r.choice((5, 6))
    runs = math.ceil(bases / per_run)
    add("oven", "Ofengänge mit Wechselzeit",
        f"Der Ofen fasst {per_run} Böden je Ofengang. Ein Ofengang dauert {bake} Minuten; zwischen zwei Ofengängen "
        f"liegen {change} Minuten Wechselzeit (nach dem letzten Ofengang nicht mehr).\n\nWir backen {bases} Böden. "
        f"Wie viele Ofengänge sind nötig, und wie viele Minuten dauert es vom Start des ersten bis zum Ende des "
        f"letzten Ofengangs?",
        _obj(ofengaenge=INT, minuten=INT), {"ofengaenge": runs, "minuten": runs * bake + (runs - 1) * change})

    # 8 -- two suppliers with freight
    r = w.rng("tab_supplier")
    kg = r.choice((200, 300, 400))
    pa, fa, pb, fb = r.choice((684, 698)), r.choice((4500, 6000)), r.choice((712, 725)), 0
    total_a, total_b = kg * pa + fa, kg * pb + fb
    if total_a == total_b:
        total_a += 100
        fa += 100
    add("suppliers", "Zwei Angebote mit Fracht vergleichen",
        f"Angebote für Bio-Cashewbruch:\n| Lieferant | Preis je kg | Fracht je Lieferung |\n|---|---|---|\n"
        f"| Nordkap Nuts | {euro(pa)} € | {euro(fa)} € |\n| Cashew-Kontor Elbe | {euro(pb)} € | frei Haus |\n\n"
        f"Wir bestellen {kg} kg in einer Lieferung. Was kostet die Lieferung bei jedem Lieferanten insgesamt, und "
        f"welcher ist günstiger?",
        _obj(nordkap_eur=NUM, elbe_eur=NUM, guenstiger={"type": "string", "enum": ["nordkap", "elbe"]}),
        {"nordkap_eur": total_a / 100, "elbe_eur": total_b / 100,
         "guenstiger": "nordkap" if total_a < total_b else "elbe"})
    return items
