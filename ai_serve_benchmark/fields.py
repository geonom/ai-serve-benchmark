"""What every field of an answer means, and an invented value for it.

Why: a server uses the JSON schema of `response_format` only to restrict what can be generated; llama.cpp does not
show it to the model. So the prompt itself says, for every field, in a few words what is expected (owner,
2026-12-04). The same table gives the example answer of the prompt style "examples" -- invented values no task
expects, so that an example value found in a real answer can be counted as copied.

Two prompt styles (runner `style`):
- "describe": the list of fields with type, allowed values and explanation;
- "examples": the same list plus one example answer with invented values."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

STYLES = ("describe", "examples")
DATE, TIME = "2031-02-17", "07:45"

# dimension -> field path ("positionen.[].stueck") -> (what is expected, an invented value)
FIELDS: Dict[str, Dict[str, Tuple[str, Any]]] = {
    "triage": {
        "abteilung": ("die Abteilung, die nach den Regeln zuständig ist", "einkauf"),
        "absender": ("wer die Mail an uns geschickt hat", "lieferant"),
        "allergen_bezug": ("true nur, wenn Regel 1 zutrifft", False),
        "bestellnummer": ("die Bestellnummer nach Regel 4, sonst null", "KW-90417"),
    },
    "judging": {
        "fehlt": ("je Bewerbung, was ihr von den vier Dingen fehlt", None),
        "fehlt.A": ("was Bewerbung A fehlt, nichts, wenn alles da ist", "belehrung"),
        "fehlt.B": ("was Bewerbung B fehlt, nichts, wenn alles da ist", "nichts"),
        "fehlt.C": ("was Bewerbung C fehlt, nichts, wenn alles da ist", "fruehschicht"),
        "einladen": ("die Bewerbung, die eingeladen wird", "B"),
    },
    "matching": {
        "rechenweg": ("deine Prüfung in Stichworten, bevor du das Ergebnis nennst (wird nicht bewertet)",
                      "Zeile 1 stimmt; Zeile 2: 3 × 12,50 € = 37,50 €; …"),
        "falsche_menge": ("bestellte Artikel, von denen die Rechnung mehr berechnet, als wir bestellt und "
                          "erhalten haben", None),
        "falsche_menge.[]": ("ein Artikel", "mohn"),
        "falscher_preis": ("bestellte Artikel, die die Rechnung teurer berechnet als unsere Bestellung", None),
        "falscher_preis.[]": ("ein Artikel", "kakao"),
        "nicht_bestellt": ("Artikel der Rechnung, die wir nicht bestellt haben", None),
        "nicht_bestellt.[]": ("ein Artikel", "datteln"),
        "zahlbetrag_eur": ("was wir für diese Rechnung bezahlen, netto in Euro", 373.5),
    },
    "planning": {
        "ueberlegung": ("deine Überlegung in Stichworten, bevor du den Plan nennst (wird nicht bewertet)",
                        "Montag: KW-90417 (12) + …"),
        "plan": ("je Bestellung des Blatts ein Eintrag", None),
        "plan.[].bestellung": ("die Bestellnummer", "KW-90417"),
        "plan.[].tag": ("der Liefertag dieser Bestellung", "mittwoch"),
    },
    "privacy": {
        "schwaerzen": ("alle Textstellen, die geschwärzt werden", None),
        "schwaerzen.[]": ("eine Textstelle, wörtlich aus dem Text", "Beispielstraße 7"),
    },
    "extraction": {
        "kundennummer": ("die Kundennummer, sonst null", "K-9041"),
        "liefertermin": ("der gewünschte Liefertag als YYYY-MM-DD, sonst null", DATE),
        "positionen": ("je Kuchensorte und Größe ein Eintrag", None),
        "positionen.[].sorte": ("die Kuchensorte", "klassik"),
        "positionen.[].durchmesser_cm": ("der Durchmesser in Zentimetern", 16),
        "positionen.[].stueck": ("die Anzahl Kuchen dieser Position", 37),
        "positionen.[].verpackung": ("die gewünschte Verpackung, null, wenn keine genannt ist", "einzelkarton"),
        "aufschrift": ("der gewünschte Text auf dem Kuchen, wörtlich, sonst null", "Alles Gute, Oma Hedwig"),
        "rechnungsnummer": ("die Nummer der Rechnung, wie sie dasteht", "R-90417"),
        "netto_eur": ("der Nettobetrag der Rechnung in Euro", 1234.56),
        "steuer_eur": ("die Umsatzsteuer in Euro", 86.42),
        "brutto_eur": ("der Bruttobetrag (Zahlbetrag) in Euro", 1320.98),
        "faellig_am": ("der Tag, an dem die Zahlung fällig ist, als YYYY-MM-DD", DATE),
        "iban": ("die IBAN des Lieferanten ohne Leerzeichen", "DE00123456789012345678"),
    },
    "documents": {
        "gekuehlt_tage": ("Haltbarkeit gekühlt in Tagen, null, wenn es nicht im Dokument steht", 37),
        "tage": ("die gefragte Zahl an Tagen, null, wenn sie nicht im Dokument steht", 37),
        "allergene": ("alle Allergene, die das Dokument für diese Sorte nennt", None),
        "allergene.[]": ("ein Allergen", "lupine"),
        "kcal_pro_100g": ("Kilokalorien je 100 g, null, wenn es nicht im Dokument steht", 373),
        "tiefgekuehlt_tage": ("Haltbarkeit tiefgekühlt in Tagen, null, wenn es nicht im Dokument steht", 37),
        "mango_maracuja_nennt_haselnuss": ("true, wenn die Enthält-Zeile dieser Sorte Haselnüsse nennt", True),
        "zitrone_mohn_nennt_gluten": ("true, wenn die Enthält-Zeile dieser Sorte Gluten nennt", False),
        "lieferkosten_eur": ("die Lieferkosten der ersten Bestellung in Euro", 3.75),
        "lieferkosten_grosse_bestellung_eur": ("die Lieferkosten der größeren Bestellung in Euro", 3.75),
        "gueltig_bis": ("der letzte Tag der Gültigkeit als YYYY-MM-DD", DATE),
        "am_tag_gueltig": ("true, wenn die Bescheinigung am genannten Tag noch gültig ist", False),
        "kontrolleur": ("der Name der kontrollierenden Person, null, wenn er nicht im Dokument steht",
                        "Dr. Wilma Beispiel"),
        "boxen": ("die Zahl der nötigen Boxen", 37),
        "pfand_eur": ("das Pfand für alle Boxen zusammen in Euro", 373.0),
        "temperatur_c": ("die Temperatur in Grad Celsius, null, wenn sie nicht im Dokument steht", 37),
        "minuten": ("die Dauer in Minuten, null, wenn sie nicht im Dokument steht", 37),
        "mitarbeitende": ("die Zahl der Mitarbeitenden, null, wenn sie nicht im Dokument steht", 37),
    },
    "tables": {
        "rechenweg": ("dein Rechenweg in Stichworten, bevor du die Zahlen nennst (wird nicht bewertet)",
                      "12 + 9 + 16 = 37; 37 × 0,4 kg = 14,8 kg; …"),
        "kuchen_gesamt": ("alle Kuchen der Woche zusammen", 137),
        "cashew_bedarf_kg": ("die Cashewkerne für diese Kuchen in Kilogramm", 37.25),
        "saecke": ("die Zahl der Säcke, die bestellt werden", 37),
        "kosten_eur": ("was die Bestellung insgesamt kostet, in Euro", 373.5),
        "cashew_kg": ("die Menge Cashewkerne in Kilogramm", 3.73),
        "kokosoel_kg": ("die Menge Kokosöl in Kilogramm", 3.73),
        "summe_sorte": ("die Wochensumme der gefragten Sorte", 373),
        "staerkster_tag": ("der Wochentag mit den meisten Kuchen insgesamt", "Montag"),
        "stueck_am_tag": ("die Zahl aller Kuchen an diesem Tag", 373),
        "stueckpreis_eur": ("der Preis je Stück in Euro", 3.73),
        "netto_eur": ("der Nettobetrag der ganzen Bestellung in Euro", 373.37),
        "liefertag": ("der Tag der Lieferung als YYYY-MM-DD", DATE),
        "letzter_tag": ("der letzte Tag der Haltbarkeit als YYYY-MM-DD", DATE),
        "bedarf_kg": ("der Bedarf in Kilogramm", 373.3),
        "reicht": ("true, wenn der Bestand für den Bedarf reicht", True),
        "fehlmenge_kg": ("die fehlende Menge in Kilogramm, 0, wenn nichts fehlt", 373.3),
        "kisten_20cm": ("die Kisten für die Kuchen mit 20 cm", 37),
        "kisten_26cm": ("die Kisten für die Kuchen mit 26 cm", 37),
        "kisten_gesamt": ("alle Kisten zusammen", 73),
        "ofengaenge": ("die Zahl der Ofengänge", 37),
        "minuten": ("die Dauer in Minuten vom Start des ersten bis zum Ende des letzten Ofengangs", 373),
        "nordkap_eur": ("die Gesamtkosten bei Nordkap Nuts in Euro", 3733.0),
        "elbe_eur": ("die Gesamtkosten bei Cashew-Kontor Elbe in Euro", 3737.0),
        "guenstiger": ("der günstigere der beiden Lieferanten", "elbe"),
    },
    "vision": {
        "lieferschein": ("die Nummer des Lieferscheins, wie sie dasteht", "LS-90417"),
        "lieferdatum": ("das Lieferdatum als YYYY-MM-DD", DATE),
        "charge": ("die Chargennummer, wie sie auf dem Etikett steht", "L9041-Z"),
        "mhd": ("das Mindesthaltbarkeitsdatum als YYYY-MM-DD", DATE),
        "durchmesser_cm": ("der Durchmesser in Zentimetern", 37),
        "positionen": ("je Sorte des Lieferscheins ein Eintrag", None),
        "positionen.[].sorte": ("die Kuchensorte", "klassik"),
        "positionen.[].stueck": ("die Stückzahl dieser Sorte", 37),
        "stueck": ("die gefragte Stückzahl", 37),
        "am_wenigsten": ("die Sorte mit den wenigsten verkauften Stück", "klassik"),
        "gueltig_bis": ("der letzte Tag der Gültigkeit als YYYY-MM-DD", DATE),
        "betriebsnummer": ("die Betriebsnummer, wie sie dasteht", "DE-90417"),
        "fett": ("alle fett gedruckten Zutaten", None),
        "fett.[]": ("eine Zutat, so geschrieben wie im Bild", "Beispielzutat"),
        "sorte": ("die gefragte Kuchensorte", "klassik"),
        "fehlend": ("wie viele Stück fehlen", 37),
        "ueber_grenzwert": ("die Zahl der Messwerte über dem Grenzwert", 37),
        "uhrzeit": ("die Uhrzeit als HH:MM", TIME),
        "temperatur_c": ("die Temperatur in Grad Celsius", 37.5),
        "position": ("die Nummer der Position (Spalte Pos.)", 37),
        "richtig_eur": ("der richtige Gesamtbetrag dieser Zeile in Euro", 373.37),
        "zuwachs": ("der Zuwachs in Stück", 37),
    },
}


def _children(schema: Dict[str, Any], path: str):
    """(path, sub-schema) of the fields directly below a schema: an object's properties, a list's items."""
    if isinstance(schema.get("properties"), dict):
        for name, sub in schema["properties"].items():
            yield (f"{path}.{name}" if path else name), sub
    elif isinstance(schema.get("items"), dict):
        yield f"{path}.[]", schema["items"]


def missing(dimension: str, schema: Dict[str, Any]) -> List[str]:
    """Field paths of a schema the table does not explain."""
    table, out = FIELDS.get(dimension, {}), []

    def walk(node: Dict[str, Any], path: str) -> None:
        for sub_path, sub in _children(node, path):
            if "properties" not in sub and sub_path not in table:       # a list of objects needs no line of its own
                out.append(sub_path)
            if "properties" in sub and not sub_path.endswith(".[]") and sub_path not in table:
                out.append(sub_path)
            walk(sub, sub_path)
    walk(schema, "")
    return out


def _kind(schema: Dict[str, Any]) -> str:
    types = schema.get("type")
    types = types if isinstance(types, list) else [types]
    words = {"string": "Text", "integer": "ganze Zahl", "number": "Zahl", "boolean": "true oder false",
             "array": "Liste", "object": "Objekt"}
    main = [words.get(t, str(t)) for t in types if t != "null"]
    text = " oder ".join(main)
    if schema.get("enum"):
        text = "einer von: " + ", ".join(str(v) for v in schema["enum"] if v is not None)
    return text + (" oder null" if "null" in types else "")


def describe(dimension: str, schema: Dict[str, Any]) -> str:
    """The fields of an answer as a list a person could read too."""
    table, lines = FIELDS.get(dimension, {}), []

    def walk(node: Dict[str, Any], path: str, depth: int) -> None:
        for sub_path, sub in _children(node, path):
            if sub_path.endswith(".[]"):
                if "properties" in sub:
                    walk(sub, sub_path, depth)
                elif sub_path in table:
                    lines.append(f"{'  ' * depth}- jeder Eintrag ({_kind(sub)}): {table[sub_path][0]}")
                continue
            what = table.get(sub_path, ("", None))[0]
            lines.append(f"{'  ' * depth}- {sub_path.rsplit('.', 1)[-1]} ({_kind(sub)})" + (f": {what}" if what else ""))
            walk(sub, sub_path, depth + 1)
    walk(schema, "", 0)
    return "\n".join(lines)


def example(dimension: str, schema: Dict[str, Any]) -> Any:
    """An answer with the table's invented values, in the schema's shape."""
    table = FIELDS.get(dimension, {})

    def build(node: Dict[str, Any], path: str) -> Any:
        if isinstance(node.get("properties"), dict):
            return {name: build(sub, f"{path}.{name}" if path else name) for name, sub in node["properties"].items()}
        if isinstance(node.get("items"), dict):
            return [build(node["items"], f"{path}.[]")]
        return table.get(path, ("", None))[1]
    return build(schema, "")


def prompt_part(dimension: str, schema: Dict[str, Any], style: str = "describe") -> str:
    """What is appended to the system prompt: the fields, and in style "examples" an example answer."""
    text = "Die Antwort ist ein JSON-Objekt mit genau diesen Feldern:\n" + describe(dimension, schema)
    if style == "examples":
        text += ("\n\nBeispiel für eine Antwort (die Werte sind erfunden):\n"
                 + json.dumps(example(dimension, schema), ensure_ascii=False))
    return text


def copied(dimension: str, schema: Dict[str, Any], answer: Any, expected: Any) -> List[str]:
    """Fields of an answer that hold the example's invented value although something else was expected.
    Only values that cannot match by chance are counted: no true/false, no value from a list of allowed ones."""
    out: List[str] = []
    shown = example(dimension, schema)

    def walk(node: Dict[str, Any], path: str, got: Any, want: Any, ex: Any) -> None:
        if isinstance(node.get("properties"), dict):
            for name, sub in node["properties"].items():
                walk(sub, f"{path}.{name}" if path else name, got.get(name) if isinstance(got, dict) else None,
                     want.get(name) if isinstance(want, dict) else None, ex.get(name) if isinstance(ex, dict) else None)
        elif isinstance(node.get("items"), dict):
            wants = want if isinstance(want, list) else []
            for element in got if isinstance(got, list) else []:
                if "properties" in node["items"]:
                    for name, sub in node["items"]["properties"].items():
                        value = element.get(name) if isinstance(element, dict) else None
                        if _counts(sub, value, ex[0].get(name)) and not any(
                                isinstance(x, dict) and x.get(name) == value for x in wants):
                            out.append(f"{path}.[].{name}")
                elif _counts(node["items"], element, ex[0]) and element not in wants:
                    out.append(f"{path}.[]")
        elif _counts(node, got, ex) and got != want:
            out.append(path)
    walk(schema, "", answer, expected, shown)
    return sorted(set(out))


def _counts(schema: Dict[str, Any], got: Any, ex: Any) -> bool:
    if ex is None or isinstance(ex, bool) or schema.get("enum") or isinstance(got, bool):
        return False
    if isinstance(ex, str):
        return isinstance(got, str) and got.strip().casefold() == ex.casefold()
    return isinstance(got, (int, float)) and abs(got - ex) < 1e-9


def check_table() -> Optional[str]:
    for dim, table in FIELDS.items():
        for path, (what, _) in table.items():
            if not what:
                return f"{dim}.{path} has no explanation"
    return None
