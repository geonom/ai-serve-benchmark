"""Checking a supplier's invoice against our order and what arrived (Buchhaltung): which articles are billed in a
larger quantity than ordered and received, which at a higher price than ordered, which were never ordered -- and
what we pay. ONE task on three levels (owner, 2026-12-04: few tasks, clearly different in difficulty; no
handholding: the rule of what we pay stands in the prompt, where the papers disagree is not said).

_papers() knows six additions (its depth), each keeping everything before it:

  1  one table: per article what was ordered, at which price, what arrived, what is billed at which price
  2  three papers instead -- order, delivery note, invoice -- with the same names in the same sequence
  3  + the supplier's papers use the supplier's own names and article numbers, each paper in its own sequence
  4  + the invoice bills in kilograms or litres at a price per kilogram, the order in sacks, buckets, boxes
  5  + the goods came in two deliveries (two delivery notes); the invoice carries tax and a gross total
  6  + the order names a list price and, in its terms, a discount on one article

Run k is the same purchase on every level, so the expected answer is identical. The benchmark runs DEPTHS."""
from __future__ import annotations

from typing import Any, Dict, List

from ai_serve_benchmark.item import Item, ladder
from ai_serve_benchmark.world import COMPANY, World, days, euro

ID = "matching"
TITLE = "Belege abgleichen"
SAMPLING_TASK = "reasoning"

DEPTHS = (1, 4, 6)        # from a run of all six depths, 2026-12-05
STEPS = ("leicht: eine Tabelle – je Artikel bestellt, angekommen, berechnet, mit beiden Preisen",
         "mittel: Bestellung, Lieferschein und Rechnung als drei Belege; der Lieferant benutzt eigene Bezeichnungen "
         "und Artikelnummern und rechnet in Kilogramm ab",
         "schwer: dazu zwei Teillieferungen, Steuer und Bruttosumme auf der Rechnung und ein vereinbarter Rabatt "
         "in den Konditionen der Bestellung")

# id -> (our wording, the supplier's wording, pack, packs, amount per pack, unit, price per unit in cents: low, high)
ARTICLES = {
    "cashew": ("Cashewkerne (Bruch, bio)", "BIO CASHEW BRUCH", "Sack", "Säcke", 10, "kg", 760, 940),
    "kokosoel": ("Kokosöl nativ", "KOKOSFETT NATIV BIO", "Eimer", "Eimer", 10, "kg", 520, 640),
    "haferflocken": ("Haferflocken glutenfrei", "HAFERFL. GLUTENFR.", "Sack", "Säcke", 25, "kg", 180, 240),
    "datteln": ("Datteln entsteint", "DATTELN O. STEIN", "Karton", "Kartons", 5, "kg", 620, 780),
    "zitronensaft": ("Zitronensaft (Direktsaft)", "ZITRONENDIREKTSAFT", "Kanister", "Kanister", 5, "l", 340, 420),
    "agavendicksaft": ("Agavendicksaft", "AGAVENSIRUP HELL", "Kanister", "Kanister", 5, "kg", 480, 600),
    "blaubeeren": ("Blaubeeren tiefgekühlt", "TK HEIDELBEEREN", "Karton", "Kartons", 10, "kg", 540, 680),
    "kakao": ("Kakaopulver", "KAKAO STARK ENTOELT", "Beutel", "Beutel", 5, "kg", 880, 1080),
    "mohn": ("Blaumohn", "MOHNSAAT BLAU", "Sack", "Säcke", 5, "kg", 700, 860),
    "haselnuesse": ("Haselnüsse geröstet", "HASELNUSSKERNE GER.", "Karton", "Kartons", 10, "kg", 1120, 1380),
}
SUPPLIER = "Nordkap Naturkost GmbH"
# per run: how many quantities are wrong (0, 1, 2), a wrong price, an article never ordered, an ordered article
# that has not come and is not billed -- every kind is there several times and absent several times
PATTERNS = ((1, 1, 0, 1), (1, 0, 1, 0), (0, 1, 1, 1), (1, 1, 1, 0), (1, 0, 0, 1), (0, 1, 0, 0),
            (0, 0, 1, 1), (0, 0, 0, 1), (2, 0, 0, 0), (2, 1, 0, 1), (0, 1, 1, 0), (2, 0, 1, 1))


def _obj(**props: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


_LIST = {"type": "array", "items": {"type": "string", "enum": list(ARTICLES)}}
# rechenweg comes first and is not scored: with thinking off a model has nowhere else to add up the lines
SCHEMA = _obj(rechenweg={"type": "string"}, falsche_menge=_LIST, falscher_preis=_LIST, nicht_bestellt=_LIST,
              zahlbetrag_eur={"type": "number"})


def system(w: World) -> str:
    return (f"Du arbeitest in der Buchhaltung von {COMPANY}, einer Manufaktur für vegane Käsekuchen. "
            f"{w.today_line()}\n\nPrüfe die Rechnung des Lieferanten gegen unsere Bestellung und gegen das, was "
            "angekommen ist. Wir bezahlen je Artikel höchstens die Menge, die wir bestellt und auch erhalten haben, "
            "und höchstens den Preis unserer Bestellung. Was wir nicht bestellt haben, bezahlen wir nicht. "
            "Beträge netto in Euro mit zwei Nachkommastellen. Antworte nur mit dem JSON-Objekt.")


def _case(w: World, seed: int) -> Dict[str, Any]:
    """The purchase of run `seed`: per article what was ordered, at which price, what arrived, what is billed."""
    r = w.rng(f"match_case:{seed}")
    n_qty, has_price, has_extra, has_open = PATTERNS[(seed - 1) % len(PATTERNS)]
    ids = r.sample(list(ARTICLES), 6)
    ordered_ids, extra_id = ids[:5], ids[5]
    lines: Dict[str, Dict[str, Any]] = {}
    for a in ordered_ids:
        _, _, _, _, per, _, low, high = ARTICLES[a]
        unit = r.randrange(low, high + 1, 20)                   # cents per kg or litre
        qty = r.randrange(2, 13)
        lines[a] = {"ordered": qty, "price": unit * per, "delivered": qty, "billed": qty, "billed_price": unit * per,
                    "list": None, "pct": 0}
    roles = r.sample(ordered_ids, 5)
    discounted = roles[0]                   # the article with a list price and an agreed discount
    _, _, _, _, per, _, low, high = ARTICLES[discounted]
    pct = r.choice((5, 10))
    listed = r.choice([p for p in range(1000, 40001, 1000) if low * per <= p <= high * per * 1.2])
    lines[discounted].update(price=listed * (100 - pct) // 100, billed_price=listed * (100 - pct) // 100,
                             list=listed, pct=pct)
    if has_price:                           # the invoice bills the list price: the discount was left out
        lines[discounted]["billed_price"] = listed
    if n_qty >= 1:                          # less arrived than ordered, the invoice bills the order
        short = lines[roles[1]]
        short["ordered"] = max(short["ordered"], 4)
        short["billed"] = short["ordered"]
        short["delivered"] = short["ordered"] - r.randrange(1, 3)
    if n_qty >= 2:                          # more arrived than ordered, the invoice bills what arrived
        more = lines[roles[2]]
        more["delivered"] = more["billed"] = more["ordered"] + r.randrange(1, 3)
    if has_open:                            # ordered, not yet delivered, not billed
        lines[roles[3]].update(delivered=0, billed=0)
    extra = None
    if has_extra:
        _, _, _, _, per, _, low, high = ARTICLES[extra_id]
        extra = {"id": extra_id, "qty": r.randrange(1, 4), "price": r.randrange(low, high + 1, 20) * per}
    pay = sum(min(v["ordered"], v["delivered"], v["billed"]) * min(v["price"], v["billed_price"])
              for v in lines.values())
    return {"order": ordered_ids, "lines": lines, "extra": extra, "pay": pay,
            "wrong_qty": [a for a in ordered_ids if lines[a]["billed"] > min(lines[a]["ordered"],
                                                                              lines[a]["delivered"])],
            "wrong_price": [a for a in ordered_ids if lines[a]["billed"] and
                            lines[a]["billed_price"] > lines[a]["price"]],
            "numbers": {a: f"{r.randrange(1000, 9999)}-{r.randrange(10, 99)}" for a in ids},
            "split": r.sample([a for a in ordered_ids if lines[a]["delivered"] >= 2], 2)}


def expected(w: World, seed: int) -> Dict[str, Any]:
    c = _case(w, seed)
    return {"falsche_menge": c["wrong_qty"], "falscher_preis": c["wrong_price"],
            "nicht_bestellt": [c["extra"]["id"]] if c["extra"] else [], "zahlbetrag_eur": c["pay"] / 100}


def _packs(a: str, n: int) -> str:
    _, _, one, many, per, unit, _, _ = ARTICLES[a]
    return f"{n} {one if n == 1 else many} à {per} {unit}"


def _papers(w: World, seed: int, depth: int) -> str:
    c = _case(w, seed)
    r = w.rng(f"match_noise:{seed}")            # one stream for all depths: a depth only adds, never redraws
    lines, extra, order = c["lines"], c["extra"], c["order"]
    order_no, invoice_no = w.order_number(f"match:{seed}").replace("KW", "EK"), w.invoice_number(f"match:{seed}")
    note_no = f"LS-{r.randrange(10000, 99999)}"
    seq_note, seq_invoice = r.sample(order, len(order)), r.sample(order, len(order))
    first_part = {a: r.randrange(1, lines[a]["delivered"]) for a in c["split"]}
    in_first = {a: r.random() < 0.6 for a in order}            # drawn on every depth, used from depth 5 on
    second_no, extra_pos = f"LS-{int(note_no[3:]) + r.randrange(40, 400)}", r.randrange(5)
    name = lambda a, own: ARTICLES[a][0] if own else ARTICLES[a][1]      # noqa: E731
    question = "Prüfe die Rechnung."

    if depth == 1:
        rows = []
        for a in order:
            v = lines[a]
            rows.append(f"| {name(a, True)} | {_packs(a, v['ordered'])} | {euro(v['price'])} € | "
                        + (_packs(a, v["delivered"]) if v["delivered"] else "noch nichts") + " | "
                        + (f"{_packs(a, v['billed'])} | {euro(v['billed_price'])} € |" if v["billed"] else "– | – |"))
        if extra:
            rows.append(f"| {name(extra['id'], True)} | – | – | {_packs(extra['id'], extra['qty'])} | "
                        f"{_packs(extra['id'], extra['qty'])} | {euro(extra['price'])} € |")
        return (f"Lieferant: {SUPPLIER}. Bestellung {order_no}, Rechnung {invoice_no}.\n\n"
                "| Artikel | bestellt | Preis laut Bestellung (je Gebinde) | angekommen | berechnet | berechneter "
                "Preis (je Gebinde) |\n|---|---|---|---|---|---|\n" + "\n".join(rows) + f"\n\n{question}")

    own = depth < 3                             # the supplier's papers in our wording, or in the supplier's
    num = (lambda a: f"{c['numbers'][a]} | ") if depth >= 3 else (lambda a: "")
    head_num = "Art.-Nr. | " if depth >= 3 else ""
    sep_num = "---|" if depth >= 3 else ""

    # --- the order -------------------------------------------------------------------------------------------------
    rows = []
    for a in order:
        v = lines[a]
        shown = v["list"] if depth >= 6 and v["list"] else v["price"]
        rows.append(f"| {num(a)}{name(a, True)} | {_packs(a, v['ordered'])} | {euro(shown)} € |")
    parts = [f"BESTELLUNG {order_no} vom {w.date_long(w.today - days(16))}\n{COMPANY} an {SUPPLIER}\n\n"
             f"| {head_num}Artikel | Menge | Preis je Gebinde |\n|{sep_num}---|---|---|\n" + "\n".join(rows)]
    if depth >= 6:
        d = next(a for a in order if lines[a]["list"])
        parts[0] += (f"\n\nKonditionen: Lieferung frei Haus. Auf {name(d, True)} gilt der vereinbarte Rabatt von "
                     f"{lines[d]['pct']} %. Zahlung 14 Tage netto.")

    # --- what arrived ----------------------------------------------------------------------------------------------
    def note(number: str, day: int, amounts: Dict[str, int], sequence: List[str]) -> str:
        rows_ = [f"| {num(a)}{name(a, own)} | {_packs(a, amounts[a])} |" for a in sequence if amounts.get(a)]
        if extra and extra["id"] in amounts:
            rows_.append(f"| {num(extra['id'])}{name(extra['id'], own)} | {_packs(extra['id'], extra['qty'])} |")
        return (f"LIEFERSCHEIN {number} vom {w.date_long(w.today - days(day))}\n{SUPPLIER} an {COMPANY}, zu Bestellung "
                f"{order_no}\n\n| {head_num}Artikel | Menge |\n|{sep_num}---|---|\n" + "\n".join(rows_))
    arrived = {a: lines[a]["delivered"] for a in order}
    sequence = order if depth < 3 else seq_note
    if depth < 5:
        parts.append(note(note_no, 9, dict(arrived, **({extra["id"]: extra["qty"]} if extra else {})), sequence))
    else:                                       # two deliveries; the sum is what arrived
        one = {a: first_part.get(a, arrived[a]) for a in order if a in first_part or in_first[a]}
        two = {a: arrived[a] - one.get(a, 0) for a in order}
        if extra:
            two[extra["id"]] = extra["qty"]
        if not any(two.get(a) for a in order):  # the second delivery is never empty
            a = c["split"][0]
            one[a], two[a] = first_part[a], arrived[a] - first_part[a]
        parts.append(note(note_no, 9, one, sequence))
        parts.append(note(second_no, 5, two, list(reversed(sequence))))

    # --- the invoice -----------------------------------------------------------------------------------------------
    rows, net = [], 0
    billed = [a for a in (order if depth < 3 else seq_invoice) if lines[a]["billed"]]
    entries = [(a, lines[a]["billed"], lines[a]["billed_price"]) for a in billed]
    if extra:
        entries.insert(min(extra_pos, len(entries)) if depth >= 3 else len(entries),
                       (extra["id"], extra["qty"], extra["price"]))
    for pos, (a, qty, price) in enumerate(entries, start=1):
        per, unit = ARTICLES[a][4], ARTICLES[a][5]
        amount = qty * price
        net += amount
        if depth >= 4:                          # billed by weight or volume, at a price per kilogram or litre
            rows.append(f"| {pos} | {num(a)}{name(a, own)} | {qty * per} {unit} | {euro(price // per)} €/{unit} | "
                        f"{euro(amount)} € |")
        else:
            rows.append(f"| {pos} | {num(a)}{name(a, own)} | {_packs(a, qty)} | {euro(price)} € | {euro(amount)} € |")
    invoice = (f"RECHNUNG {invoice_no} vom {w.date_long(w.today - days(3))}\n{SUPPLIER} an {COMPANY}, zu Bestellung "
               f"{order_no}\n\n| Pos. | {head_num}Artikel | Menge | Einzelpreis | Betrag |\n|---|{sep_num}---|---|---|---|\n"
               + "\n".join(rows) + f"\n\nSumme netto: {euro(net)} €")
    if depth >= 5:
        tax = round(net * 0.07)
        invoice += (f"\nzzgl. 7 % USt.: {euro(tax)} €\nRechnungsbetrag: {euro(net + tax)} €\n\nZahlbar bis "
                    f"{w.date_long(w.today + days(11))} ohne Abzug.")
    parts.append(invoice)
    parts.append(question)
    return "\n\n".join(parts)


def build(w: World) -> List[Item]:
    sys = system(w)

    def make(seed: int, depth: int) -> Item:
        want = expected(w, seed)
        # only the three lists and the amount are compared; the working is the model's own business
        return Item("", ID, "", sys, _papers(w, seed, depth), SCHEMA, want,
                    derive=lambda answer: {k: answer.get(k) for k in want},
                    reference=dict(want, rechenweg="(Musterlösung ohne Rechenweg)"))
    return ladder(ID, STEPS, DEPTHS, make)
