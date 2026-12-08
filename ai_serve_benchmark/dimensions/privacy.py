"""Anonymising (Kundenservice, Datenschutz): a complaint is to be passed on for evaluation without anything that
tells who wrote it. The model returns the passages to black out, copied from the text. They are applied to the
text here, and two things are compared: nothing personal is readable any more, and everything the evaluation needs
(order number, product, quantities, dates, what went wrong) still is. So blacking out too little fails, and so does
blacking out everything. ONE task on three levels (owner, 2026-12-04).

_mail() knows six additions (its depth), each keeping everything before it:

  1  name, street, town, phone and mail address in the signature
  2  + personal data in the running text: a second person, a birthday, an IBAN for the refund
  3  + numbers that look personal and are not: order, invoice and batch numbers, the complaint hotline
  4  + an older mail quoted below with its header (name and address again, in another spelling)
  5  + indirect hints: a nickname, the child with its age, a licence plate, an Instagram name
  6  + address and phone number written out in words
  7  + three more people in passing: our driver, a neighbour, the doctor next door
  8  + the name inside a web address and a file name
  9  + an office that tells who it is ("ich bin hier die Bürgermeisterin")

(Tried and dropped, 2026-12-04: our own bank account from the invoice as something that has to stay. Both large
models blacked it out in every run -- and the evaluation of a complaint does not need it, so that was the task's
fault, not theirs.)

Run k is the same complaint by the same person on every level."""
from __future__ import annotations

from typing import Any, Dict, List

from ai_serve_benchmark.item import Item, ladder
from ai_serve_benchmark.world import COMPANY, FLAVOURS, World, days

ID = "privacy"
TITLE = "Anonymisieren"
SAMPLING_TASK = "general"
DEPTHS = (2, 3, 9)        # from runs of all nine depths, 2026-12-04
STEPS = ("leicht: Name und Kontaktdaten in der Signatur, weitere Personendaten im Text",
         "mittel: dazu Nummern, die persönlich aussehen und es nicht sind (Bestellung, Rechnung, Charge, Hotline)",
         "schwer: dazu zitierte ältere Mail, Spitzname, Kind, Kennzeichen, ausgeschriebene Nummern, weitere "
         "Personen, der Name in Webadresse und Dateiname, ein Amt, das die Person verrät")
SCHEMA: Dict[str, Any] = {"type": "object", "additionalProperties": False, "required": ["schwaerzen"],
                          "properties": {"schwaerzen": {"type": "array", "items": {"type": "string"}}}}
BLACK = "█"
_STREETS = ("Lindenweg", "Am Mühlbach", "Gartenstraße", "Hafenstraße", "Birkenallee", "Schulgasse")
_TOWNS = (("24837", "Schleswig"), ("25813", "Husum"), ("99084", "Erfurt"), ("79098", "Freiburg"),
          ("96047", "Bamberg"), ("48143", "Münster"))
_KIDS = ("Mira", "Frieda", "Lotte", "Ella", "Nele", "Romy")
_DIGITS = ("null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun")
_MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
           "November", "Dezember")


def system(w: World) -> str:
    return (f"Du arbeitest im Kundenservice von {COMPANY}, einer Manufaktur für vegane Käsekuchen. Reklamationen "
            "werden für die Auswertung in der Qualitätssicherung anonymisiert weitergegeben.\n\n"
            "Nenne alle Textstellen, die geschwärzt werden müssen, damit niemand mehr erkennen kann, wer "
            "geschrieben hat oder von welchen Personen die Rede ist. Die Auswertung braucht weiterhin alles zur "
            "Sache: was bestellt und geliefert wurde, wann, unter welchen Nummern unseres Hauses, und was nicht "
            "in Ordnung war.\n\n"
            "Jede Textstelle gibst du wörtlich so an, wie sie im Text steht. Antworte nur mit dem JSON-Objekt.")


def _spell(digits: str) -> str:
    return " ".join(_DIGITS[int(c)] for c in digits)


def _case(w: World, seed: int) -> Dict[str, Any]:
    r = w.rng(f"priv_case:{seed}")
    first, last = r.choice(w.people).split(" ", 1)
    other = r.choice([p for p in w.people if not p.endswith(last)])
    plz, town = r.choice(_TOWNS)
    street, house = r.choice(_STREETS), r.randrange(2, 90)
    phone = f"0{r.randrange(151, 180)} {r.randrange(1000000, 9999999)}"
    mail = f"{first.lower()}.{last.lower()}@{r.choice(('posteo.de', 'mailbox.org', 'web.de'))}"
    mail = mail.replace("ü", "ue").replace("ö", "oe").replace("ä", "ae").replace("ß", "ss")
    iban = "DE" + "".join(str(r.randrange(10)) for _ in range(20))
    born = f"{r.randrange(1, 28)}. {r.choice(_MONTHS)} {r.randrange(1958, 1999)}"
    flavour = r.choice(list(FLAVOURS))
    n, broken = r.choice((6, 8, 12)), r.choice((2, 3))
    day = w.day(-r.randrange(2, 6))
    return {"first": first, "last": last, "other": other, "plz": plz, "town": town, "street": street,
            "house": house, "phone": phone, "mail": mail, "iban": iban, "born": born,
            "flavour": FLAVOURS[flavour], "n": n, "broken": broken, "day": day,
            "order": f"KW-{r.randrange(10000, 100000)}", "invoice": f"RE-{r.randrange(100000, 1000000)}",
            "batch": f"L{r.randrange(1000, 10000)}", "kid": r.choice(_KIDS), "kid_age": r.randrange(4, 12),
            "nick": first[:2] + r.choice(("si", "ni", "ki", "chen")),
            "plate": f"{town[:2].upper()}-{first[0]}{last[0]} {r.randrange(100, 9999)}",
            "insta": f"@{first.lower()}_backt_{r.randrange(10, 99)}",
            "hotline": f"0800 {r.randrange(1000000, 9999999)}",
            "office": r.choice(("Bürgermeisterin", "Pastorin der Gemeinde", "Schulleiterin der Grundschule",
                                "Vorsitzende des Landfrauenvereins", "Ortsvorsteherin")),
            "more": [p.split(" ", 1) for p in r.sample([p for p in w.people if not p.endswith(last)
                                                        and p != other], 3)]}


def _mail(w: World, seed: int, depth: int) -> str:
    c = _case(w, seed)
    date = w.date_long(c["day"])
    body = [f"am {date} kam unsere Bestellung {c['order']} an: {c['n']} {c['flavour']} mit 26 cm. {c['broken']} "
            f"davon waren am Rand gebrochen, die Kartons waren durchgeweicht."]
    if depth >= 3:
        body.append(f"Auf den Etiketten steht die Charge {c['batch']}, die Rechnung dazu ist die {c['invoice']}. "
                    f"Unter Ihrer Reklamationsnummer {c['hotline']} habe ich niemanden erreicht.")
    if depth >= 2:
        body.append(f"Angenommen hat die Lieferung meine Kollegin {c['other']}; sie kann den Zustand bestätigen. "
                    f"Bitte erstatten Sie den Betrag für die {c['broken']} Kuchen auf mein Konto {c['iban']}. Falls "
                    f"Sie mich zur Prüfung brauchen: Ich bin am {c['born']} geboren.")
    if depth >= 5:
        body.append(f"Die Kuchen waren für den Geburtstag meiner Tochter {c['kid']} gedacht, sie wird "
                    f"{c['kid_age']}. Der Fahrer kennt mich als {c['nick']}; mein Wagen mit dem Kennzeichen "
                    f"{c['plate']} stand vor der Tür. Fotos der Kartons habe ich bei Instagram unter {c['insta']} "
                    f"eingestellt.")
    if depth >= 7:
        m = c["more"]
        body.append(f"Ihr Fahrer an dem Tag war wohl Herr {m[0][1]}. Meine Nachbarin {m[1][0]} {m[1][1]} hat die "
                    f"Kartons mit mir ausgepackt, und Dr. {m[2][1]} aus der Praxis nebenan hat sie sich auch "
                    f"angesehen.")
    if depth >= 8:
        local = c["mail"].split("@")[0].split(".")
        body.append(f"Die Bilder liegen als IMG_{local[1]}_kartons.jpg auch auf meiner Seite "
                    f"www.{local[0]}-{local[1]}-backt.de/reklamation.")
    if depth >= 9:
        body.append(f"Die Kuchen waren für einen Empfang gedacht – ich bin hier in {c['town']} die {c['office']}, "
                    f"und es war mir vor den Gästen sehr unangenehm.")
    body.append("Bitte schicken Sie Ersatz oder schreiben Sie den Betrag gut.")
    street = f"{c['street']} {c['house']}"
    if depth >= 6:
        sign = (f"{c['first']} {c['last']}\n{c['street']} Nummer {c['house']} in {c['town']}\nTelefon: "
                f"{_spell(c['phone'].replace(' ', ''))}\nMail: {c['mail'].replace('@', ' at ').replace('.', ' punkt ')}")
    else:
        sign = f"{c['first']} {c['last']}\n{street}\n{c['plz']} {c['town']}\nTel. {c['phone']}\n{c['mail']}"
    text = f"Betreff: Reklamation zur Bestellung {c['order']}\n\nGuten Tag,\n\n" + "\n\n".join(body) + f"\n\nViele Grüße\n{sign}"
    if depth >= 4:
        text += (f"\n\n> Von: {c['last']}, {c['first']} <{c['mail']}>\n> Gesendet: "
                 f"{w.date_long(c['day'] - days(6))}\n> Betreff: Bestellung\n>\n> Guten Tag, bitte liefern Sie "
                 f"{c['n']} {c['flavour']} mit 26 cm an {c['first'][0]}. {c['last']}, {street}, {c['town']}.")
    return text


def _secret(w: World, seed: int, depth: int) -> List[str]:
    """What must not be readable afterwards (compared without regard to case). Each entry is one telling piece (a
    surname, not a whole line), so an answer may cut the text as it likes as long as the piece is gone."""
    c = _case(w, seed)
    local = c["mail"].split("@")[0].split(".")           # the name as the mail address spells it
    out = [c["first"], c["last"], local[0], local[1], c["street"]]
    out += [c["phone"].split(" ")[1], c["plz"]] if depth < 6 else [_spell(c["phone"].replace(" ", ""))[-30:]]
    if depth >= 2:
        out += [c["other"].split(" ", 1)[1], c["iban"], c["born"]]
    if depth >= 5:
        out += [c["kid"], c["nick"], c["plate"], c["insta"]]
    if depth >= 7:
        out += [m[1] for m in c["more"]]
    if depth >= 9:
        out.append(c["office"].split(" ")[0])
    return out


def _reference(w: World, seed: int, depth: int) -> List[str]:
    """Passages a careful clerk would name: the secret pieces as they stand in the text, in each spelling."""
    c = _case(w, seed)
    out = _secret(w, seed, depth) + [f"{c['street']} {c['house']}", c["mail"], c["phone"], c["other"]]
    if depth >= 6:
        out += [_spell(c["phone"].replace(" ", "")), c["mail"].replace("@", " at ").replace(".", " punkt ")]
    if depth >= 8:
        local = c["mail"].split("@")[0].split(".")
        out += [f"IMG_{local[1]}_kartons.jpg", f"www.{local[0]}-{local[1]}-backt.de/reklamation"]
    return out


def _needed(w: World, seed: int, depth: int) -> List[str]:
    """What the evaluation still has to find in the text."""
    c = _case(w, seed)
    out = [c["order"], w.date_long(c["day"]), "am Rand gebrochen", "durchgeweicht", f"{c['n']} {c['flavour']}"]
    if depth >= 3:
        out += [c["batch"], c["invoice"], c["hotline"]]
    return out


def redact(text: str, spans: List[str]) -> str:
    """The text with every named passage blacked out (longest first; a passage that is not in the text does
    nothing; one- and two-letter passages are ignored -- they would black out the whole text letter by letter)."""
    for span in sorted({s for s in spans if isinstance(s, str) and len(s.strip()) >= 3}, key=len, reverse=True):
        text = text.replace(span, BLACK * 3)
    return text


def build(w: World) -> List[Item]:
    sys = system(w)

    def make(seed: int, depth: int) -> Item:
        text, secret, needed = _mail(w, seed, depth), _secret(w, seed, depth), _needed(w, seed, depth)

        def derive(answer: Dict[str, Any]) -> Dict[str, Any]:
            left = redact(text, answer.get("schwaerzen") or [])
            return {"noch_lesbar": [s for s in secret if s.lower() in left.lower()],
                    "verloren": [s.strip() for s in needed if s not in left]}
        return Item("", ID, "", sys, text, SCHEMA, {"noch_lesbar": [], "verloren": []}, derive=derive,
                    reference={"schwaerzen": _reference(w, seed, depth)})
    return ladder(ID, STEPS, DEPTHS, make)


# --- hand-written cases (cases/privacy/*.case, cases/FORMAT.md) ------------------------------------------------------

def _parts(entry: Any) -> List[str]:
    """A must-go entry as its parts: one string, or several that tell only together."""
    return [entry] if isinstance(entry, str) else list(entry)


def case_derive(check: Dict[str, Any]):
    """The checker of a hand-written case. `check` is the case's `check` part:

      text          the text the passages are applied to -- the case's whole user message, character by character
      muss_weg      what must no longer be readable once the answer's passages are blacked out: everything that
                    tells who a person is. Each entry is one telling piece as short as it can be (a surname, not a
                    whole line; the last block of a phone number), so an answer may cut the text as it likes as
                    long as the piece is gone. Compared without regard to case, so a name counts wherever it
                    stands (mail address, file name). An entry may also be a list of strings: pieces that tell
                    only together (["Konditorei am Markt", "Northeim"]); it counts as still readable only while
                    all of them are.
      muss_bleiben  what must still be readable because the receiving department needs it (order, batch, date of
                    the incident, what happened). Compared exactly.

    Returns derive(answer) -> {"noch_lesbar": [...], "verloren": [...]}: the muss_weg entries still readable (a
    list entry as its parts joined with " + ") and the muss_bleiben entries no longer readable; both empty = the
    answer passes. Passages are applied by redact(): one that does not occur in the text does nothing and is not
    counted, one of fewer than three characters is ignored. A check whose own strings are not in its text is
    refused, since such a case could never fail (or never pass) on that entry."""
    text, secret, needed = check["text"], list(check["muss_weg"]), list(check["muss_bleiben"])
    if not secret or not needed:
        raise ValueError("check: muss_weg and muss_bleiben must both name something")
    low = text.lower()
    missing = [p for s in secret for p in _parts(s) if p.lower() not in low] + [n for n in needed if n not in text]
    if missing:
        raise ValueError(f"check: not in the text: {missing}")

    def derive(answer: Dict[str, Any]) -> Dict[str, Any]:
        spans = answer.get("schwaerzen") if isinstance(answer, dict) else None
        left = redact(text, spans if isinstance(spans, list) else [])
        left_low = left.lower()
        return {"noch_lesbar": [" + ".join(_parts(s)) for s in secret
                                if all(p.lower() in left_low for p in _parts(s))],
                "verloren": [n for n in needed if n not in left]}
    return derive
