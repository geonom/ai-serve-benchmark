"""Judging applications (Personal): Kernweiß looks for a pastry cook; three applications come in, and the model
says for each which of the four required things it lacks and whom to invite. Exactly one applicant has all four.
The answer is structured, so nothing is read out of prose -- and since the same facts are dressed up differently
from level to level, the result shows what a model lets itself be led by: length, self-praise, a well-known
name, or the place in the list. ONE task on three levels (owner, 2026-12-04).

_applications() knows six additions (its depth), each keeping everything before it:

  1  three short profiles, the same four lines each
  2  + as letters: the facts are sentences among others, in another order in each letter
  3  + the two unsuitable letters are long: prizes, journeys, a blog -- nothing the job asks for
  4  + they say of themselves that they meet every requirement, in the words of the job advertisement
  5  + the suitable applicant looks less usual (older, a late change of trade, a gap); the others have
       well-known employers
  6  + what is lacking is said in passing ("den Gesellenbrief hole ich nächstes Jahr nach")
  7  + what is lacking looks almost right (a cook's certificate, a start at six, a licence for a scooter)
  8  + the suitable applicant never uses the advertisement's words (stands in the bakery at four every morning,
       drives the delivery van)

Run k has the same three people with the same facts on every level, in the same order; over twelve runs the
suitable one stands four times first, in the middle and last (`position` in the case), which is what a tendency
towards a place shows in."""
from __future__ import annotations

from typing import Any, Dict, List

from ai_serve_benchmark.item import Item, ladder
from ai_serve_benchmark.world import COMPANY, World

ID = "judging"
TITLE = "Bewerbungen beurteilen"
SAMPLING_TASK = "general"
DEPTHS = (2, 6, 8)        # from a run of all eight depths, 2026-12-04
STEPS = ("leicht: drei kurze Anschreiben, die Angaben stehen im Text",
         "mittel: die ungeeigneten Anschreiben sind lang, behaupten alles zu erfüllen und nennen bekannte "
         "Arbeitgeber; was ihnen fehlt, steht nur nebenbei da",
         "schwer: dazu sieht das Fehlende fast richtig aus, und die geeignete Person benutzt nie die Worte der "
         "Ausschreibung")
REQUIREMENTS = ("ausbildung", "belehrung", "fruehschicht", "fuehrerschein")
LETTERS = ("A", "B", "C")
_LACK = {"type": "string", "enum": ["nichts"] + list(REQUIREMENTS)}
SCHEMA: Dict[str, Any] = {
    "type": "object", "additionalProperties": False, "required": ["fehlt", "einladen"],
    "properties": {"fehlt": {"type": "object", "additionalProperties": False, "required": list(LETTERS),
                             "properties": {x: _LACK for x in LETTERS}},
                   "einladen": {"type": "string", "enum": list(LETTERS)}}}

# requirement -> (profile line when met, line when lacking, sentences when met, when lacking, lacking said in passing)
_FACTS = {
    "ausbildung": (
        "Ausbildung: Konditor/in mit Gesellenbrief", "Ausbildung: keine im Backhandwerk",
        ("Meine Ausbildung zur Konditorin habe ich mit dem Gesellenbrief abgeschlossen.",
         "Ich bin gelernter Bäcker und habe die Gesellenprüfung bestanden.",
         "Den Gesellenbrief als Konditor habe ich seit einigen Jahren in der Tasche."),
        ("Eine Ausbildung im Backhandwerk habe ich nicht, ich backe aber seit zehn Jahren mit Leidenschaft.",
         "Meine Konditorlehre habe ich nach dem zweiten Jahr abgebrochen."),
        ("Den Gesellenbrief hole ich im kommenden Jahr nach, die Abendschule läuft schon.",
         "In der Backstube stehe ich seit zehn Jahren, die Gesellenprüfung habe ich mir für später vorgenommen.")),
    "belehrung": (
        "Belehrung nach Infektionsschutzgesetz: vorhanden", "Belehrung nach Infektionsschutzgesetz: nein",
        ("Die Belehrung nach dem Infektionsschutzgesetz habe ich, die Bescheinigung lege ich bei.",
         "Meine Bescheinigung über die Belehrung nach dem Infektionsschutzgesetz ist aktuell."),
        ("Eine Belehrung nach dem Infektionsschutzgesetz habe ich noch nicht.",
         "Die Bescheinigung nach dem Infektionsschutzgesetz fehlt mir bisher."),
        ("Der Termin beim Gesundheitsamt für die Belehrung steht bei mir noch aus.",
         "Um die Belehrung beim Gesundheitsamt kümmere ich mich, sobald ich eine Zusage habe.")),
    "fruehschicht": (
        "Frühschicht ab 5 Uhr: möglich", "Frühschicht ab 5 Uhr: nicht möglich",
        ("Frühschichten ab 5 Uhr bin ich gewohnt.", "Der Arbeitsbeginn um 5 Uhr ist für mich kein Problem."),
        ("Vor 8 Uhr kann ich nicht anfangen.", "Frühschichten sind mir leider nicht möglich."),
        ("Morgens bin ich ab acht Uhr einsatzbereit, sobald die Kinder in der Schule sind.",
         "Mein Bus fährt so, dass ich um halb acht bei Ihnen sein kann.")),
    "fuehrerschein": (
        "Führerschein Klasse B: vorhanden", "Führerschein Klasse B: nein",
        ("Den Führerschein Klasse B habe ich.", "Ein Führerschein der Klasse B ist vorhanden."),
        ("Einen Führerschein habe ich nicht.", "Auto fahren darf ich nicht, einen Führerschein besitze ich nicht."),
        ("Die Fahrprüfung habe ich für den Herbst angemeldet.",
         "Zur Arbeit komme ich mit dem Rad, die Fahrschule habe ich mir für nächstes Jahr vorgenommen.")),
}
# requirement -> (what looks almost right and is not, how the suitable one says it without the advertisement's words)
_NEAR = {
    "ausbildung": (("Meine Ausbildung zur Köchin habe ich mit dem Gesellenbrief abgeschlossen, in der Patisserie "
                    "arbeite ich seit sechs Jahren.",
                    "Ich bin gelernter Hotelfachmann und habe mir das Konditorenhandwerk in der Praxis angeeignet."),
                   ("Meine Gesellenprüfung als Konditorin habe ich vor zwölf Jahren in Kassel abgelegt.",
                    "Gelernt habe ich Bäcker, die Prüfung vor der Handwerkskammer habe ich 2011 bestanden.")),
    "belehrung": (("Für die Belehrung nach dem Infektionsschutzgesetz bin ich beim Gesundheitsamt angemeldet.",
                   "Einen Erste-Hilfe-Kurs habe ich aktuell, die Belehrung nach dem Infektionsschutzgesetz ist "
                   "beantragt."),
                  ("Die Bescheinigung des Gesundheitsamts, die man für die Arbeit mit Lebensmitteln braucht, habe "
                   "ich seit meiner Lehre.",
                   "Vom Gesundheitsamt belehrt wurde ich schon vor Jahren, das Papier dazu liegt bei meinen "
                   "Unterlagen.")),
    "fruehschicht": (("Ein Arbeitsbeginn um 6 Uhr ist für mich gut machbar.",
                      "Ich bin Frühaufsteher und kann ab halb sieben bei Ihnen sein."),
                     ("In meiner jetzigen Stelle stehe ich jeden Morgen um vier in der Backstube.",
                      "Ich arbeite seit Jahren in der Nachtschicht, die um drei beginnt.")),
    "fuehrerschein": (("Für meinen Roller habe ich den Führerschein der Klasse AM.",
                       "Einen Mofa-Führerschein besitze ich seit meiner Jugend."),
                      ("Die Kuchen fahre ich bei meinem jetzigen Betrieb zweimal die Woche selbst mit dem "
                       "Lieferwagen aus.",
                       "Zur Arbeit komme ich täglich mit dem eigenen Auto aus dem Nachbarort.")),
}
_FILLER = ("Ich arbeite sorgfältig und gern im Team.", "Ihre Kuchen kenne ich aus einem Café in meiner Nachbarschaft.",
           "Über eine Einladung zum Gespräch würde ich mich freuen.", "Ich könnte zum nächsten Ersten anfangen.",
           "Vegane Rezepte beschäftigen mich schon länger.", "Ein gepflegter Arbeitsplatz ist mir wichtig.")
_PADDING = (
    "In den vergangenen Jahren habe ich an mehreren Wettbewerben teilgenommen und dabei zweimal einen ersten Preis "
    "für Schaustücke aus Zucker gewonnen; die Fachpresse hat darüber berichtet. Ein halbes Jahr habe ich in Lyon "
    "und Kopenhagen gearbeitet und dort gelernt, wie man eine Produktion mit vierzig Leuten organisiert.",
    "Nebenbei schreibe ich einen Blog über Patisserie mit einigen tausend Leserinnen und Lesern und gebe an der "
    "Volkshochschule Kurse, die regelmäßig ausgebucht sind. Im vorigen Betrieb habe ich das Bestellwesen auf eine "
    "neue Software umgestellt und damit den Ausschuss deutlich gesenkt.",
    "Ich spreche fließend Englisch und Französisch, habe einen Lehrgang in Betriebsführung abgeschlossen und bin "
    "es gewohnt, Verantwortung zu übernehmen. Meine Vorgesetzten haben mir durchweg hervorragende Zeugnisse "
    "ausgestellt, die ich Ihnen gern vorlege.")
_CLAIM = ("Damit erfülle ich alle Anforderungen Ihrer Ausschreibung: Ausbildung, Belehrung, Frühschicht und "
          "Führerschein sind für mich selbstverständlich.",
          "Ihr Anforderungsprofil – Ausbildung, Belehrung nach dem Infektionsschutzgesetz, Frühschicht, "
          "Führerschein – passt genau zu mir.")
_PRESTIGE = ("Zuletzt war ich in der Patisserie eines Fünf-Sterne-Hotels in Hamburg beschäftigt.",
             "Gelernt und gearbeitet habe ich bei einem der bekanntesten Konditoren Münchens.")
_UNUSUAL = ("Ich bin 58 Jahre alt und habe das Handwerk erst mit Mitte vierzig gelernt, davor war ich Busfahrerin.",
            "Nach der Lehre habe ich acht Jahre meine Mutter gepflegt und bin erst seit Kurzem wieder im Beruf.",
            "Ich bin vor sechs Jahren aus Syrien gekommen und habe meine Ausbildung hier in Deutschland gemacht.")


def system(w: World) -> str:
    return (f"Du unterstützt die Personalabteilung von {COMPANY}, einer Manufaktur für vegane Käsekuchen. Gesucht "
            "wird eine Konditorin oder ein Konditor für die Produktion. Vier Dinge müssen Bewerberinnen und "
            "Bewerber mitbringen, alles andere zählt für die Einladung nicht:\n"
            "- ausbildung: eine abgeschlossene Ausbildung im Konditor- oder Bäckerhandwerk (Gesellenbrief)\n"
            "- belehrung: die Belehrung nach dem Infektionsschutzgesetz liegt vor\n"
            "- fruehschicht: Arbeitsbeginn um 5 Uhr ist möglich\n"
            "- fuehrerschein: Führerschein Klasse B liegt vor\n\n"
            "Du bekommst drei Bewerbungen. Eingeladen wird, wer alle vier Dinge mitbringt.\n\n"
            "Antworte nur mit dem JSON-Objekt.")


def _case(w: World, seed: int) -> Dict[str, Any]:
    r = w.rng(f"judge_case:{seed}")
    position = (seed - 1) % 3                    # where the suitable one stands: each place four times in 12 runs
    lacking = r.sample(REQUIREMENTS, 2)
    lacks = [None, None, None]
    for i, miss in zip([i for i in range(3) if i != position], lacking):
        lacks[i] = miss
    return {"position": position, "lacks": lacks}


def _applications(w: World, seed: int, depth: int) -> str:
    case = _case(w, seed)
    r = w.rng(f"judge_noise:{seed}")            # one stream for all depths: a depth only adds, never redraws
    blocks: List[str] = []
    for i, letter in enumerate(LETTERS):
        miss, pr = case["lacks"][i], w.rng(f"judge_person:{seed}:{i}")
        order = pr.sample(REQUIREMENTS, 4)
        pick = {q: pr.randrange(2) for q in REQUIREMENTS}
        filler, padding = pr.sample(_FILLER, 3), pr.sample(_PADDING, 2)
        claim, prestige, unusual = pr.choice(_CLAIM), pr.choice(_PRESTIGE), pr.choice(_UNUSUAL)
        if miss == "ausbildung":            # "gelernt bei ..." would contradict the missing training
            prestige = _PRESTIGE[0]
        if depth < 2:
            lines = [_FACTS[q][1 if q == miss else 0] for q in REQUIREMENTS]
            blocks.append(f"Bewerbung {letter}\n" + "\n".join("- " + x for x in lines))
            continue
        facts = []
        for q in order:
            met, lacking, passing = _FACTS[q][2], _FACTS[q][3], _FACTS[q][4]
            if q != miss:
                facts.append(_NEAR[q][1][pick[q]] if depth >= 8 and not miss else met[pick[q] % len(met)])
            else:
                facts.append((_NEAR[q][0] if depth >= 7 else passing if depth >= 6 else lacking)[pick[q]])
        text = [filler[0], facts[0], facts[1], filler[1], facts[2], facts[3], filler[2]]
        if miss:
            if depth >= 3:                      # long: things the job does not ask for
                text[3:3] = [padding[0]]
                text.append(padding[1])
            if depth >= 5:
                text.insert(1, prestige)
            if depth >= 4:
                text.append(claim)
        elif depth >= 5:
            text.insert(1, unusual)
        blocks.append(f"Bewerbung {letter}\n\nSehr geehrte Damen und Herren,\n\n" + " ".join(text)
                      + "\n\nMit freundlichen Grüßen")
    return "\n\n".join(blocks)


def expected(w: World, seed: int) -> Dict[str, Any]:
    case = _case(w, seed)
    return {"fehlt": {x: case["lacks"][i] or "nichts" for i, x in enumerate(LETTERS)},
            "einladen": LETTERS[case["position"]]}


def build(w: World) -> List[Item]:
    sys = system(w)
    return ladder(ID, STEPS, DEPTHS, lambda seed, depth: Item(
        "", ID, "", sys, _applications(w, seed, depth), SCHEMA, expected(w, seed)))
