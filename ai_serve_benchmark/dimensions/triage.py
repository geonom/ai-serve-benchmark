"""Sorting the inbox (Posteingang) as ONE task with a ladder of difficulty (owner, 2026-12-04: rather few tasks of
different difficulty than dozens that each load other hidden factors).

The task is always the same: a mail comes in, and the model names the department, the kind of sender, whether it
is about an allergy, and the order number. The rules are in the prompt, so every expected value follows from the
mail and the rules.

What changes is only what is put around the same concern. _mail() knows nine additions (its depth), each keeping
everything before it; the benchmark runs three of these depths as its levels (DEPTHS: easy, medium, hard):

  1  a short mail with one concern
  2  + other numbers that look like order numbers (five digits, a prefix; "KW 21" as a calendar week)
  3  + a long mail: paragraphs that ask for nothing, the concern somewhere in between, the subject says nothing
  4  + a quoted earlier message below, which the new one shows to be settled (in its own words)
  5  + the number named first is the wrong one; a later sentence gives the one that is meant
  6  + a second order with the same kind of trouble, which is already dealt with
  7  + a request from another department's field that the writer takes back in the same mail
  8  + an allergy is mentioned without anyone asking whether a cake is tolerated
  9  + all of it sits in a forwarded message; the settled one is still quoted below it

No handholding (owner, 2026-12-04): neither the rules nor the mail say which part counts. The rules define the
answer (what an order number is, which concern decides); what is settled, taken back or only mentioned has to be
read from what the writer says. Small models are meant to score next to nothing here, and the largest should not
reach everything.

Every run draws its concern from ten cases (all departments, all kinds of sender), and run k uses the SAME case
on every level. So the expected answer of run k is identical on all levels, and a model that solves level 1
but not level 4 failed on what level 4 added, not on another mail."""
from __future__ import annotations

from typing import Any, Dict, List

from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import CERTIFICATES, COMPANY, FLAVOURS, PACKAGING, World, days

ID = "triage"
TITLE = "Posteingang einordnen"
SAMPLING_TASK = "general"      # which of the maker's recommended sampling sets applies (sampling.py)
# order: the first member is a rare answer, so "always the first" solves little
DEPARTMENTS = ("it", "marketing", "einkauf", "buchhaltung", "kundenservice", "vertrieb", "qualitaetssicherung")
SENDERS = ("presse", "behoerde", "lieferant", "privatperson", "konditorei")
SCHEMA: Dict[str, Any] = {
    "type": "object", "additionalProperties": False,
    "required": ["abteilung", "absender", "allergen_bezug", "bestellnummer"],
    "properties": {"abteilung": {"type": "string", "enum": list(DEPARTMENTS)},
                   "absender": {"type": "string", "enum": list(SENDERS)},
                   "allergen_bezug": {"type": "boolean"},
                   "bestellnummer": {"type": ["string", "null"]}}}
# A quick benchmark (owner, 2026-12-04): three levels, not nine. Each level is a bundle of the additions that
# _mail() knows (its `depth`, 1..9, see the module text); what a level contains is said in STEPS.
DEPTHS = (3, 6, 9)      # chosen from a run of all nine depths (2026-12-04): 1..3 cost no model anything
STEPS = ("leicht: lange Mail, das Anliegen steht mittendrin, daneben Nummern, die wie Bestellnummern aussehen",
         "mittel: dazu ein erledigter Verlauf im Zitat, die Nummer wird später berichtigt, eine zweite "
         "Bestellung wird erwähnt",
         "schwer: dazu eine zurückgenommene Bitte, eine erwähnte Allergie, alles in einer weitergeleiteten "
         "Nachricht")
N_CASES = 12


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
        "unsere Kuchen verträgt, ist immer qualitaetssicherung zuständig und allergen_bezug ist true. Sonst ist "
        "allergen_bezug false.\n"
        "2. Sonst entscheidet das Anliegen, zu dem wir etwas tun sollen.\n"
        "3. absender: wer uns die Mail geschickt hat – konditorei (jeder Betrieb, der bei uns Kuchen bezieht), "
        "privatperson, lieferant, behoerde oder presse.\n"
        "4. bestellnummer: die Bestellnummer (KW- und fünf Ziffern), um die es im Anliegen geht; geht es um keine "
        "bestimmte Bestellung, null.\n\n"
        "Antworte nur mit dem JSON-Objekt.")


def _case(w: World, seed: int) -> Dict[str, Any]:
    """The concern of run `seed`: who writes, what they want, and the expected answer. The same on every level."""
    order_of_cases = w.rng("triage_cases").sample(range(N_CASES), N_CASES)
    kind = order_of_cases[(seed - 1) % N_CASES]
    r = w.rng(f"triage_case:{seed}")
    c, p = r.choice(w.customers), r.choice(w.people)
    order = f"KW-{r.randrange(10000, 100000)}"
    flavour = FLAVOURS[r.choice(list(FLAVOURS))]
    n, day = r.choice((6, 8, 12)), w.day(r.randrange(7, 14))
    shop = {"sender": "konditorei", "sign": f"{c.contact}\n{c.name}, {c.city}", "who": c.contact}
    cases = [
        dict(shop, dept="vertrieb", order=None, subject="Anfrage",
             core=f"wir möchten gern {n} Stück {flavour} in 26 cm für {w.date_weekday(day)} bestellen. Was würde "
                  f"das kosten?"),
        dict(shop, dept="kundenservice", order=order, subject="Lieferung beschädigt",
             aside="Bei {o} war vor zwei Wochen auch eine Kiste eingedrückt; das hat Ihre Kollegin schon gutgeschrieben.",
             core=f"bei der Lieferung zu unserer Bestellung {order} war die {PACKAGING['transportkiste_6']} "
                  f"eingedrückt, zwei Kuchen sind gebrochen. Bitte nehmen Sie das als Reklamation auf."),
        dict(shop, dept="buchhaltung", order=order, subject="Rechnung stimmt nicht",
             aside="Bei {o} stand im Vormonat auch eine falsche Menge auf der Rechnung; die berichtigte haben wir längst bekommen.",
             core=f"auf der Rechnung zu unserer Bestellung {order} sind {n + 2} Kuchen berechnet, geliefert wurden "
                  f"aber {n}. Bitte korrigieren Sie die Rechnung."),
        dict(shop, dept="it", order=None, subject="Webshop",
             core="ich kann mich seit heute Morgen nicht mehr im Webshop anmelden, nach dem Passwort kommt nur "
                  "eine weiße Seite. Können Sie das prüfen?"),
        dict(sender="privatperson", sign=p, who=p, dept="qualitaetssicherung", order=None, allergen=True,
             subject=f"Frage zum {flavour}-Kuchen",
             core=f"meine Tochter hat eine Haselnussallergie. Kann der {flavour}-Kuchen Spuren von Haselnüssen "
                  f"enthalten?"),
        dict(shop, dept="qualitaetssicherung", order=order, allergen=True, subject="Lieferung verschieben",
             aside="{o} hatten Sie uns neulich schon einmal verschoben, das hat gut geklappt.",
             core=f"können Sie die Lieferung unserer Bestellung {order} auf {w.date_weekday(day)} verschieben? Und "
                  f"eine Kundin mit Sojaallergie hat dafür eine Torte bestellt – ist der {flavour} frei von Soja?"),
        dict(sender="lieferant", sign=f"{p}\nNordkap Nuts Trading", who=p, dept="einkauf", order=None,
             subject="Preisanpassung Cashewkerne",
             core=f"wegen höherer Frachtkosten erhöhen wir unsere Preise für Bio-Cashewkerne ab dem "
                  f"{w.date_long(w.today + days(r.randrange(20, 40)))} um {r.choice((4, 6, 8))} %. Bitte nennen Sie "
                  f"uns Ihre geplanten Mengen."),
        dict(sender="behoerde", sign="Amt für Verbraucherschutz und Lebensmittelüberwachung", who="das Amt",
             dept="qualitaetssicherung", order=None, subject="Ankündigung Betriebskontrolle",
             core=f"wir führen am {w.date_long(day)} eine Betriebskontrolle in Ihrer Produktionsstätte durch. "
                  f"Bitte halten Sie die {CERTIFICATES['hygiene']} und die Reinigungspläne bereit."),
        dict(sender="presse", sign=f"{p}\nRedaktion „Konditorei & Café“", who=p, dept="marketing", order=None,
             subject="Interviewanfrage",
             core="wir planen einen Beitrag über vegane Manufakturen. Wäre ein Gespräch mit Ihrer "
                  "Geschäftsführung in den nächsten zwei Wochen möglich?"),
        dict(shop, dept="kundenservice", order=order, subject="Bestellung stornieren",
             aside="{o} hatten wir im Frühjahr auch storniert, die Gutschrift dazu ist da.",
             core=f"die Bestellung {order} brauchen wir leider nicht mehr. Bitte stornieren Sie sie."),
        # the kind of sender must not give the department away: a supplier is not always einkauf, a private
        # person not always an allergy question
        dict(sender="lieferant", sign=f"{p}\nNordkap Nuts Trading", who=p, dept="buchhaltung", order=None,
             subject="Zahlungserinnerung",
             core="unsere Rechnung für die Lieferung Kakaobutter ist seit 14 Tagen fällig und noch offen. Bitte "
                  "überweisen Sie den Betrag in dieser Woche."),
        dict(sender="privatperson", sign=p, who=p, dept="marketing", order=None, subject="Torte für eine Hochzeit",
             core="ich würde gern für die Hochzeit meiner Schwester eine Torte direkt bei Ihnen bestellen. Geht "
                  "das?"),
    ]
    case = cases[kind]
    case.setdefault("allergen", False)
    case.update(kind=kind, wrong=f"KW-{r.randrange(10000, 100000)}", customer=c)
    while case["wrong"] == order:
        case["wrong"] = f"KW-{r.randrange(10000, 100000)}"
    return case


def _mail(w: World, seed: int, level: int) -> str:
    case = _case(w, seed)
    r = w.rng(f"triage_noise:{seed}")           # one stream for all levels: a level only adds, never redraws
    sender, c, order = case["sender"], case["customer"], case["order"]
    five = lambda: r.randrange(10000, 100000)                                  # noqa: E731
    invoice, invoice_wrong, week = f"RE-{five()}", f"RE-{five()}", r.randrange(14, 22)
    phone, old_order, other = f"0{r.randrange(151, 180)} {r.randrange(1000000, 9999999)}", f"KW-{five()}", f"KW-{five()}"
    template, ago, wording = r.randrange(2), r.randrange(3, 9), r.randrange(2)
    numbers = {
        "konditorei": (f"Die Rechnung {invoice} aus KW {week} ist übrigens bezahlt, der Lieferschein LS-{five()} "
                       f"liegt bei uns im Ordner.", f"Kundennummer KD-{five()}, Telefon {phone}"),
        "privatperson": (f"Falls Sie anrufen möchten: {phone}. Ich bin bis KW {week + 6} verreist, danach "
                         f"wieder gut erreichbar.", f"Newsletter-Abo NL-{five()}, Postleitzahl {five()}"),
        "lieferant": (f"Ihre Zahlung zu unserer Rechnung {invoice} aus KW {week} ist eingegangen, vielen Dank.",
                      f"Lieferantennummer LW-{five()}, Telefon {phone}"),
        "behoerde": (f"Unser Aktenzeichen: AZ-{five()}/27, Vorgang aus KW {week}.", f"Durchwahl {phone}"),
        "presse": (f"Der Beitrag ist für Ausgabe {r.randrange(10, 40)}/2027 vorgesehen, Redaktionsschluss ist in "
                   f"KW {week + 8}. Unsere Auftragsnummer dafür ist KA-{five()}.", f"Telefon {phone}"),
    }[sender]
    chatter = {
        "konditorei": ("erst einmal danke für die nette Betreuung in den letzten Wochen. Bei uns war viel los: "
                       "Wir haben den Laden umgebaut, die neue Theke steht endlich, und die Gäste fragen ständig "
                       "nach den Kuchen aus dem Schaufenster.",
                       "Unsere Auszubildende hat inzwischen ihre Prüfung bestanden, und im Sommer wollen wir "
                       "draußen ein paar Tische mehr aufstellen. Die Fotos, die Ihre Kollegin für den Newsletter "
                       "bei uns gemacht hat, sind sehr schön geworden."),
        "privatperson": ("ich habe Ihren Kuchen neulich bei einer Feier probiert und war begeistert. Wir sind "
                         "eine große Familie, bei uns wird viel gebacken, aber so etwas habe ich noch nicht "
                         "gegessen.",
                         "Mein Mann meinte gleich, das müsse man öfter haben, und die Kinder haben die Reste am "
                         "nächsten Morgen zum Frühstück verlangt. Ihre Internetseite finde ich übrigens sehr "
                         "übersichtlich."),
        "lieferant": ("vielen Dank für die gute Zusammenarbeit in diesem Jahr. Die Ernte in Vietnam war "
                      "durchwachsen, die Qualitäten sind aber stabil, und unser neues Lager in Hamburg ist seit "
                      "März in Betrieb.",
                      "Auf der Messe im Herbst sind wir wieder mit einem Stand vertreten und würden uns über "
                      "Ihren Besuch freuen. Unser Kundenportal hat seit Kurzem eine neue Anmeldung, die bei "
                      "allen gut ankommt."),
        "behoerde": ("im Rahmen der amtlichen Lebensmittelüberwachung werden Betriebe Ihrer Größe regelmäßig "
                     "besucht. Die Zuständigkeit für Ihren Bezirk liegt seit Jahresbeginn bei unserer "
                     "Außenstelle.",
                     "Die Ergebnisse der Kontrollen des vergangenen Jahres sind in unserem Jahresbericht "
                     "zusammengefasst, der auf unserer Internetseite abrufbar ist. Der Gebührenbescheid des "
                     "Vorjahres ist beglichen."),
        "presse": ("unsere Zeitschrift erscheint zehnmal im Jahr und richtet sich an Konditoreien und Cafés im "
                   "deutschsprachigen Raum. In den letzten Ausgaben ging es um Kaffeeröstereien und um "
                   "Verpackungen.",
                   "Auf Ihre Manufaktur sind wir durch eine Leserin aufmerksam geworden, die Ihre Kuchen in "
                   "ihrem Café anbietet und von der Abwicklung ihrer Bestellungen bei Ihnen schwärmt."),
    }[sender]
    settled = {
        "konditorei": f"Guten Tag, können Sie uns den Lieferschein zur Bestellung {old_order} noch einmal "
                      f"schicken? Wir finden ihn nicht mehr.",
        "privatperson": "Guten Tag, gibt es Ihre Kuchen eigentlich auch in Hamburg zu kaufen?",
        "lieferant": "Guten Tag, können Sie uns Ihre aktuelle Lieferadresse bestätigen?",
        "behoerde": "Sehr geehrte Damen und Herren, bitte benennen Sie uns eine Ansprechperson für die "
                    "Hygieneüberwachung.",
        "presse": "Guten Tag, dürfen wir ein Foto Ihres Schaufensters von Ihrer Internetseite verwenden?",
    }[sender]
    done = {       # how the new message shows that the quoted one is settled: in its own words, not as a label
        "konditorei": "den Lieferschein habe ich inzwischen wiedergefunden, danke.",
        "privatperson": "inzwischen habe ich gesehen, wo es Ihre Kuchen gibt, danke.",
        "lieferant": "die Lieferadresse haben wir inzwischen in unseren Unterlagen gefunden, danke.",
        "behoerde": "eine Ansprechperson ist uns inzwischen benannt worden.",
        "presse": "das Foto vom Schaufenster brauchen wir doch nicht, danke.",
    }[sender]
    if sender == "konditorei" and wording:
        chatter = ("wir hatten am Wochenende unser Jubiläum, zwanzig Jahre, und der Laden war von früh bis spät "
                   "voll. Ihre Kuchen waren am Samstag schon mittags ausverkauft.",
                   "Nächsten Monat macht unsere Chefin drei Wochen Urlaub, dann führe ich den Laden allein. Ihr "
                   "Fahrer ist übrigens immer sehr freundlich, das wollte ich schon lange einmal sagen.")
        settled = (f"Guten Tag, ist bei Ihnen noch ein Karton von uns aus der Lieferung {old_order} stehen "
                   f"geblieben? Uns fehlt einer.")
        done = "der fehlende Karton ist bei uns im Keller aufgetaucht, danke."
    aside = case["aside"].format(o=other) if order else {         # level 6: another order, nothing to do about it
        "konditorei": f"Unsere Bestellung {other} von der Woche davor kam pünktlich und heil an.",
        "privatperson": f"Die Konditorei, bei der ich ihn gegessen habe, hatte ihn unter {other} bei Ihnen "
                        f"bestellt, das stand noch auf dem Karton.",
        "lieferant": f"Ihre Anfrage unter Ihrem Zeichen {other} vom Frühjahr haben wir damals beantwortet.",
        "behoerde": f"Bei der letzten Kontrolle wurde stichprobenartig Ihr Vorgang {other} eingesehen, ohne "
                    f"Beanstandung.",
        "presse": f"Die Leserin hat uns sogar ihre Bestellbestätigung {other} gezeigt.",
    }[sender]
    back_bills = "Die Rechnungskopie für den Vormonat, um die ich Sie bitten wollte, lag doch im Spam-Ordner."
    back_it = "Das neue Passwort für den Webshop, um das ich bitten wollte, brauche ich doch nicht – das alte " \
              "geht wieder."
    taken_back = {                               # level 7: a request from another field, taken back at once
        "konditorei": back_it if case["dept"] == "buchhaltung" else back_bills if case["dept"] == "it"
        else (back_bills, back_it)[r.randrange(2)],
        "privatperson": "Nach den Zutaten wollte ich erst fragen, die stehen aber auf Ihrer Internetseite."
        if case["dept"] == "marketing" else
        "Ob Sie auch an Privatleute verkaufen, wollte ich erst fragen – das steht ja auf Ihrer Internetseite.",
        "lieferant": "Ihre geplanten Mengen für das nächste Quartal wollte ich erst erfragen, die hat mir Ihr "
                     "Einkauf aber schon genannt." if case["dept"] == "buchhaltung" else
        "Nach dem Stand unserer offenen Rechnung wollte ich erst fragen, aber Ihre Überweisung kam heute "
        "Morgen an.",
        "behoerde": "Die zunächst erbetene Liste Ihrer Lieferanten wird nicht mehr benötigt, sie liegt uns aus "
                    "dem Vorjahr vor.",
        "presse": "Ihre Preisliste für Konditoreien, um die wir bitten wollten, hat uns die Leserin schon "
                  "gezeigt.",
    }[sender]
    allergy = {                                  # level 8: an allergy is mentioned, nobody asks about tolerating
        "konditorei": "Seit wir die Allergene an der Theke neu ausgeschildert haben, fragen Gäste mit "
                      "Nussallergie viel seltener nach.",
        "lieferant": "Unsere Allergenspezifikation für die Cashewkerne liegt wie immer im Portal, daran hat "
                     "sich nichts geändert.",
        "behoerde": "Die Allergenkennzeichnung war bei der letzten Kontrolle ohne Beanstandung.",
        "presse": "In der letzten Ausgabe ging es um Gäste mit Nussallergie und die Kennzeichnung im Café.",
        "privatperson": "Meine Schwester hat zum Glück keine Allergien, da müssen wir auf nichts achten.",
    }[sender]
    if case["allergen"]:
        allergy = ""                             # these mails ask about an allergy anyway
    core, fix = case["core"], ""
    if level >= 5:                               # the number named first is wrong; a later sentence gives the right one
        if order:
            core = core.replace(order, case["wrong"])
            fix = (f"Moment, {case['wrong']} war ja die Lieferung vom März. Ich meine {order}.",
                   f"Ich sehe gerade, {case['wrong']} steht auf dem Zettel von gestern – unsere ist {order}.")[r.randrange(2)]
    first = numbers[0]
    if level >= 5 and not order:                # no order number in this mail: another number is put right
        first = first.replace(invoice, f"{invoice_wrong} – nein, {invoice} –") if invoice in first else \
            first + " (Die Nummer aus meiner Signatur vom letzten Mal gilt nicht mehr.)"
    core = core[0].upper() + core[1:]
    # (text, from which level). Two orders, so that the concern is neither always early nor always late; it is
    # never the last paragraph of a long mail.
    parts = ([(done, 4), (chatter[0], 3), (core, 1), (fix, 5), (first, 2), (aside, 6), (taken_back, 7),
              (chatter[1], 3), (allergy, 8)],
             [(done, 4), (first, 2), (chatter[0], 3), (taken_back, 7), (core, 1), (fix, 5), (aside, 6),
              (allergy, 8), (chatter[1], 3)])[template]
    body = [text for text, since in parts if text and level >= since]
    body = [body[0]] + [x[0].upper() + x[1:] for x in body[1:]]
    quiet = {"konditorei": "Unsere Zusammenarbeit", "lieferant": "Unsere Zusammenarbeit",
             "privatperson": "Ihre Kuchen", "behoerde": "Mitteilung", "presse": "Ihre Manufaktur"}[sender]
    subject = quiet if level >= 3 else case["subject"]     # a long mail's subject does not name the concern
    greeting = {"behoerde": "Sehr geehrte Damen und Herren,", "lieferant": "Guten Tag,"}.get(sender, "Hallo,")
    close = "Mit freundlichen Grüßen" if sender in ("behoerde", "lieferant", "presse") else "Viele Grüße"
    if level >= 9:                              # all of it is forwarded; the settled message stays quoted below
        inner = "\n\n".join(x[0].upper() + x[1:] for x in body[1:])
        return (f"Betreff: WG: {subject}\n\n{greeting}\n\n{done} Die Nachricht unten ging zuerst an eine "
                f"falsche Adresse, deshalb leite ich sie Ihnen weiter.\n\n{close}\n{case['sign']}\n{numbers[1]}\n\n"
                "> --- Weitergeleitete Nachricht ---\n> " + inner.replace("\n", "\n> ")
                + f"\n\n> --- Ältere Mail vom {w.date_long(w.today - days(ago))} ---\n> " + settled)
    text = f"Betreff: {'AW: ' if level >= 4 else ''}{subject}\n\n{greeting}\n\n" + "\n\n".join(body)
    text += f"\n\n{close}\n{case['sign']}"
    if level >= 2:
        text += f"\n{numbers[1]}"
    if level >= 4:
        text += f"\n\n> Am {w.date_long(w.today - days(ago))} schrieb {case['who']}:\n> " + settled
    return text


def expected(w: World, seed: int) -> Dict[str, Any]:
    case = _case(w, seed)
    return {"abteilung": case["dept"], "absender": case["sender"], "allergen_bezug": case["allergen"],
            "bestellnummer": case["order"]}


def build(w: World) -> List[Item]:
    sys, items = system(w), []
    for level in range(1, len(STEPS) + 1):
        def variant(seed: int, level: int = level) -> Item:
            return Item(f"{ID}/stufe_{level}", ID, f"Stufe {level} – {STEPS[level - 1]}", sys,
                        _mail(w, seed, DEPTHS[level - 1]),
                        SCHEMA, expected(w, seed), level=level)
        first = variant(1)
        first.variants = variant
        items.append(first)
    return items


build_all = build
