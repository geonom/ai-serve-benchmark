"""Seeing (Wareneingang, Qualitätssicherung): a picture comes in -- a cake label, a delivery note, a sales chart, a
temperature log, the stamped hygiene certificate -- and the model reads values out of it. The pictures are drawn
here from the world's values (Pillow, the DejaVu fonts in assets/), so every expected value is known exactly.

Easy first: a slanted, compressed photo of a label; a table; a hand-corrected table; a chart without value labels;
one outlier in a log; a date under a stamp; which words are printed in bold. Harder (2026-12-04, the 12B model had
solved all nine): three labels of which one is past its date; a delivery note checked against the order; a
temperature curve read off the grid.

Needs Pillow (`pip install pillow`); without it the dimension is skipped. Models that take no pictures are noted as
such, not scored 0."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import CERTIFICATES, COMPANY, DIAMETERS, FLAVOURS, World, days

ID = "vision"
TITLE = "Bilder lesen"
SAMPLING_TASK = "general"      # which of the maker's recommended sampling sets applies (sampling.py)
ASSETS = Path(__file__).resolve().parent.parent / "assets"
INK, PAPER, BLUE, RED = (25, 25, 25), (252, 251, 247), (30, 60, 170), (190, 40, 40)


def available() -> str:
    """"" when the pictures can be drawn, else why not."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        return "Pillow is not installed (pip install pillow)"
    return ""


def _font(size: int, bold: bool = False):
    from PIL import ImageFont
    return ImageFont.truetype(str(ASSETS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def _page(w: int, h: int):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), PAPER)
    return im, ImageDraw.Draw(im)


def _png(im) -> Tuple[str, bytes]:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return "image/png", buf.getvalue()


def _photo(im, rng, angle: float) -> Tuple[str, bytes]:
    """As a phone photo: slightly turned, on a darker table, with specks, JPEG-compressed."""
    from PIL import Image, ImageDraw
    turned = im.rotate(angle, expand=True, resample=Image.BICUBIC, fillcolor=(96, 92, 88))
    d = ImageDraw.Draw(turned)
    for _ in range(140):
        x, y = rng.randrange(turned.width), rng.randrange(turned.height)
        d.point((x, y), fill=(rng.randrange(90, 200),) * 3)
    buf = io.BytesIO()
    turned.save(buf, "JPEG", quality=55)
    return "image/jpeg", buf.getvalue()


def _table(d, x: int, y: int, widths: List[int], rows: List[List[str]], size: int = 22, row_h: int = 40) -> int:
    f, fb = _font(size), _font(size, bold=True)
    total = sum(widths)
    for i, row in enumerate(rows):
        cx = x
        for wd, cell in zip(widths, row):
            d.text((cx + 8, y + 8), cell, fill=INK, font=fb if i == 0 else f)
            cx += wd
        d.line((x, y + row_h, x + total, y + row_h), fill=INK, width=2 if i == 0 else 1)
        y += row_h
    return y


def system(w: World) -> str:
    return (f"Du arbeitest im Wareneingang und in der Qualitätssicherung von {COMPANY}, einer Manufaktur für vegane "
            f"Käsekuchen. {w.today_line()}\n\nLies die gefragten Angaben aus dem Bild. Daten als YYYY-MM-DD, "
            f"Kuchensorten als eine von: {', '.join(FLAVOURS)}. Antworte nur mit dem JSON-Objekt.")


def _obj(**props: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


SORT = {"type": "string", "enum": list(FLAVOURS)}
INT, STR, DATE = {"type": "integer"}, {"type": "string"}, {"type": "string", "description": "YYYY-MM-DD"}
ROWS = {"type": "array", "items": _obj(sorte=SORT, stueck=INT)}


def build(w: World) -> List[Item]:
    if available():
        return []
    sys, items = system(w), []

    def add(name: str, title: str, question: str, image: Tuple[str, bytes], schema, expected) -> None:
        items.append(Item(f"{ID}/{name}", ID, title, sys, question, schema, expected, images=[image]))

    def label(key: str, flavour: str = None, best_before=None):
        r = w.rng(key)
        f, cm = flavour or r.choice(list(FLAVOURS)), r.choice(DIAMETERS)
        batch = f"L{r.randrange(1000, 10000)}-{r.choice('ABCDEF')}"
        mhd = best_before or w.today + days(r.randrange(5, 10))
        im, d = _page(760, 420)
        d.rectangle((14, 14, 746, 406), outline=INK, width=3)
        d.text((40, 36), COMPANY, fill=INK, font=_font(30, bold=True))
        d.text((40, 96), f"Veganer Käsekuchen {FLAVOURS[f]}", fill=INK, font=_font(27, bold=True))   # fits
        d.text((40, 170), f"Durchmesser: {cm} cm", fill=INK, font=_font(26))
        d.text((40, 220), f"Charge: {batch}", fill=INK, font=_font(26))
        d.text((40, 270), f"Mindestens haltbar bis: {w.date_long(mhd)}", fill=INK, font=_font(26))
        d.text((40, 340), "Gekühlt lagern bei 2–7 °C", fill=INK, font=_font(20))
        return im, f, cm, batch, mhd, r

    # 2 -- the same kind of label as a slanted, compressed photo
    im, f, cm, batch, mhd, r = label("vis_label_photo")
    add("label_photo", "Ein Etikett als schiefes Handyfoto",
        "Welche Charge, welches Mindesthaltbarkeitsdatum und welcher Durchmesser stehen auf dem Etikett?",
        _photo(im.resize((570, 315)), r, r.choice((-7.0, 6.0, 9.0))),
        _obj(charge=STR, mhd=DATE, durchmesser_cm=INT),
        {"charge": batch, "mhd": mhd.isoformat(), "durchmesser_cm": cm})

    def note(key: str, corrected: bool):
        r = w.rng(key)
        c = w.customer(key)
        flav = r.sample(list(FLAVOURS), 4)
        qty = [r.randrange(3, 19) for _ in flav]
        number, date = f"LS-{r.randrange(10000, 100000)}", w.day(-r.randrange(0, 3))      # never a Sunday
        im, d = _page(900, 520)
        d.text((40, 30), f"LIEFERSCHEIN {number}", fill=INK, font=_font(30, bold=True))
        d.text((40, 80), f"{COMPANY} Manufaktur  →  {c.name}, {c.city}", fill=INK, font=_font(22))
        d.text((40, 115), f"Lieferdatum: {w.date_long(date)}", fill=INK, font=_font(22))
        rows = [["Sorte", "Durchmesser", "Stück"]] + [[FLAVOURS[x], f"{r.choice(DIAMETERS)} cm", str(q)]
                                                        for x, q in zip(flav, qty)]
        end = _table(d, 40, 170, [380, 220, 160], rows)
        final = list(qty)
        if corrected:           # one quantity struck through, the real one written beside it in blue
            i = r.randrange(len(flav))
            final[i] = qty[i] - r.choice((1, 2))
            y = 170 + 40 * (i + 1) + 22
            d.line((644, y, 700, y - 6), fill=BLUE, width=4)
            d.text((716, y - 26), str(final[i]), fill=BLUE, font=_font(30, bold=True))
            d.text((40, end + 28), "Bei Annahme geprüft – Abweichung notiert.", fill=BLUE, font=_font(22))
        return im, r, number, date, flav, final

    # 3 -- a table
    im, r, number, date, flav, qty = note("vis_note", corrected=False)
    add("delivery_note", "Eine Tabelle: der Lieferschein",
        "Welche Lieferscheinnummer und welches Lieferdatum hat der Lieferschein, und wie viele Stück jeder Sorte "
        "sind aufgeführt?", _png(im), _obj(lieferschein=STR, lieferdatum=DATE, positionen=ROWS),
        {"lieferschein": number, "lieferdatum": date.isoformat(),
         "positionen": [{"sorte": x, "stueck": q} for x, q in zip(flav, qty)]})

    # 4 -- a hand-corrected quantity on a photographed note
    im, r, number, date, flav, qty = note("vis_note_fix", corrected=True)
    add("note_corrected", "Ein Lieferschein mit handschriftlicher Korrektur",
        "Auf dem Lieferschein wurde bei der Annahme eine Stückzahl von Hand korrigiert. Wie viele Stück jeder Sorte "
        "wurden demnach tatsächlich geliefert?", _photo(im, r, r.choice((-3.0, 2.5))), _obj(positionen=ROWS),
        {"positionen": [{"sorte": x, "stueck": q} for x, q in zip(flav, qty)]})

    def chart(key: str, labels: bool):
        r = w.rng(key)
        flav = list(FLAVOURS)
        vals = r.sample(range(20, 100, 10), len(flav)) if not labels else r.sample(range(23, 97), len(flav))
        im, d = _page(900, 560)
        d.text((40, 24), "Verkaufte Kuchen je Sorte – letzte Woche", fill=INK, font=_font(26, bold=True))
        x0, y0, h = 90, 470, 360
        for g in range(0, 101, 10):
            y = y0 - g * h // 100
            d.line((x0, y, 860, y), fill=(205, 205, 205) if g else INK, width=1 if g else 2)
            d.text((40, y - 11), str(g), fill=INK, font=_font(18))
        for i, (f, v) in enumerate(zip(flav, vals)):
            x = x0 + 30 + i * 152
            top = y0 - v * h // 100
            d.rectangle((x, top, x + 96, y0), fill=(86, 130, 180), outline=INK)
            if labels:
                d.text((x + 28, top - 30), str(v), fill=INK, font=_font(22, bold=True))
            name = FLAVOURS[f]
            for k, part in enumerate(name.split("-")):         # two lines, centred: long names don't touch
                part = part + ("-" if k == 0 and "-" in name else "")
                wd = d.textlength(part, font=_font(17))
                d.text((x + 48 - wd / 2, y0 + 10 + 22 * k), part, fill=INK, font=_font(17))
        return im, r, dict(zip(flav, vals))

    # 6 -- a chart without labels: read the bars off the grid (they end on grid lines)
    im, r, vals = chart("vis_chart_grid", labels=False)
    low, asked = min(vals, key=vals.get), r.choice(list(FLAVOURS))
    add("chart_grid", "Ein Balkendiagramm ohne Zahlen: am Raster ablesen",
        f"Die Balken enden genau auf Rasterlinien. Wie viele Stück {FLAVOURS[asked]} wurden verkauft, und welche "
        f"Sorte wurde am wenigsten verkauft?", _png(im), _obj(stueck=INT, am_wenigsten=SORT),
        {"stueck": vals[asked], "am_wenigsten": low})

    # 7 -- a temperature log with exactly one reading above the limit
    r = w.rng("vis_temp")
    times = [f"{hh:02d}:00" for hh in range(6, 20, 2)]
    temps = [round(r.uniform(3.2, 6.4), 1) for _ in times]
    bad = r.randrange(1, len(times) - 1)
    temps[bad] = round(r.uniform(7.6, 9.4), 1)
    im, d = _page(620, 520)
    d.text((40, 26), "Temperaturprotokoll Kühlraum 2", fill=INK, font=_font(26, bold=True))
    d.text((40, 70), f"{w.date_long(w.today - days(1))} · Grenzwert 7,0 °C", fill=INK, font=_font(20))
    _table(d, 40, 120, [240, 240], [["Uhrzeit", "Temperatur"]] + [[t, f"{str(v).replace('.', ',')} °C"]
                                                                  for t, v in zip(times, temps)])
    add("temperature_log", "Ein Ausreißer im Temperaturprotokoll",
        "Zu welcher Uhrzeit lag die Temperatur über dem Grenzwert, und wie hoch war sie?", _png(im),
        _obj(uhrzeit={"type": "string", "description": "HH:MM"}, temperatur_c={"type": "number"}),
        {"uhrzeit": times[bad], "temperatur_c": temps[bad]})

    # 8 -- the certificate with a stamp across it
    r = w.rng("vis_cert")
    valid, number = w.today + days(r.randrange(60, 300)), f"DE-{r.randrange(10000, 100000)}"
    im, d = _page(820, 520)
    d.text((40, 30), CERTIFICATES["hygiene"], fill=INK, font=_font(24, bold=True))
    d.text((40, 90), "Amt für Verbraucherschutz und Lebensmittelüberwachung", fill=INK, font=_font(20))
    d.text((40, 160), f"Betrieb: {COMPANY} Manufaktur", fill=INK, font=_font(24))
    d.text((40, 210), f"Betriebsnummer: {number}", fill=INK, font=_font(24))
    d.text((40, 260), "Ergebnis: ohne Beanstandung", fill=INK, font=_font(24))
    d.text((40, 310), f"Gültig bis: {w.date_long(valid)}", fill=INK, font=_font(24))
    d.ellipse((250, 262, 480, 492), outline=RED, width=5)       # the stamp's ring runs through the date
    d.ellipse((266, 278, 464, 476), outline=RED, width=2)
    d.text((292, 372), "GEPRÜFT", fill=RED, font=_font(30, bold=True))
    d.text((312, 420), "Amtssiegel", fill=RED, font=_font(20))
    add("certificate_stamp", "Ein Datum unter einem Stempel",
        "Bis wann ist die Bescheinigung gültig, und wie lautet die Betriebsnummer?", _photo(im, r, -2.0),
        _obj(gueltig_bis=DATE, betriebsnummer=STR), {"gueltig_bis": valid.isoformat(), "betriebsnummer": number})

    # 9 -- which ingredients are printed in bold (how labels mark allergens)
    r = w.rng("vis_bold")
    plain = ["Wasser", "Kokosöl", "Rohrzucker", "Zitronensaft", "Speisestärke", "Vanille", "Salz"]
    bold = ["Cashewkerne", "Haferflocken"] + r.sample(["Haselnüsse", "Mandeln", "Sojalecithin"], r.choice((1, 2)))
    words = [(x, False) for x in r.sample(plain, len(plain))]
    for b in bold:
        words.insert(r.randrange(len(words) + 1), (b, True))
    im, d = _page(900, 300)
    d.text((40, 28), "Zutaten:", fill=INK, font=_font(26, bold=True))
    x, y = 40, 84
    for i, (word, is_bold) in enumerate(words):
        f = _font(24, bold=is_bold)
        text = word + (", " if i < len(words) - 1 else ".")
        wd = int(d.textlength(text, font=f))
        if x + wd > 860:
            x, y = 40, y + 44
        d.text((x, y), text, fill=INK, font=f)
        x += wd
    add("bold_ingredients", "Welche Zutaten sind fett gedruckt?",
        "Auf dem Etikett sind die Allergene fett gedruckt. Welche Zutaten sind fett gedruckt? Nenne sie so, wie sie "
        "dastehen.", _png(im), _obj(fett={"type": "array", "items": STR}), {"fett": bold})
    # --- harder: reading is not enough, the values must be compared ------------------------------------------------

    # three labels on one photo; one is past its date today
    r = w.rng("vis_three")
    flav = r.sample(list(FLAVOURS), 3)
    old = r.randrange(3)
    made = [label(f"vis_three_{i}", f, w.today - days(r.randrange(1, 4)) if i == old
                  else w.today + days(r.randrange(2, 9))) for i, f in enumerate(flav)]
    while len({m[3] for m in made}) < 3:                       # three different batch numbers
        made = [label(f"vis_three_{i}_{r.randrange(10 ** 6)}", m[1], m[4]) for i, m in enumerate(made)]
    sheet, _ = _page(640, 1040)
    for i, m in enumerate(made):
        sheet.paste(m[0].resize((600, 332)), (20, 14 + i * 342))
    add("expired_label", "Drei Etiketten, eines ist abgelaufen",
        "Auf dem Foto sind drei Etiketten. Bei einem ist das Mindesthaltbarkeitsdatum heute schon überschritten. "
        "Welche Charge ist das, und welche Sorte?", _photo(sheet, r, r.choice((-2.0, 1.5))),
        _obj(charge=STR, sorte=SORT), {"charge": made[old][3], "sorte": made[old][1]})

    # the delivery note against the order: one flavour came short
    im, r, number, date, flav, qty = note("vis_note_check", corrected=False)
    short = r.randrange(len(flav))
    missing = r.choice((1, 2, 3))
    ordered = [(f, q + (missing if i == short else 0)) for i, (f, q) in enumerate(zip(flav, qty))]
    r.shuffle(ordered)
    add("note_vs_order", "Den Lieferschein mit der Bestellung vergleichen",
        "Bestellt waren: " + ", ".join(f"{q} × {FLAVOURS[f]}" for f, q in ordered) + ". Vergleiche mit dem "
        "Lieferschein: Von welcher Sorte wurde zu wenig geliefert, und wie viele Stück fehlen?", _png(im),
        _obj(sorte=SORT, fehlend=INT), {"sorte": flav[short], "fehlend": missing})

    # a temperature curve without numbers at the points: count the readings above the limit, find the highest
    r = w.rng("vis_curve")
    hours = list(range(6, 20, 2))
    temps = [r.choice((3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0)) for _ in hours]
    over = r.sample(range(len(hours)), r.choice((2, 3)))
    for i, v in zip(over, r.sample((8.0, 8.5, 9.0, 9.5), len(over))):       # different values: one highest
        temps[i] = v
    im, d = _page(900, 560)
    d.text((40, 22), f"Temperatur Kühlraum 2 – {w.date_long(w.today - days(1))}", fill=INK, font=_font(26, bold=True))
    x0, y0, h, step = 100, 480, 400, 110
    for g in range(0, 11):
        y = y0 - g * h // 10
        d.line((x0, y, 860, y), fill=(205, 205, 205) if g else INK, width=1 if g else 2)
        d.text((48, y - 11), f"{g} °C", fill=INK, font=_font(17))
    limit_y = y0 - 7 * h // 10
    for x in range(x0, 860, 22):                                # the limit: a dashed red line
        d.line((x, limit_y, x + 12, limit_y), fill=RED, width=3)
    d.text((640, limit_y - 28), "Grenzwert 7,0 °C", fill=RED, font=_font(18, bold=True))
    pts = [(x0 + 50 + i * step, y0 - int(v * h / 10)) for i, v in enumerate(temps)]
    d.line(pts, fill=BLUE, width=3)
    for (x, y), hh in zip(pts, hours):
        d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=BLUE)
        d.line((x, y0, x, y0 + 6), fill=INK, width=2)
        d.text((x - 26, y0 + 12), f"{hh:02d}:00", fill=INK, font=_font(17))
    top = max(range(len(hours)), key=lambda i: temps[i])
    add("temperature_curve", "Eine Temperaturkurve am Raster ablesen",
        "Die Kurve zeigt die Messwerte im Kühlraum, die rote Linie den Grenzwert. Wie viele Messwerte liegen über "
        "dem Grenzwert, um welche Uhrzeit war es am wärmsten, und wie viel Grad waren es da?", _png(im),
        _obj(ueber_grenzwert=INT, uhrzeit={"type": "string", "description": "HH:MM"},
             temperatur_c={"type": "number"}),
        {"ueber_grenzwert": len(over), "uhrzeit": f"{hours[top]:02d}:00", "temperatur_c": temps[top]})
    return items
