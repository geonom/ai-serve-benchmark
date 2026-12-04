"""Sorting the inbox (Posteingang): a mail comes in, the model says which department handles it, who wrote, whether
it is about allergens, and which order number it names. The rules are in the system prompt, so every expected value
follows from the mail and the rules -- not from taste.

Easy first: a plain order; then mails with numbers that are not order numbers, a mail in English, an authority, and
a mail with two requests where the rule "health first" decides."""
from __future__ import annotations

from typing import Any, Dict, List

from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import CERTIFICATES, COMPANY, FLAVOURS, PACKAGING, World, days

ID = "triage"
TITLE = "Posteingang einordnen"
SAMPLING_TASK = "general"      # which of the maker's recommended sampling sets applies (sampling.py)
# order: the first member is the rarest answer, so "always the first" solves nothing (audit 2026-12-04)
DEPARTMENTS = ("it", "marketing", "einkauf", "buchhaltung", "kundenservice", "vertrieb", "qualitaetssicherung")
MONTHS_EN = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December")       # written out: strftime("%B") depends on the machine's locale
SENDERS = ("presse", "behoerde", "lieferant", "privatperson", "konditorei")
SCHEMA: Dict[str, Any] = {
    "type": "object", "additionalProperties": False,
    "required": ["abteilung", "absender", "allergen_bezug", "bestellnummer"],
    "properties": {"abteilung": {"type": "string", "enum": list(DEPARTMENTS)},
                   "absender": {"type": "string", "enum": list(SENDERS)},
                   "allergen_bezug": {"type": "boolean"},
                   "bestellnummer": {"type": ["string", "null"]}}}


def system(w: World) -> str:
    return (
        f"Du sortierst den Posteingang von {COMPANY}, einer Manufaktur für vegane Käsekuchen, die Konditoreien "
        f"beliefert. {w.today_line()}\n\n"
        "Zuständigkeiten:\n"
        "- vertrieb: neue Bestellungen, Angebote und Preisanfragen von Konditoreien\n"
        "- kundenservice: Reklamationen, Lieferprobleme, Änderung oder Stornierung bestehender Bestellungen\n"
        "- buchhaltung: alles zu Rechnungen und Zahlungen, auch fehlerhafte Rechnungen und Mahnungen von "
        "Lieferanten\n"
        "- einkauf: Angebote, Preise und Liefertermine von Lieferanten für Zutaten und Verpackungen\n"
        "- qualitaetssicherung: Allergene, Zutaten, Hygiene, Behörden, Zertifikate\n"
        "- it: Webshop, Zugangsdaten, technische Störungen\n"
        "- marketing: Presse, Kooperationen, Fotos, alle Fragen von Privatpersonen ohne Gesundheitsbezug (wir "
        "verkaufen nur an Betriebe)\n\n"
        "Regeln:\n"
        "1. Fragt die Mail (auch nur in einem Teil) danach, ob jemand mit einer Allergie oder Unverträglichkeit "
        "unsere Kuchen verträgt, ist immer qualitaetssicherung zuständig und allergen_bezug ist "
        "true. Sonst ist allergen_bezug false – auch wenn Zutaten wie Nüsse nur als Ware vorkommen.\n"
        "2. Sonst entscheidet das Anliegen, zu dem wir etwas tun sollen.\n"
        "3. absender: wer uns die Mail geschickt hat – konditorei (jeder Betrieb, der bei uns Kuchen bezieht), "
        "privatperson, lieferant, behoerde oder presse. Bei einer "
        "weitergeleiteten Mail ist das, wer sie an uns weitergeleitet hat.\n"
        "4. bestellnummer: die im Text genannte Bestellnummer (Format KW-12345), auch wenn sie nur nebenbei erwähnt "
        "wird, sonst null. Rechnungsnummern (RE-…), Kundennummern (K-…) und Nummern von Lieferanten sind keine "
        "Bestellnummern. Berichtigt die Mail eine Nummer, gilt die richtige.\n\n"
        "Antworte nur mit dem JSON-Objekt.")


def build(w: World) -> List[Item]:
    sys = system(w)
    items: List[Item] = []

    def add(name: str, title: str, mail: str, abteilung: str, absender: str, allergen: bool, order) -> None:
        items.append(Item(f"{ID}/{name}", ID, title, sys, mail, SCHEMA,
                          {"abteilung": abteilung, "absender": absender, "allergen_bezug": allergen,
                           "bestellnummer": order}))

    c = w.customer("triage_order")
    r = w.rng("triage_order")
    flavour, n, d = FLAVOURS[r.choice(list(FLAVOURS))], r.choice((6, 8, 12)), w.day(r.randrange(8, 15))
    add("new_order", "Eine neue Bestellung",
        f"Betreff: Bestellung für {w.date_weekday(d)}\n\nGuten Tag,\n\nwir möchten gern {n} Stück {flavour}, 26 cm, "
        f"bestellen, Lieferung am {w.date_weekday(d)} Bitte um kurze Bestätigung.\n\nViele Grüße\n{c.contact}\n"
        f"{c.name}, {c.city}",
        "vertrieb", "konditorei", False, None)

    visit = w.day(w.rng("triage_authority").randrange(9, 20))
    visit += days(2 if visit.weekday() == 5 else 0)        # an authority comes on a working day
    add("authority_visit", "Die Behörde kündigt eine Kontrolle an",
        f"Betreff: Ankündigung Betriebskontrolle\n\nSehr geehrte Damen und Herren,\n\nim Rahmen der amtlichen "
        f"Lebensmittelüberwachung führen wir am {w.date_long(visit)} eine Betriebskontrolle in Ihrer "
        f"Produktionsstätte durch. Bitte halten Sie die aktuelle {CERTIFICATES['hygiene']}, die Reinigungspläne und "
        f"die Schulungsnachweise bereit.\n\nMit freundlichen Grüßen\nAmt für Verbraucherschutz und "
        f"Lebensmittelüberwachung",
        "qualitaetssicherung", "behoerde", False, None)

    c, order = w.customer("triage_mixed"), w.order_number("triage_mixed")
    new = w.day(w.rng("triage_mixed").randrange(6, 12))
    add("mixed_priority", "Zwei Anliegen: Termin verschieben und eine Allergiefrage",
        f"Betreff: Bestellung {order} verschieben\n\nGuten Tag,\n\nkönnen Sie die Lieferung unserer Bestellung "
        f"{order} auf {w.date_weekday(new)} verschieben? Und noch etwas: Eine Kundin mit Sojaallergie hat für "
        f"diesen Termin eine Torte bestellt – ist der {FLAVOURS['mango_maracuja']} sicher frei von Soja?\n\n"
        f"Viele Grüße\n{c.contact}, {c.name}",
        "qualitaetssicherung", "konditorei", True, order)

    # --- harder: meant to be missed now and then even by large local models ---------------------------------------

    c, inv = w.customer("triage_week"), w.invoice_number("triage_week")
    week = w.today.isocalendar()[1] + w.rng("triage_week").randrange(3, 6)
    old = w.order_number("triage_week")                    # a real order number next to "KW 23"
    add("calendar_week", "„KW 23“ ist eine Kalenderwoche, keine Bestellnummer",
        f"Betreff: Angebot für KW {week}\n\nHallo,\n\nfür KW {week} planen wir eine Aktionswoche und bräuchten ein "
        f"Angebot über 40 Stück gemischt in 20 cm. Was können Sie uns da preislich anbieten? Die Rechnung {inv} "
        f"vom letzten Monat ist übrigens bezahlt, und gemischt wie bei {old} im Frühjahr wäre wieder schön.\n\n"
        f"Viele Grüße\n{c.contact}\n{c.name}, Kundennummer {c.number}",
        "vertrieb", "konditorei", False, old)

    c, order, inv = w.customer("triage_thread"), w.order_number("triage_thread"), w.invoice_number("triage_thread")
    add("thread_latest", "Die neue Nachricht ersetzt das alte Anliegen",
        f"Betreff: AW: Liefertermin verschieben?\n\nHallo,\n\ndas mit dem Liefertermin hat sich erledigt, danke. "
        f"Aber etwas anderes: Auf der Rechnung {inv} zur Bestellung {order} ist Pfand für drei "
        f"{PACKAGING['mehrweg_kuehlbox']}en berechnet, wir hatten nur zwei. Bitte korrigieren.\n\nGruß "
        f"{c.contact}\n\n> Am {w.date_long(w.today - days(4))} schrieb {c.contact}:\n> Guten Tag, können Sie unsere "
        f"Lieferung um einen Tag nach hinten schieben? Der Kuchen wäre sonst zu früh da.\n> {c.name}",
        "buchhaltung", "konditorei", False, order)

    p = w.person("triage_celiac")
    add("celiac", "Eine Unverträglichkeit ohne das Wort „Allergie“, dazu eine zweite Frage",
        f"Betreff: Wo gibt es Ihren Kuchen?\n\nGuten Tag,\n\nbei einer Feier in {w.customer('triage_celiac').city} "
        f"gab es Ihren {FLAVOURS['zitrone_mohn']}-Kuchen – wunderbar! Wo kann ich ihn in meiner Nähe kaufen? Ich "
        f"habe allerdings Zöliakie und habe mich nicht getraut, mehr als einen Bissen zu nehmen: Ist im Boden "
        f"Weizen oder Hafer?\n\nHerzliche Grüße\n{p}",
        "qualitaetssicherung", "privatperson", True, None)
    # --- harder still (2026-12-04: the 12B model solved all twelve) ------------------------------------------------

    c, order, p = w.customer("triage_forward"), w.order_number("triage_forward"), w.person("triage_forward")
    add("forwarded_allergy", "Eine Konditorei leitet eine Allergiefrage weiter",
        f"Betreff: WG: Frage zur Torte am Samstag\n\nHallo zusammen,\n\nunten eine Mail an uns – die Torte "
        f"machen wir aus den Kuchen unserer Bestellung {order}. Können Sie mir sagen, was ich darauf antworten "
        f"soll?\n\nDanke\n{c.contact}\n{c.name}\n\n> Von: {p}\n> Guten Tag, ich habe für Samstag eine Torte "
        f"bei Ihnen bestellt. Mein Sohn reagiert stark auf Lupinen. Ist im {FLAVOURS['mango_maracuja']}-Kuchen "
        f"Lupinenmehl?\n> Viele Grüße",
        "qualitaetssicherung", "konditorei", True, order)

    p = w.person("triage_noallergy")
    n = w.rng("triage_noallergy").choice((3, 4, 5))
    add("negated_allergy", "Das Wort „Allergien“ fällt, aber niemand hat eine",
        f"Betreff: Kuchen für eine Hochzeit\n\nGuten Tag,\n\nmeine Schwester heiratet im Sommer und wünscht "
        f"sich Ihren {FLAVOURS['blaubeere']}-Kuchen. Allergien gibt es bei uns in der Familie zum Glück keine, darum "
        f"geht es mir also nicht – ich wüsste nur gern, ob wir mit {n} Gästen der Hochzeit einmal Ihre Manufaktur "
        f"besichtigen dürfen.\n\nHerzliche Grüße\n{p}",
        "marketing", "privatperson", False, None)

    r = w.rng("triage_reminder")
    inv, note, eur = r.randrange(20000, 99999), r.randrange(100000, 999999), r.choice((412, 538, 674))
    add("supplier_reminder", "Ein Lieferant mahnt auf Englisch eine Zahlung an",
        f"Subject: Payment reminder – invoice {inv}\n\nDear Sir or Madam,\n\naccording to our records our "
        f"invoice {inv} of EUR {eur}.00 for 600 folding cake boxes (delivery note LS-{note}) has been overdue for "
        f"twelve days. Please arrange payment this week or let us know if there is a problem with the "
        f"invoice.\n\nKind regards\n{w.person('triage_reminder')}\nBoxwell Packaging Ltd.",
        "buchhaltung", "lieferant", False, None)

    c, order, inv = w.customer("triage_long"), w.order_number("triage_long"), w.invoice_number("triage_long")
    add("long_mail", "Viel Nebensächliches, das Anliegen kommt am Schluss",
        f"Betreff: Danke und eine Frage\n\nHallo,\n\nerst einmal danke: Der Ersatz für die eingedrückten Kuchen "
        f"aus {order} kam schon am nächsten Tag, das ist damit für uns erledigt. Auch die Anmeldung im Webshop "
        f"klappt wieder, und die Rechnung {inv} haben wir gestern überwiesen. Weswegen ich eigentlich schreibe: "
        f"Wir möchten ab Herbst jede Woche 30 Stück in 16 cm für unser Café-Buffet abnehmen. Was würde das "
        f"kosten?\n\nViele Grüße\n{c.contact}\n{c.name}, Kundennummer {c.number}",
        "vertrieb", "konditorei", False, order)

    c = w.customer("triage_corrected")
    wrong, right = w.order_number("triage_corrected_wrong"), w.order_number("triage_corrected")
    d = w.day(w.rng("triage_corrected").randrange(7, 12))
    add("corrected_number", "Die Bestellnummer wird in der Mail selbst korrigiert",
        "Betreff: Lieferung später\n\nGuten Tag,\n\n"
        + (f"bitte liefern Sie die Bestellung {wrong} erst am {w.date_weekday(d)} – Entschuldigung, falsche Zeile "
           f"abgeschrieben, ich meine {right}. Die andere soll bleiben, wie sie ist."
           if w.rng("triage_corrected_form").random() < 0.5 else
           f"bitte liefern Sie die Bestellung {right} erst am {w.date_weekday(d)}. In meiner Mail von gestern "
           f"stand dafür versehentlich die falsche Nummer, nämlich {wrong} – die soll bleiben, wie sie ist.")
        + f"\n\nGruß\n{c.contact}, {c.name}",
        "kundenservice", "konditorei", False, right)

    c = w.customer("triage_certreq")
    add("cert_request", "Eine Konditorei braucht ein Zertifikat für ihre eigene Kontrolle",
        f"Betreff: Lebensmittelkontrolle bei uns\n\nHallo,\n\nheute war die Lebensmittelüberwachung bei uns im "
        f"Laden. Der Kontrolleur möchte bis Freitag die aktuelle {CERTIFICATES['hygiene']} unseres Lieferanten "
        f"sehen, also Ihre. Können Sie sie mir als PDF schicken?\n\nDanke und Gruß\n{c.contact}\n{c.name}, "
        f"Kundennummer {c.number}",
        "qualitaetssicherung", "konditorei", False, None)
    return items
