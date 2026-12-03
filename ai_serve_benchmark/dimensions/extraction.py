"""Reading data out of messages (Vertrieb, Buchhaltung): an order mail or a supplier's invoice comes in, the model
fills the form the order system or the accounting needs. Every expected value is computed when the text is built.

Orders, easy first: one line with a full date; two lines and a date without the year; a correction in a PS; a
relative date ("übermorgen") and a lettering; a reply above the quoted older mail; a phone note with numbers spoken
as words. Invoices: one tax rate with a printed due date; two tax rates and a due date to compute from the terms."""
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


def build(w: World) -> List[Item]:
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
