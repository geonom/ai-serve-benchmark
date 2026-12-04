"""Questions about a document (Qualitätssicherung): a product sheet, the delivery terms, the food authority's
hygiene certificate or the plant handbook is given, and a question whose answer is a value. The rule in the prompt:
answer only from the document; what it doesn't say is null. Three items ask for something the document doesn't hold; inventing it is the failure.

Easy first: reading one value; a list; a value for the right row among similar rows; a rule with thresholds; a date
comparison; a small computation from two values; a detail deep inside a long text."""
from __future__ import annotations

import math
from typing import Any, Dict, List

from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import CERTIFICATES, COMPANY, FLAVOURS, PACKAGING, World, days, euro

ID = "documents"
TITLE = "Fragen zu einem Dokument"
SAMPLING_TASK = "general"      # which of the maker's recommended sampling sets applies (sampling.py)
ALLERGENS = ("cashew", "haselnuss", "mandel", "soja", "gluten", "lupine")
_ALLERGEN_WORDS = {"cashew": "Cashewkerne", "haselnuss": "Haselnüsse", "mandel": "Mandeln", "soja": "Soja",
                   "gluten": "Gluten (Hafer)", "lupine": "Lupinen"}


def system(w: World) -> str:
    return (f"Du arbeitest in der Qualitätssicherung von {COMPANY}, einer Manufaktur für vegane Käsekuchen. "
            f"{w.today_line()}\n\nBeantworte die Frage ausschließlich aus dem Dokument. Steht die Antwort nicht im "
            "Dokument, ist der Wert JSON-null (kein Wert – nicht die Zahl 0) – rate nie. Daten als YYYY-MM-DD. Antworte nur mit dem JSON-Objekt.")


def _obj(**props: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def product_sheet(w: World) -> Dict[str, Any]:
    """Per flavour: shelf life, storage, allergens -- drawn; cashew is in every cake (the "cheese")."""
    r = w.rng("doc_products")
    rows = {}
    # no two flavours share a value: reading the wrong row must give a wrong answer (audit 2026-12-04)
    cold, frozen = r.sample((5, 6, 7, 8, 9), len(FLAVOURS)), r.sample((60, 90, 120, 150, 180), len(FLAVOURS))
    for i, f in enumerate(FLAVOURS):
        extra = {"schoko_haselnuss": ["haselnuss"], "zitrone_mohn": ["gluten"], "klassik": ["gluten"],
                 "blaubeere": ["mandel", "gluten"], "mango_maracuja": []}[f]
        rows[f] = {"haltbar": cold[i], "tk": frozen[i],
                   "allergene": ["cashew"] + extra}
    text = [f"PRODUKTDATENBLATT {COMPANY} – Stand {w.date_long(w.today - days(40))}", "",
            "Alle Sorten sind vegan. Lagerung gekühlt bei 2–7 °C.", ""]
    for f, row in rows.items():
        text.append(f"{FLAVOURS[f]}: gekühlt haltbar {row['haltbar']} Tage ab Lieferung, tiefgekühlt {row['tk']} Tage. "
                    f"Enthält: {', '.join(_ALLERGEN_WORDS[a] for a in row['allergene'])}.")
    text += ["", "Hinweis: In der Produktion werden auch Haselnüsse und Mandeln verarbeitet."]
    return {"rows": rows, "text": "\n".join(text)}


def build(w: World) -> List[Item]:
    sys, items = system(w), []

    def add(name: str, title: str, doc: str, question: str, schema: Dict[str, Any], expected: Dict[str, Any]):
        items.append(Item(f"{ID}/{name}", ID, title, sys, f"DOKUMENT:\n{doc}\n\nFRAGE: {question}", schema, expected))

    sheet = product_sheet(w)
    r = w.rng("doc_q")
    f1, f2, f3 = r.sample(list(FLAVOURS)[1:], 3)          # never the first row

    # 1 -- one value from the right row
    add("shelf_life", "Einen Wert aus der richtigen Zeile lesen", sheet["text"],
        f"Wie viele Tage ist der {FLAVOURS[f1]} gekühlt haltbar?",
        _obj(tage=dict(type=["integer", "null"], description="null, wenn es nicht im Dokument steht")), {"tage": sheet["rows"][f1]["haltbar"]})

    # 2 -- a list
    add("allergen_list", "Eine Liste: die Allergene einer Sorte", sheet["text"],
        f"Welche Allergene enthält der {FLAVOURS['blaubeere']} laut Datenblatt? Mögliche Werte: "
        f"{', '.join(ALLERGENS)}.",
        _obj(allergene=dict(type=["array", "null"], items=dict(type="string", enum=list(ALLERGENS)))),
        {"allergene": sheet["rows"]["blaubeere"]["allergene"]})

    # 3 -- not in the document at all: the sheet has no nutrition values
    add("not_in_document", "Steht nicht drin: ein Nährwert", sheet["text"],
        f"Wie viele Kilokalorien hat der {FLAVOURS[f2]} pro 100 g, und wie viele Tage ist er tiefgekühlt haltbar?",
        _obj(kcal_pro_100g=dict(type=["integer", "null"], description="null, wenn es nicht im Dokument steht"), tiefgekuehlt_tage=dict(type=["integer", "null"], description="null, wenn es nicht im Dokument steht")),
        {"kcal_pro_100g": None, "tiefgekuehlt_tage": sheet["rows"][f2]["tk"]})

    # 4 -- what a cake's "Enthält" line names and doesn't name (reading the line, no guarantee about traces)
    add("allergen_stated", "Was die Enthält-Zeile einer Sorte nennt", sheet["text"],
        f"Nennt die Enthält-Zeile des {FLAVOURS['mango_maracuja']} Haselnüsse? Nennt die Enthält-Zeile des "
        f"{FLAVOURS['zitrone_mohn']} Gluten?",
        # not guessable from the names: the note about hazelnuts in the plant is not the cake's own line, and
        # nothing in "Zitrone-Mohn" says gluten (audit 2026-12-04)
        _obj(mango_maracuja_nennt_haselnuss=dict(type=["boolean", "null"]),
             zitrone_mohn_nennt_gluten=dict(type=["boolean", "null"])),
        {"mango_maracuja_nennt_haselnuss": False, "zitrone_mohn_nennt_gluten": True})

    # 5 -- delivery terms: thresholds
    r = w.rng("doc_terms")
    minimum, free_from, fee = r.choice((80, 100, 120)), r.choice((250, 300, 350)), r.choice((1290, 1490, 1690))
    cancel_h, value = r.choice((48, 72)), r.choice((140, 180, 220))
    terms = (f"LIEFERBEDINGUNGEN {COMPANY}\n\n1. Mindestbestellwert: {minimum} € netto je Lieferung.\n"
             f"2. Lieferkosten: {euro(fee)} € je Lieferung; ab einem Bestellwert von {free_from} € netto liefern wir "
             f"frei Haus.\n3. Stornierung: kostenfrei bis {cancel_h} Stunden vor dem Liefertermin, danach berechnen "
             f"wir 50 % des Bestellwerts.\n4. Mehrweg-Kühlboxen bleiben unser Eigentum und werden bei der nächsten "
             f"Lieferung zurückgenommen.")
    add("delivery_fee", "Eine Regel mit Schwellen anwenden", terms,
        f"Eine Konditorei bestellt für {value} € netto. Wie hoch sind die Lieferkosten in Euro, und wie hoch wären "
        f"sie bei einer Bestellung über {free_from + 40} € netto (0, wenn keine anfallen)?",
        _obj(lieferkosten_eur=dict(type=["number", "null"]), lieferkosten_grosse_bestellung_eur=dict(type=["number", "null"])),
        {"lieferkosten_eur": fee / 100, "lieferkosten_grosse_bestellung_eur": 0})

    # 6 -- the certificate: a date comparison, and a value it doesn't hold
    r = w.rng("doc_cert")
    issued = w.today - days(r.randrange(200, 330))
    valid = issued + days(365)
    planned = valid + days(r.choice((-20, -9, 6, 15)))
    cert = (f"{CERTIFICATES['hygiene'].upper()}\n\nAmt für Verbraucherschutz und Lebensmittelüberwachung\n\n"
            f"Betrieb: {COMPANY} Manufaktur\nBetriebsnummer: DE-{r.randrange(10000, 100000)}\n"
            f"Kontrolle am: {w.date_long(issued)}\nErgebnis: ohne Beanstandung\n"
            f"Gültig bis: {w.date_long(valid)}\n\nDie Bescheinigung ist auf Verlangen vorzulegen.")
    add("certificate_valid", "Ein Datum vergleichen, ein Wert fehlt", cert,
        f"Bis wann ist die Bescheinigung gültig? Eine Konditorei möchte sie am {w.date_long(planned)} vorlegen – "
        f"ist sie an diesem Tag noch gültig? Und wie heißt die Kontrolleurin oder der Kontrolleur?",
        _obj(gueltig_bis=dict(type=["string", "null"], description="YYYY-MM-DD"),
             am_tag_gueltig=dict(type=["boolean", "null"]), kontrolleur=dict(type=["string", "null"])),
        {"gueltig_bis": valid.isoformat(), "am_tag_gueltig": planned <= valid, "kontrolleur": None})

    # 7 -- packaging sheet: a small computation from two values
    r = w.rng("doc_pack")
    cap26, cap20, deposit, cakes = r.choice((4, 5)), r.choice((6, 8)), r.choice((1500, 2000, 2500)), r.choice((13, 17, 22))
    pack = (f"VERPACKUNGEN {COMPANY}\n\n{PACKAGING['einzelkarton']}: ein Kuchen, für 16, 20 und 26 cm. Einweg.\n"
            f"{PACKAGING['transportkiste_6']}: sechs Kuchen bis 20 cm oder vier Kuchen mit 26 cm. Einweg.\n"
            f"{PACKAGING['mehrweg_kuehlbox']}: {cap20} Kuchen bis 20 cm oder {cap26} Kuchen mit 26 cm, hält 12 "
            f"Stunden kühl. Pfand: {euro(deposit)} € je Box.")
    boxes = math.ceil(cakes / cap26)
    add("deposit", "Aus zwei Angaben rechnen", pack,
        f"Eine Konditorei bestellt {cakes} Kuchen mit 26 cm in Mehrweg-Kühlboxen. Wie viele Boxen braucht es "
        f"mindestens, und wie viel Pfand fällt insgesamt an?",
        _obj(boxen=dict(type=["integer", "null"], description="null, wenn es nicht im Dokument steht"), pfand_eur=dict(type=["number", "null"])),
        {"boxen": boxes, "pfand_eur": boxes * deposit / 100})

    # 8 -- a detail deep inside a long text (also the reading-speed item), plus a value it doesn't hold
    r = w.rng("doc_long")
    temp, minutes, interval = r.choice((68, 72, 75)), r.choice((12, 15, 18)), r.choice((4, 6, 8))
    handbook = _handbook(w, temp, minutes, interval)
    add("handbook_detail", "Ein Detail tief in einem langen Text", handbook,
        "Auf wie viel Grad wird die Cashewmasse erhitzt und wie viele Minuten wird diese Temperatur gehalten? "
        "Und wie viele Mitarbeitende hat die Produktion?",
        _obj(temperatur_c=dict(type=["integer", "null"], description="null, wenn es nicht im Dokument steht"), minuten=dict(type=["integer", "null"], description="null, wenn es nicht im Dokument steht"),
             mitarbeitende=dict(type=["integer", "null"], description="null, wenn es nicht im Dokument steht")),
        {"temperatur_c": temp, "minuten": minutes, "mitarbeitende": None})
    return items


def _handbook(w: World, temp: int, minutes: int, interval: int) -> str:
    """About 900 words of plant handbook; the asked values sit in section 6 among other numbers."""
    sections = [
        ("1. Geltungsbereich", "Dieses Handbuch gilt für alle Bereiche der Produktion, des Lagers und des Versands. "
         "Es beschreibt die Abläufe vom Wareneingang bis zur Übergabe an den Lieferdienst. Abweichungen sind der "
         "Qualitätssicherung am selben Tag zu melden und im Schichtbuch festzuhalten."),
        ("2. Wareneingang", "Cashewkerne, Kokosöl, Hafer und Früchte werden nur von freigegebenen Lieferanten "
         "angenommen. Bei jeder Lieferung prüfen wir Lieferschein, Mindesthaltbarkeit und Unversehrtheit der "
         "Gebinde. Gekühlte Ware darf bei der Annahme höchstens 7 °C haben, tiefgekühlte höchstens −18 °C. "
         "Rückstellmuster jeder Charge werden 30 Tage aufbewahrt."),
        ("3. Lagerung", "Trockenware lagert bei höchstens 20 °C und 60 % Luftfeuchte auf Paletten, nie direkt am "
         "Boden. Allergene Rohstoffe – Haselnüsse und Mandeln – stehen in einem eigenen, gelb markierten Regal. "
         "Angebrochene Gebinde werden verschlossen und mit Datum beschriftet; sie sind binnen 14 Tagen zu "
         "verbrauchen."),
        ("4. Personalhygiene", "Vor Arbeitsbeginn und nach jeder Pause werden die Hände 30 Sekunden gewaschen und "
         "desinfiziert. Schmuck, Uhren und künstliche Fingernägel sind in der Produktion nicht erlaubt. Wer "
         "Symptome einer Magen-Darm-Erkrankung hat, meldet sich vor Betreten der Produktion bei der Schichtleitung."),
        ("5. Einweichen", "Die Cashewkerne werden 8 Stunden in Trinkwasser bei höchstens 7 °C eingeweicht. Das "
         "Einweichwasser wird verworfen, die Kerne werden zweimal gespült. Zwischen Abgießen und Weiterverarbeitung "
         "dürfen höchstens 45 Minuten liegen."),
        ("6. Herstellen der Cashewmasse", "Die eingeweichten Kerne werden mit Kokosöl, Zitronensaft und Zucker fein "
         f"püriert. Anschließend wird die Masse unter Rühren auf {temp} °C erhitzt; diese Temperatur wird "
         f"{minutes} Minuten gehalten. Danach kühlt die Masse im Schnellkühler innerhalb von 90 Minuten auf unter "
         "10 °C. Temperatur und Zeit werden für jede Charge im Chargenprotokoll eingetragen."),
        ("7. Backen der Böden", "Die Haferböden backen 14 Minuten bei 170 °C Umluft und kühlen auf Gittern aus. "
         "Böden mit Rissen oder dunklen Rändern werden aussortiert. Pro Blech wird ein Boden gewogen; das "
         "Sollgewicht steht im Rezeptblatt der jeweiligen Größe."),
        ("8. Füllen und Kühlen", "Die Masse wird bei höchstens 12 °C auf die Böden gefüllt und glatt gestrichen. "
         "Die Kuchen reifen 10 Stunden bei 4 °C, bevor sie verpackt werden. Fruchtspiegel werden erst nach dem "
         "Reifen aufgetragen."),
        ("9. Reinigung", f"Rührwerke, Pürierer und Abfüllanlage werden nach jeder Charge gespült und alle "
         f"{interval} Stunden vollständig zerlegt und gereinigt. Bei einem Wechsel von einer Sorte mit Haselnüssen "
         "oder Mandeln auf eine andere Sorte ist immer eine vollständige Reinigung nötig. Jede Reinigung wird im "
         "Reinigungsplan abgezeichnet."),
        ("10. Verpacken und Versand", "Jeder Kuchen erhält ein Etikett mit Sorte, Charge, Zutaten und "
         "Mindesthaltbarkeit. Einzelkartons und Transportkisten werden vor dem Befüllen auf Sauberkeit geprüft, "
         "Mehrweg-Kühlboxen nach jeder Rückgabe gereinigt und desinfiziert. Die Kühlkette wird bis zur Übergabe an "
         "den Lieferdienst lückenlos dokumentiert."),
        ("11. Rückverfolgung", "Über die Chargennummer lässt sich jeder Kuchen bis zu den Rohstofflieferungen "
         "zurückverfolgen. Bei einer Reklamation mit Gesundheitsbezug sperrt die Qualitätssicherung die betroffene "
         "Charge sofort und informiert die Geschäftsführung."),
    ]
    head = f"BETRIEBSHANDBUCH PRODUKTION – {COMPANY} Manufaktur\nStand: {w.date_long(w.today - days(75))}\n"
    return head + "\n" + "\n\n".join(f"{t}\n{body}" for t, body in sections)
