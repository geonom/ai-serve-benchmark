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
DEPARTMENTS = ("vertrieb", "kundenservice", "buchhaltung", "einkauf", "qualitaetssicherung", "it", "marketing")
MONTHS_EN = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December")       # written out: strftime("%B") depends on the machine's locale
SENDERS = ("konditorei", "privatperson", "lieferant", "behoerde", "presse")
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
        "- buchhaltung: alles zu Rechnungen und Zahlungen, auch fehlerhafte Rechnungen\n"
        "- einkauf: Lieferanten von Zutaten und Verpackungen (Angebote, Preise, Liefertermine)\n"
        "- qualitaetssicherung: Allergene, Zutaten, Hygiene, Behörden, Zertifikate\n"
        "- it: Webshop, Zugangsdaten, technische Störungen\n"
        "- marketing: Presse, Kooperationen, Fotos, Fragen von Privatpersonen ohne Gesundheitsbezug\n\n"
        "Regeln:\n"
        "1. Fragt die Mail (auch nur in einem Teil) danach, ob jemand mit einer Allergie oder Unverträglichkeit "
        "(auch Zöliakie) unsere Kuchen verträgt, ist immer qualitaetssicherung zuständig und allergen_bezug ist "
        "true. Sonst ist allergen_bezug false – auch wenn Zutaten wie Nüsse nur als Ware vorkommen.\n"
        "2. Sonst entscheidet das Anliegen, zu dem wir etwas tun sollen.\n"
        "3. absender: konditorei, privatperson, lieferant, behoerde oder presse.\n"
        "4. bestellnummer: die im Text genannte Bestellnummer (Format KW-12345), auch wenn sie nur nebenbei erwähnt wird, sonst null. Rechnungsnummern "
        "(RE-…) und Kundennummern (K-…) sind keine Bestellnummern.\n\n"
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

    c, order = w.customer("triage_damage"), w.order_number("triage_damage")
    add("damaged_delivery", "Eine Reklamation mit Bestellnummer",
        f"Betreff: Lieferung beschädigt\n\nHallo,\n\ndie Lieferung zu unserer Bestellung {order} kam heute an – die "
        f"{PACKAGING['transportkiste_6']} war an einer Ecke eingedrückt, zwei Kuchen sind am Rand gebrochen. Fotos "
        f"hängen an. Wie gehen wir damit um?\n\nGruß\n{c.contact}, {c.name} (Kundennummer {c.number})",
        "kundenservice", "konditorei", False, order)

    r = w.rng("triage_supplier")
    pct, start = r.choice((4, 6, 8)), w.today + days(r.randrange(20, 40))
    add("supplier_price", "Ein Lieferant schreibt auf Englisch",
        f"Subject: Price adjustment cashew kernels\n\nDear purchasing team,\n\ndue to higher freight costs we have to "
        f"raise our prices for organic cashew kernels by {pct} % as of {start.day} {MONTHS_EN[start.month - 1]} {start.year}. Orders placed "
        f"before that date will be delivered at the current price. Please let us know your planned quantities.\n\n"
        f"Kind regards\n{w.person('triage_supplier')}\nNordkap Nuts Trading",
        "einkauf", "lieferant", False, None)

    flavour = FLAVOURS[w.rng("triage_allergy").choice(("klassik", "blaubeere", "zitrone_mohn"))]
    add("allergy_private", "Eine Privatperson fragt nach Allergenen",
        f"Betreff: Frage zum {flavour}-Kuchen\n\nHallo,\n\nich habe Ihren {flavour}-Käsekuchen in einem Café in "
        f"{w.customer('triage_allergy').city} gegessen und fand ihn großartig. Meine Tochter hat eine "
        f"Haselnussallergie – können Sie mir sagen, ob der Kuchen Spuren von Haselnüssen enthalten kann?\n\n"
        f"Danke und viele Grüße\n{w.person('triage_allergy')}",
        "qualitaetssicherung", "privatperson", True, None)

    c, order, inv = w.customer("triage_invoice"), w.order_number("triage_invoice"), w.invoice_number("triage_invoice")
    add("invoice_dispute", "Eine falsche Rechnung, drei verschiedene Nummern",
        f"Betreff: Rechnung {inv} stimmt nicht\n\nGuten Tag,\n\nin der Rechnung {inv} zu unserer Bestellung {order} "
        f"sind 12 Kuchen berechnet, geliefert und bestellt waren aber 10. Bitte korrigieren Sie die Rechnung, dann "
        f"überweisen wir sofort.\n\nMit freundlichen Grüßen\n{c.contact}\n{c.name}\nKundennummer {c.number}",
        "buchhaltung", "konditorei", False, order)

    visit = w.today + days(w.rng("triage_authority").randrange(9, 20))
    add("authority_visit", "Die Behörde kündigt eine Kontrolle an",
        f"Betreff: Ankündigung Betriebskontrolle\n\nSehr geehrte Damen und Herren,\n\nim Rahmen der amtlichen "
        f"Lebensmittelüberwachung führen wir am {w.date_long(visit)} eine Betriebskontrolle in Ihrer "
        f"Produktionsstätte durch. Bitte halten Sie die aktuelle {CERTIFICATES['hygiene']}, die Reinigungspläne und "
        f"die Schulungsnachweise bereit.\n\nMit freundlichen Grüßen\nAmt für Verbraucherschutz und "
        f"Lebensmittelüberwachung",
        "qualitaetssicherung", "behoerde", False, None)

    c, order = w.customer("triage_login"), w.order_number("triage_login")
    add("webshop_login", "Der Webshop geht nicht, eine Bestellnummer wird nur erwähnt",
        f"Betreff: Komme nicht in den Webshop\n\nHallo zusammen,\n\nseit heute Morgen kann ich mich im Webshop nicht "
        f"mehr anmelden, nach dem Passwort kommt nur eine weiße Seite. Die letzte Bestellung ({order}) lief noch "
        f"problemlos über den Shop. Können Sie das bitte prüfen?\n\nDanke\n{c.contact}\n{c.name}",
        "it", "konditorei", False, order)

    c, order = w.customer("triage_mixed"), w.order_number("triage_mixed")
    new = w.day(w.rng("triage_mixed").randrange(6, 12))
    add("mixed_priority", "Zwei Anliegen: Termin verschieben und eine Allergiefrage",
        f"Betreff: Bestellung {order} verschieben\n\nGuten Tag,\n\nkönnen Sie die Lieferung unserer Bestellung "
        f"{order} auf {w.date_weekday(new)} verschieben? Und noch etwas: Eine Kundin mit Sojaallergie hat für "
        f"diesen Termin eine Torte bestellt – ist der {FLAVOURS['mango_maracuja']} sicher frei von Soja?\n\n"
        f"Viele Grüße\n{c.contact}, {c.name}",
        "qualitaetssicherung", "konditorei", True, order)

    j = w.person("triage_press")
    add("press_request", "Eine Journalistin bittet um ein Interview",
        f"Betreff: Interviewanfrage\n\nGuten Tag,\n\nich schreibe für die Fachzeitschrift „Konditorei & Café“ und "
        f"plane einen Beitrag über vegane Manufakturen. Wäre ein Gespräch mit Ihrer Geschäftsführung in den "
        f"nächsten zwei Wochen möglich? Fotos aus der Produktion würden wir gern selbst machen.\n\n"
        f"Freundliche Grüße\n{j}",
        "marketing", "presse", False, None)
    # --- harder: meant to be missed now and then even by large local models ---------------------------------------

    c, inv = w.customer("triage_week"), w.invoice_number("triage_week")
    week = w.today.isocalendar()[1] + w.rng("triage_week").randrange(3, 6)
    add("calendar_week", "„KW 23“ ist eine Kalenderwoche, keine Bestellnummer",
        f"Betreff: Angebot für KW {week}\n\nHallo,\n\nfür KW {week} planen wir eine Aktionswoche und bräuchten ein "
        f"Angebot über 40 Stück gemischt in 20 cm. Was können Sie uns da preislich anbieten? Die Rechnung {inv} "
        f"vom letzten Monat ist übrigens bezahlt.\n\nViele Grüße\n{c.contact}\n{c.name}, Kundennummer {c.number}",
        "vertrieb", "konditorei", False, None)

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
    return items
