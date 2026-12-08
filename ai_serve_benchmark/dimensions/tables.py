"""Computing from tables (Produktion, Einkauf): how many cakes next week, how much cashew that takes, how many
sacks to order and what the order costs. ONE task on three levels (owner, 2026-12-04: few tasks, clearly different
in difficulty; no handholding).

_sheet() knows six additions (its depth), each keeping everything before it:

  1  three lines of pieces per cake sort, the cashew per cake; the free stock; one price per sack and the freight
  2  + the plan as a table of days (with last week's line for comparison), the recipe as a table of ingredients
  3  + the stock is given in full, part of it is set aside
  4  + the price per sack depends on how many sacks are ordered
  5  + two notes change the plan after the table was written
  6  + a second supplier's offer that looks cheaper and is not (or looks dearer and is not)

Run k is the same week on every level, so the four expected numbers are identical. The benchmark runs DEPTHS.

build_all() keeps the earlier single tasks; they are not part of a run."""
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


DEPTHS = (1, 3, 6)        # from a run of all six depths, 2026-12-04
STEPS = ("leicht: Stück je Sorte, Cashew je Kuchen, freier Lagerbestand, ein Preis je Sack",
         "mittel: der Plan als Tabelle der Wochentage, das Rezept als Zutatenliste, ein Teil des Lagers ist "
         "zurückgelegt",
         "schwer: dazu Staffelpreise je Sack, zwei Nachträge zum Plan und ein zweites Angebot")
# rechenweg comes first and is not scored: with thinking off a model has nowhere else to add up fifteen numbers
# (measured 2026-12-04 without it: no model of six solved the plan as a table of days, not once)
LADDER_SCHEMA = _obj(rechenweg={"type": "string"}, kuchen_gesamt=INT, cashew_bedarf_kg=NUM, saecke=INT,
                     kosten_eur=NUM)
SACK_KG = 10


def ladder_system(w: World) -> str:
    return (f"Du arbeitest in der Produktionsplanung von {COMPANY}, einer Manufaktur für vegane Käsekuchen. "
            f"{w.today_line()}\n\nRechne genau mit den angegebenen Zahlen. Cashewkerne bestellen wir in ganzen "
            f"Säcken, nur so viele, wie für die Woche fehlen, und dort, wo die Bestellung am wenigsten kostet. "
            "Geldbeträge in Euro mit zwei Nachkommastellen. Antworte nur mit dem JSON-Objekt.")


def _week_case(w: World, seed: int) -> Dict[str, Any]:
    r = w.rng(f"tab_case:{seed}")
    flavours = r.sample(list(FLAVOURS), 3)
    days_ = [[r.randrange(6, 22) for _ in flavours] for _ in range(5)]          # the plan that applies
    # one amount for every cake: three products and their sum in the head failed every model on the easiest
    # depth (measured 2026-12-04, thinking off) -- the levels are about reading the sheet, not long multiplication
    grams = r.choice((400, 450, 500))
    totals = [sum(day[i] for day in days_) for i in range(3)]
    need_g = sum(totals) * grams
    short_sacks = (1, 2, 3, 4, 5, 6, 7, 8)[(seed * 5) % 8]
    short_sacks = max(1, min(short_sacks, int((need_g / 1000 - 15) // SACK_KG)))    # some stock is always there
    free = (need_g - (short_sacks - 1) * SACK_KG * 1000 - r.randrange(1500, 8500)) // 1000      # whole kg
    sacks = math.ceil((need_g / 1000 - free) / SACK_KG)
    tiers = sorted(r.sample(range(7200, 9600, 100), 3), reverse=True)           # cents per sack: 1-2, 3-5, from 6
    price = tiers[0] if sacks <= 2 else tiers[1] if sacks <= 5 else tiers[2]
    freight = r.choice((1900, 2400, 2900))
    cost = sacks * price + freight
    return {"flavours": flavours, "days": days_, "grams": grams, "totals": totals, "need_kg": need_g / 1000,
            "free": free, "sacks": sacks, "tiers": tiers, "price": price, "freight": freight, "cost": cost}


def _sheet(w: World, seed: int, depth: int) -> str:
    case = _week_case(w, seed)
    r = w.rng(f"tab_noise:{seed}")              # one stream for all depths: a depth only adds, never redraws
    fl, names = case["flavours"], [FLAVOURS[f] for f in case["flavours"]]
    oil, juice, sugar = r.choice((90, 110, 130)), r.choice((40, 60, 80)), r.choice((70, 85, 95))
    last_week = [t + r.randrange(-9, 10) for t in case["totals"]]
    aside = r.choice((4, 6, 8, 12))
    minus_day, minus_f, minus_n = r.randrange(5), r.randrange(3), r.choice((2, 3, 4))
    plus_day, plus_f, plus_n = r.randrange(5), r.randrange(3), r.choice((3, 5, 6))
    shop = r.choice(w.customers).name
    # the other offer: either cheaper per sack with freight that eats it up, or free delivery at a higher price
    lure = r.randrange(2)
    other_price = case["price"] - r.choice((200, 300)) if lure else case["price"] + r.choice((300, 400))
    other_freight = 0 if not lure else case["freight"] + (case["price"] - other_price) * case["sacks"] + r.choice((500, 900))
    if not lure and other_price * case["sacks"] <= case["cost"]:
        other_price = case["cost"] // case["sacks"] + r.choice((150, 250))
    parts: List[str] = []
    if depth < 2:
        rows = "\n".join(f"| {n} | {t} |" for n, t in zip(names, case["totals"]))
        parts.append(f"Produktion nächste Woche:\n| Sorte | Stück |\n|---|---|\n{rows}\n\nJe Kuchen brauchen wir "
                     f"{case['grams']} g Cashewkerne.")
    else:
        plan = [list(day) for day in case["days"]]
        if depth >= 5:                          # the table is the plan before the two notes
            plan[minus_day][minus_f] += minus_n
            plan[plus_day][plus_f] = max(0, plan[plus_day][plus_f] - plus_n)
            real_plus = case["days"][plus_day][plus_f] - plan[plus_day][plus_f]
        rows = "\n".join(f"| {WEEKDAYS[i]} | " + " | ".join(map(str, plan[i])) + " |" for i in range(5))
        parts.append(f"Wochenplan nächste Woche (Stück je Tag):\n| Tag | {' | '.join(names)} |\n|---|---|---|---|\n"
                     f"{rows}\n| Vorwoche gesamt | " + " | ".join(map(str, last_week)) + " |")
        if depth >= 5:
            parts.append(f"Nachträge der Produktion:\n- {shop} hat am {WEEKDAYS[minus_day]} {minus_n} "
                         f"{names[minus_f]} abbestellt.\n- Am {WEEKDAYS[plus_day]} kommen {real_plus} "
                         f"{names[plus_f]} für eine Messe dazu.")
        parts.append(f"Grundmasse je Kuchen (alle Sorten):\n| Zutat | Menge |\n|---|---|\n| Kokosöl | {oil} g |\n"
                     f"| Cashewkerne | {case['grams']} g |\n| Zucker | {sugar} g |\n| Zitronensaft | {juice} ml |")
    parts.append(f"Lager: {case['free']} kg Cashewkerne frei verfügbar." if depth < 3 else
                 f"Lager: {case['free'] + aside} kg Cashewkerne, davon sind {aside} kg für die Muster der Messe "
                 f"zurückgelegt.")
    t = case["tiers"]
    if depth < 4:
        offer = (f"Cashewkerne gibt es in Säcken zu {SACK_KG} kg: {euro(case['price'])} € je Sack, dazu "
                 f"{euro(case['freight'])} € Fracht je Lieferung.")
    else:
        offer = (f"Angebot Nordkap Nuts, Säcke zu {SACK_KG} kg:\n| Säcke je Bestellung | Preis je Sack |\n|---|---|\n"
                 f"| 1–2 | {euro(t[0])} € |\n| 3–5 | {euro(t[1])} € |\n| ab 6 | {euro(t[2])} € |\n"
                 f"Fracht je Lieferung: {euro(case['freight'])} €.")
    parts.append(offer)
    if depth >= 6:
        parts.append(f"Angebot Cashew-Kontor Elbe, Säcke zu {SACK_KG} kg: {euro(other_price)} € je Sack, "
                     + (f"Fracht je Lieferung: {euro(other_freight)} €." if other_freight else "Lieferung frei Haus."))
    parts.append("Wie viele Kuchen produzieren wir nächste Woche insgesamt, wie viel Kilogramm Cashewkerne brauchen "
                 "wir dafür, wie viele Säcke bestellen wir, und was kostet diese Bestellung insgesamt?")
    return "\n\n".join(parts)


def ladder_expected(w: World, seed: int) -> Dict[str, Any]:
    case = _week_case(w, seed)
    return {"kuchen_gesamt": sum(case["totals"]), "cashew_bedarf_kg": case["need_kg"], "saecke": case["sacks"],
            "kosten_eur": case["cost"] / 100}


def build(w: World) -> List[Item]:
    from ai_serve_benchmark.item import ladder
    sys = ladder_system(w)
    def make(seed: int, depth: int) -> Item:
        want = ladder_expected(w, seed)
        # only the four numbers are compared; the working is the model's own business
        return Item("", ID, "", sys, _sheet(w, seed, depth), LADDER_SCHEMA, want,
                    derive=lambda answer: {k: answer.get(k) for k in want},
                    reference=dict(want, rechenweg="(Musterlösung ohne Rechenweg)"))
    return ladder(ID, STEPS, DEPTHS, make)


def build_all(w: World) -> List[Item]:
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
