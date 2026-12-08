"""Reading an order out of a mail (Vertrieb): a pastry shop orders, the model fills the form the order system
needs. ONE task on three levels (owner, 2026-12-04: few tasks, clearly different in difficulty; no handholding).

_order_mail() knows six additions (its depth), each keeping everything before it:

  1  a tidy order: a full date, digits, the packaging by its name
  2  + as people write: the date without its year, numbers as words, "26er", "in der Kühlbox"
  3  + a longer mail: cakes, dates and numbers that are mentioned but not ordered
  4  + one line is first written with another quantity or size; a later sentence gives what is wanted
  5  + one more line that the writer drops again further down
  6  + the mail replaces an older order quoted below it (other date, other quantities)
  7  + one quantity is given by last week's ("letzte Woche hatten wir 6, diesmal bitte 4 mehr")
  8  + a second delivery for a later day is announced but not ordered yet
  9  + the first line's quantity is split over two places ("vier für den Laden und zwei für den Marktstand")

Run k is the same order on every level, so the expected form is identical; what changes is how much has to be
read past. Neither the prompt nor the mail says which statement counts. The benchmark runs DEPTHS.

build_all() keeps the earlier single tasks (orders and supplier invoices); they are not part of a run."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import COMPANY, DIAMETERS, FLAVOURS, PACKAGING, WEEKDAYS, World, days, euro

ID = "extraction"
TITLE = "Daten auslesen"
SAMPLING_TASK = "general"      # which of the maker's recommended sampling sets applies (sampling.py)
ORDER_SCHEMA: Dict[str, Any] = {
    "type": "object", "additionalProperties": False,
    "required": ["kundennummer", "liefertermin", "positionen", "aufschrift"],
    "properties": {
        "kundennummer": {"type": ["string", "null"]},
        "liefertermin": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
        "positionen": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["sorte", "durchmesser_cm", "stueck", "verpackung"],
            "properties": {"sorte": {"type": "string", "enum": list(FLAVOURS)},
                           "durchmesser_cm": {"type": "integer", "enum": list(DIAMETERS)},
                           "stueck": {"type": "integer"},
                           "verpackung": {"type": ["string", "null"], "enum": list(PACKAGING) + [None]}}}},
        "aufschrift": {"type": ["string", "null"]}}}
INVOICE_SCHEMA: Dict[str, Any] = {
    "type": "object", "additionalProperties": False,
    "required": ["rechnungsnummer", "netto_eur", "steuer_eur", "brutto_eur", "faellig_am", "iban"],
    "properties": {"rechnungsnummer": {"type": "string"}, "netto_eur": {"type": "number"},
                   "steuer_eur": {"type": "number"}, "brutto_eur": {"type": "number"},
                   "faellig_am": {"type": "string", "description": "YYYY-MM-DD"}, "iban": {"type": "string"}}}

CARDINALS = {2: "zwei", 3: "drei", 4: "vier", 5: "fünf", 6: "sechs", 8: "acht", 10: "zehn", 12: "zwölf",
             16: "sechzehn", 20: "zwanzig", 26: "sechsundzwanzig"}
ORDINALS = ("ersten zweiten dritten vierten fünften sechsten siebten achten neunten zehnten elften zwölften "
            "dreizehnten vierzehnten fünfzehnten sechzehnten siebzehnten achtzehnten neunzehnten zwanzigsten "
            "einundzwanzigsten zweiundzwanzigsten dreiundzwanzigsten vierundzwanzigsten fünfundzwanzigsten "
            "sechsundzwanzigsten siebenundzwanzigsten achtundzwanzigsten neunundzwanzigsten dreißigsten "
            "einunddreißigsten").split()
PACK_PHRASE = {"einzelkarton": "in Einzelkartons", "transportkiste_6": "in der 6er-Transportkiste",
               "mehrweg_kuehlbox": "in der Mehrweg-Kühlbox"}


def order_system(w: World) -> str:
    return (
        f"Du erfasst Bestellungen für {COMPANY}, eine Manufaktur für vegane Käsekuchen. {w.today_line()}\n\n"
        "Fülle das Bestellformular als JSON:\n"
        "- kundennummer: Format K-1234, sonst null\n"
        "- liefertermin: als YYYY-MM-DD, sonst null\n"
        f"- positionen: je Kuchensorte eine Zeile; sorte ist eine von {', '.join(FLAVOURS)}; durchmesser_cm ist "
        f"{', '.join(map(str, DIAMETERS))}; verpackung ist einzelkarton, transportkiste_6 oder mehrweg_kuehlbox – "
        "null, wenn keine genannt ist\n"
        "- aufschrift: der gewünschte Text auf dem Kuchen, wörtlich und ohne Anführungszeichen, sonst null\n"
        "Es gilt der letzte Stand der Nachricht: Korrekturen ersetzen frühere Angaben.\n\n"
        "Antworte nur mit dem JSON-Objekt.")


def invoice_system(w: World) -> str:
    return (
        f"Du erfasst Eingangsrechnungen für die Buchhaltung von {COMPANY}. {w.today_line()}\n\n"
        "Fülle das Formular als JSON: rechnungsnummer; netto_eur, steuer_eur und brutto_eur als Zahlen (die "
        "Summen der ganzen Rechnung); faellig_am als YYYY-MM-DD; iban.\n\n"
        "Antworte nur mit dem JSON-Objekt.")


def _pos(sorte: str, cm: int, stueck: int, verpackung: Optional[str]) -> Dict[str, Any]:
    return {"sorte": sorte, "durchmesser_cm": cm, "stueck": stueck, "verpackung": verpackung}


def _iban(r) -> str:
    return "DE" + "".join(str(r.randrange(10)) for _ in range(20))


def _spaced(iban: str) -> str:
    return " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))


DEPTHS = (2, 5, 9)        # from runs of all nine depths, 2026-12-04
STEPS = ("leicht: eine Bestellung, wie Leute sie schreiben – Datum ohne Jahr, Zahlen als Wörter",
         "mittel: dazu eine längere Mail mit Kuchen und Zahlen, die nicht bestellt werden, eine Angabe, die "
         "später anders lautet, und eine Position, die wieder wegfällt",
         "schwer: dazu die ältere Bestellung im Zitat, eine Menge als „letzte Woche plus zwei“, eine angekündigte "
         "zweite Lieferung und eine Menge, die auf zwei Orte verteilt ist")
WORDS = {1: "einen", 2: "zwei", 3: "drei", 4: "vier", 5: "fünf", 6: "sechs", 7: "sieben", 8: "acht", 9: "neun",
         10: "zehn", 11: "elf", 12: "zwölf", 13: "dreizehn", 14: "vierzehn", 15: "fünfzehn", 16: "sechzehn"}
PACK_SAID = {"einzelkarton": "einzeln im Karton", "transportkiste_6": "in der Sechserkiste",
             "mehrweg_kuehlbox": "in der Kühlbox", None: ""}


def ladder_system(w: World) -> str:
    return (
        f"Du erfasst Bestellungen für {COMPANY}, eine Manufaktur für vegane Käsekuchen. {w.today_line()}\n\n"
        "Fülle das Bestellformular so aus, wie die Bestellung ausgeführt werden soll:\n"
        "- kundennummer: Format K-1234, sonst null\n"
        "- liefertermin: als YYYY-MM-DD, sonst null\n"
        f"- positionen: je Kuchensorte eine Zeile; sorte ist eine von {', '.join(FLAVOURS)}; durchmesser_cm ist "
        f"{', '.join(map(str, DIAMETERS))}; verpackung ist einzelkarton, transportkiste_6 oder mehrweg_kuehlbox – "
        "null, wenn keine genannt ist\n"
        "- aufschrift: der gewünschte Text auf dem Kuchen, wörtlich und ohne Anführungszeichen, sonst null\n\n"
        "Antworte nur mit dem JSON-Objekt.")


def _order_case(w: World, seed: int) -> Dict[str, Any]:
    r = w.rng(f"ex_case:{seed}")
    c = r.choice(w.customers)
    flavours = r.sample(list(FLAVOURS), 5)
    n_pos = (1, 2, 2, 3)[(seed - 1) % 4]
    packs = list(PACKAGING) + [None]
    pos = [_pos(f, r.choice(DIAMETERS), r.choice((2, 3, 4, 5, 6, 8, 10, 12)), r.choice(packs)) for f in flavours[:n_pos]]
    wish = (None, f"Alles Gute, {r.choice(('Mira', 'Jonas', 'Oma Hilde', 'Team Küche'))}!",
            None, f"{r.choice((25, 30, 40, 50))} Jahre {c.name.split()[-1]}")[(seed - 1) % 4 if seed % 3 else 0]
    return {"customer": c, "number": c.number if seed % 4 else None, "day": w.day(r.choice((2, 3, 4, 5, 8, 9, 10, 11, 12))),
            "pos": pos, "dropped": flavours[3], "mentioned": flavours[4], "wish": wish}


def _line(p: Dict[str, Any], said: bool, n: Optional[int] = None, cm: Optional[int] = None) -> str:
    n, cm = n or p["stueck"], cm or p["durchmesser_cm"]
    if not said:
        pack = f", Verpackung: {PACKAGING[p['verpackung']]}" if p["verpackung"] else ""
        return f"{n} × {FLAVOURS[p['sorte']]}, {cm} cm{pack}"
    count = WORDS[n] if n > 1 else "einen"
    pack = (" " + PACK_SAID[p["verpackung"]]) if p["verpackung"] else ""
    return f"{count} {FLAVOURS[p['sorte']]} in {cm}er Größe{pack}" if n > 1 else f"einen {cm}er {FLAVOURS[p['sorte']]}{pack}"


def _order_mail(w: World, seed: int, depth: int) -> str:
    case = _order_case(w, seed)
    r = w.rng(f"ex_noise:{seed}")               # one stream for all depths: a depth only adds, never redraws
    c, pos, said = case["customer"], case["pos"], depth >= 2
    first = pos[0]
    wrong_cm = r.choice([x for x in DIAMETERS if x != first["durchmesser_cm"]])
    wrong_n = first["stueck"] + r.choice((2, 4))
    by_size, old_day = r.randrange(2) or len(pos) == 1, w.day((case["day"] - w.today).days + r.choice((1, 2)))
    old_n, gone_n, seen_n, phone = r.choice((3, 5, 7, 9)), r.choice((2, 3, 4)), r.choice((7, 9, 11)), r.randrange(2000, 9999)
    # the day stays a date on every depth: working a date out from "Donnerstag nächster Woche" failed nearly every
    # model in every run (measured 2026-12-04) and so decided all higher levels alone -- one factor for everything
    when = w.date_weekday(case["day"]) if said else f"den {w.date_long(case['day'])}"
    more, later_n = r.choice((2, 3, 4)), r.choice((15, 20, 25))
    lines = [_line(p, said) for p in pos]
    fix = ""
    if depth >= 4:                              # the first line is written with another quantity or size
        lines[0] = _line(first, said, cm=wrong_cm) if by_size else _line(first, said, n=wrong_n)
        fix = (f"Vom {FLAVOURS[first['sorte']]} nehmen wir doch lieber die {first['durchmesser_cm']}er, die passen "
               f"besser in unsere Vitrine." if by_size else
               f"Vom {FLAVOURS[first['sorte']]} reichen uns {WORDS[first['stueck']] if first['stueck'] > 1 else 'einer'}"
               f"{'' if first['stueck'] > 1 else ''}, am Wochenende ist hier wenig los.")
    if depth >= 7:                              # the last line's quantity is last week's plus some more
        last = pos[-1]
        shown_cm = wrong_cm if len(pos) == 1 else last["durchmesser_cm"]     # the only line: its size is put right later
        pack = (" " + PACK_SAID[last["verpackung"]]) if last["verpackung"] else ""
        was = last["stueck"] - more if last["stueck"] > more else last["stueck"] + more
        change = f"{WORDS[more]} mehr" if last["stueck"] > more else f"{WORDS[more]} weniger"
        lines[-1] = (f"{FLAVOURS[last['sorte']]} in {shown_cm}er Größe{pack} – letzte Woche hatten wir "
                     f"{WORDS[was] if was > 1 else 'einen'}, diesmal bitte {change}")
    if depth >= 9:
        whole = first["stueck"] if by_size else wrong_n      # the quantity the first line is written with
        a = whole // 2 + r.choice((0, 1)) if whole > 3 else 1
        pack = (" " + PACK_SAID[first["verpackung"]]) if first["verpackung"] else ""
        shown = wrong_cm if by_size else first["durchmesser_cm"]
        lines[0] = (f"{FLAVOURS[first['sorte']]} in {shown}er Größe{pack}, und zwar {WORDS[a] if a > 1 else 'einen'} "
                    f"für den Laden und {WORDS[whole - a] if whole - a > 1 else 'einen'} für "
                    f"den Marktstand")
    drop = ""
    if depth >= 5:                              # one more line, dropped again further down
        gone = _pos(case["dropped"], 20, gone_n, None)
        lines.insert(1, _line(gone, said))
        drop = f"Den {FLAVOURS[case['dropped']]} lassen wir diesmal weg, der lief zuletzt schlecht."
    order = (f"für {when} brauchen wir:\n" + "\n".join("- " + x for x in lines) if seed % 2 else
             f"wir bestellen für {when} " + " und ".join(lines) + ".")
    wish = f"Auf den {FLAVOURS[pos[-1]['sorte']]} bitte „{case['wish']}“ schreiben." if case["wish"] else ""
    before = (f"danke für die letzte Lieferung, alles kam gut an. Vom {FLAVOURS[case['mentioned']]} hatten wir "
              f"{seen_n} Stück in der Auslage, die waren am Samstag um elf schon weg.") if depth >= 3 else ""
    after = (f"Für den {w.date_long(w.day(20))} planen wir eine größere Feier, dazu melde ich mich noch. Unsere "
             f"neue Durchwahl ist übrigens -{phone}.") if depth >= 3 else ""
    opening = "die Feier wurde verlegt, deshalb werfe ich unsere Bestellung von unten noch einmal um." if depth >= 6 else ""
    later = (f"Für {w.date_weekday(w.day((case['day'] - w.today).days + 7))} bräuchten wir wahrscheinlich noch "
             f"einmal {later_n} {FLAVOURS[pos[0]['sorte']]} in 26er Größe, das hängt aber noch an einer Zusage – "
             f"ich melde mich dazu.") if depth >= 8 else ""
    body = [x for x in (opening, before, order, fix, wish, drop, later, after) if x]
    body = [body[0]] + [x[0].upper() + x[1:] for x in body[1:]]
    sign = f"{c.contact}\n{c.name}" + (f"\nKundennummer {case['number']}" if case["number"] else f"\nTel. 0{phone} 55{seen_n}")
    text = "Hallo,\n\n" + "\n\n".join(body) + f"\n\nViele Grüße\n{sign}"
    if depth >= 6:                              # the older order, quoted: another day, other quantities
        old = [_line(dict(p, stueck=p["stueck"] + (1 if i else old_n)), False) for i, p in enumerate(pos)]
        text += (f"\n\n> Am {w.date_long(w.today - days(4))} schrieb {c.contact}:\n> Guten Tag, wir bestellen für den "
                 f"{w.date_long(old_day)}:\n> " + "\n> ".join(old))
    return text


def order_expected(w: World, seed: int) -> Dict[str, Any]:
    case = _order_case(w, seed)
    return {"kundennummer": case["number"], "liefertermin": case["day"].isoformat(), "positionen": case["pos"],
            "aufschrift": case["wish"]}


def build(w: World) -> List[Item]:
    from ai_serve_benchmark.item import ladder
    sys = ladder_system(w)
    return ladder(ID, STEPS, DEPTHS, lambda seed, depth: Item(
        "", ID, "", sys, _order_mail(w, seed, depth), ORDER_SCHEMA, order_expected(w, seed)))


def build_all(w: World) -> List[Item]:
    items: List[Item] = []

    def order(name: str, title: str, text: str, kundennummer, liefertermin, positionen, aufschrift=None) -> None:
        items.append(Item(f"{ID}/{name}", ID, title, order_system(w), text, ORDER_SCHEMA,
                          {"kundennummer": kundennummer,
                           "liefertermin": liefertermin.isoformat() if liefertermin else None,
                           "positionen": positionen, "aufschrift": aufschrift}))

    def two_flavours(r) -> Tuple[str, str]:
        a, b = r.sample(list(FLAVOURS), 2)
        return a, b

    # 1 -- one line, a full date
    r, c = w.rng("ex_simple"), w.customer("ex_simple")
    f, cm, n, d = r.choice(list(FLAVOURS)), r.choice(DIAMETERS), r.choice((4, 6, 8)), w.day(r.randrange(7, 14))
    order("order_simple", "Eine Bestellung mit einer Position",
          f"Guten Tag,\n\nbitte liefern Sie uns am {w.date_long(d)} {n} Stück {FLAVOURS[f]} mit {cm} cm "
          f"Durchmesser, {PACK_PHRASE['einzelkarton']}.\n\nUnsere Kundennummer: {c.number}\n\nViele Grüße\n"
          f"{c.contact}, {c.name}",
          c.number, d, [_pos(f, cm, n, "einzelkarton")])

    # 2 -- two lines, different packaging, a date without the year
    r, c = w.rng("ex_two"), w.customer("ex_two")
    (f1, f2), d = two_flavours(r), w.day(r.randrange(8, 13))
    n1, n2 = r.choice((6, 12)), r.choice((2, 3, 4))
    order("order_two_lines", "Zwei Positionen, Datum ohne Jahr",
          f"Hallo,\n\nfür {w.date_weekday(d)} brauchen wir:\n- {n1} × {FLAVOURS[f1]}, 26 cm, "
          f"{PACK_PHRASE['transportkiste_6']}\n- {n2} × {FLAVOURS[f2]}, 16 cm, {PACK_PHRASE['einzelkarton']}\n\n"
          f"Danke!\n{c.contact}\n{c.name} · Kd.-Nr. {c.number}",
          c.number, d, [_pos(f1, 26, n1, "transportkiste_6"), _pos(f2, 16, n2, "einzelkarton")])

    # 3 -- a correction in the PS
    r, c = w.rng("ex_ps"), w.customer("ex_ps")
    (f1, f2), d = two_flavours(r), w.day(r.randrange(7, 12))
    n1, n2 = r.choice((5, 6, 8)), r.choice((2, 4))
    order("order_ps", "Eine Korrektur im PS",
          f"Guten Morgen,\n\nwir bestellen für den {w.date_long(d)}: {n1} Stück {FLAVOURS[f1]} in 20 cm und {n2} "
          f"Stück {FLAVOURS[f2]} in 20 cm, alles {PACK_PHRASE['mehrweg_kuehlbox']}.\n\nGruß\n{c.contact}, {c.name}\n"
          f"Kundennummer {c.number}\n\nPS: Den {FLAVOURS[f1]} bitte doch in 26 cm statt 20 cm.",
          c.number, d, [_pos(f1, 26, n1, "mehrweg_kuehlbox"), _pos(f2, 20, n2, "mehrweg_kuehlbox")])

    # 4 -- a relative date and a lettering; no packaging, no customer number
    r, c = w.rng("ex_rel"), w.customer("ex_rel")
    f, name = r.choice(list(FLAVOURS)), r.choice(("Mira", "Jonas", "Oma Hilde", "Team Küche"))
    wish = f"Alles Gute, {name}!"
    order("order_relative_date", "„Übermorgen“ und eine Aufschrift",
          f"Hallo,\n\nkurzfristig: Wir bräuchten übermorgen einen {FLAVOURS[f]} mit 26 cm. Oben drauf bitte die "
          f"Aufschrift „{wish}“.\n\nGeht das noch? Danke!\n{c.contact} von {c.name}",
          None, w.today + days(2), [_pos(f, 26, 1, None)], wish)

    # 5 -- a reply above the quoted older mail
    r, c = w.rng("ex_thread"), w.customer("ex_thread")
    f2, d = r.choice([x for x in FLAVOURS if x != "blaubeere"]), w.day(r.randrange(7, 13))
    old, n2 = r.choice((6, 8)), r.choice((3, 4))
    yesterday = w.today - days(3)       # the Friday before
    order("order_thread", "Eine Antwort über der zitierten älteren Mail",
          f"Hallo,\n\nkurze Korrektur zu meiner Mail vom {WEEKDAYS[yesterday.weekday()]}: statt {old} bitte "
          f"{old + 2} Stück Blaubeere, der Rest bleibt wie besprochen.\n\nGruß {c.contact}\n\n"
          f"> Am {w.date_long(yesterday)} schrieb {c.contact}:\n> Guten Tag, wir bestellen für den "
          f"{w.date_long(d)}:\n> {old} × Blaubeere 26 cm {PACK_PHRASE['transportkiste_6']},\n> {n2} × {FLAVOURS[f2]} "
          f"20 cm {PACK_PHRASE['einzelkarton']}.\n> {c.name}, Kundennummer {c.number}",
          c.number, d, [_pos("blaubeere", 26, old + 2, "transportkiste_6"), _pos(f2, 20, n2, "einzelkarton")])

    # 6 -- a phone note, numbers as words, a slip of the tongue
    r, c = w.rng("ex_phone"), w.customer("ex_phone")
    (f1, f2) = two_flavours(r)
    d = w.today + days(5)       # the coming Saturday: "für Samstag" means no other
    n1, n2 = r.choice((4, 6, 8)), r.choice((2, 3))
    digits = " ".join(c.number[2:])
    order("order_phone", "Eine Telefonnotiz, Zahlen als Wörter",
          f"Mitschrift Anrufbeantworter:\n\n„Ja hallo, hier ist {c.contact} von {c.name}. Ich bräuchte für Samstag, "
          f"also den {ORDINALS[d.day - 1]}, äh, {CARDINALS[n1]} Stück vom {FLAVOURS[f1]}, zwanzig Zentimeter – nee, "
          f"warte, sechsundzwanzig – und die bitte in der Kühlbox. Und dann noch {CARDINALS[n2]} "
          f"{FLAVOURS[f2]} in sechzehn, die können in Einzelkartons. Unsere Kundennummer ist K, Strich, "
          f"{digits}. Danke, tschüss!“",
          c.number, d, [_pos(f1, 26, n1, "mehrweg_kuehlbox"), _pos(f2, 16, n2, "einzelkarton")])

    # 7 -- an invoice with one tax rate and a printed due date
    r = w.rng("ex_inv")
    kg, price = r.choice((150, 200, 250, 300)), r.choice((684, 712, 739))        # cents per kg
    net = kg * price
    tax = (net * 7 + 50) // 100           # commercial rounding (round() rounds half to even)
    inv_date, due, iban, number = w.today - days(r.randrange(3, 8)), w.today + days(r.randrange(10, 25)), _iban(r), \
        f"{w.today.year}-{r.randrange(1000, 10000)}"
    items.append(Item(
        f"{ID}/invoice_simple", ID, "Eine Rechnung mit einem Steuersatz", invoice_system(w),
        f"Cashew-Kontor Elbe GmbH · Rechnung Nr. {number} · Rechnungsdatum {w.date_long(inv_date)}\n\n"
        f"An: {COMPANY} Manufaktur, Einkauf\n\n"
        f"Pos. 1   Bio-Cashewbruch, {kg} kg à {euro(price)} €        {euro(net)} €\n\n"
        f"Nettobetrag                  {euro(net)} €\nzzgl. 7 % USt.               {euro(tax)} €\n"
        f"Rechnungsbetrag              {euro(net + tax)} €\n\n"
        f"Zahlbar bis {w.date_long(due)} ohne Abzug.\nBankverbindung: IBAN {_spaced(iban)}",
        INVOICE_SCHEMA,
        {"rechnungsnummer": number, "netto_eur": net / 100, "steuer_eur": tax / 100, "brutto_eur": (net + tax) / 100,
         "faellig_am": due.isoformat(), "iban": iban}))

    # 8 -- two tax rates, sums only partly printed, the due date to compute
    r = w.rng("ex_inv2")
    boxes, box_price, freight = r.choice((400, 600, 800)), r.choice((92, 104, 118)), r.choice((4800, 5600, 6400))
    oil_kg, oil_price = r.choice((80, 120)), r.choice((512, 548))
    goods7 = oil_kg * oil_price
    goods19 = boxes * box_price + freight
    tax7, tax19 = (goods7 * 7 + 50) // 100, (goods19 * 19 + 50) // 100
    net, tax = goods7 + goods19, tax7 + tax19
    inv_date, iban, number = w.today - days(r.randrange(3, 8)), _iban(r), f"VR-{r.randrange(100000, 1000000)}"
    items.append(Item(
        f"{ID}/invoice_two_rates", ID, "Zwei Steuersätze, Fälligkeit aus dem Zahlungsziel", invoice_system(w),
        f"Verpackung & Rohstoffe Rhein eG\nRechnung {number} vom {w.date_long(inv_date)}\n\n"
        f"1  Kokosöl desodoriert, {oil_kg} kg à {euro(oil_price)} €      {euro(goods7)} €   (7 % USt.)\n"
        f"2  Einzelkartons 26 cm, {boxes} Stück à {euro(box_price)} €     {euro(boxes * box_price)} €   (19 % USt.)\n"
        f"3  Fracht                                           {euro(freight)} €   (19 % USt.)\n\n"
        f"USt. 7 % auf {euro(goods7)} €:      {euro(tax7)} €\n"
        f"USt. 19 % auf {euro(goods19)} €:    {euro(tax19)} €\n"
        f"Gesamtbetrag brutto:          {euro(net + tax)} €\n\n"
        f"Zahlungsziel: 14 Tage ab Rechnungsdatum, ohne Abzug.\nIBAN: {_spaced(iban)}",
        INVOICE_SCHEMA,
        {"rechnungsnummer": number, "netto_eur": net / 100, "steuer_eur": tax / 100, "brutto_eur": (net + tax) / 100,
         "faellig_am": (inv_date + days(14)).isoformat(), "iban": iban}))
    # --- harder: meant to be missed now and then even by large local models ---------------------------------------

    # 9 -- "like last week, but ...": one line dropped, one doubled
    r, c = w.rng("ex_changes"), w.customer("ex_changes")
    fa, fb, fc = r.sample(list(FLAVOURS), 3)
    na, nb, nc, d = r.choice((3, 4, 5)), r.choice((2, 3)), r.choice((4, 6)), w.day(r.randrange(7, 12))
    order("order_changes", "„Wie letzte Woche, aber …“: eine Position fällt weg, eine verdoppelt sich",
          f"Hallo,\n\nbitte für {w.date_weekday(d)} wieder die Bestellung von letzter Woche, also:\n"
          f"{na} × {FLAVOURS[fa]} 26 cm, {nb} × {FLAVOURS[fb]} 20 cm, {nc} × {FLAVOURS[fc]} 16 cm – alles "
          f"{PACK_PHRASE['einzelkarton']}.\n\nAllerdings: Den {FLAVOURS[fb]} streichen wir diesmal, und vom "
          f"{FLAVOURS[fa]} bitte doppelt so viele.\n\nDanke!\n{c.contact}, {c.name} ({c.number})",
          c.number, d, [_pos(fa, 26, 2 * na, "einzelkarton"), _pos(fc, 16, nc, "einzelkarton")])

    # 10 -- a discount on the goods, freight at another rate; only the amount to pay is printed
    r = w.rng("ex_inv3")
    goods = r.choice((60000, 80000, 120000))             # cents; 5 % off stays a round amount
    freight = r.choice((4000, 5000, 6000))
    disc = goods * 5 // 100
    net7, tax7, tax19 = goods - disc, (goods - disc) * 7 // 100, freight * 19 // 100
    net, tax = net7 + freight, tax7 + tax19
    inv_date, iban, number = w.today - days(r.randrange(3, 8)), _iban(r), f"NN-{r.randrange(10000, 100000)}"
    kg = goods // 800
    items.append(Item(
        f"{ID}/invoice_discount", ID, "Rabatt auf den Warenwert, Summen nicht gedruckt", invoice_system(w),
        f"Nordkap Nuts Trading – Rechnung {number}, Datum {w.date_long(inv_date)}\n\n"
        f"Bio-Cashewkerne, {kg} kg à 8,00 €                  {euro(goods)} €\n"
        f"abzüglich 5 % Rabatt auf den Warenwert\n"
        f"Fracht                                          {euro(freight)} €\n\n"
        f"Umsatzsteuer: Ware 7 %, Fracht 19 %.\n"
        f"Zu zahlen: {euro(net + tax)} €\n\n"
        f"Zahlbar innerhalb von 30 Tagen ab Rechnungsdatum.\nIBAN {_spaced(iban)}",
        INVOICE_SCHEMA,
        {"rechnungsnummer": number, "netto_eur": net / 100, "steuer_eur": tax / 100, "brutto_eur": (net + tax) / 100,
         "faellig_am": (inv_date + days(30)).isoformat(), "iban": iban}))
    return items
