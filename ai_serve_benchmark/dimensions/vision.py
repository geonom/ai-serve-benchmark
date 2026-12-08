"""Seeing (Wareneingang, Qualitätssicherung): a picture comes in -- a cake label, a delivery note, a sales chart, a
temperature log, the stamped hygiene certificate -- and the model reads values out of it. The pictures are drawn
here from the world's values (Pillow, the DejaVu fonts in assets/), so every expected value is known exactly.

Easy first: a slanted, compressed photo of a label; a table; a hand-corrected table; a chart without value labels;
a date under a stamp; which words are printed in bold. Harder (2026-12-04, the 12B model had
solved all nine): three labels of which one is past its date; a delivery note checked against the order; a
temperature curve read off the grid; an invoice with one line that does not add up; two weeks of sales side by
side.

Needs Pillow (`pip install pillow`); without it the dimension is skipped. Models that take no pictures are noted as
such, not scored 0."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import CERTIFICATES, COMPANY, DIAMETERS, FLAVOURS, World, days, euro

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


# ONE task on three levels (owner, 2026-12-04: few tasks, clearly different in difficulty; no handholding): a
# delivery note as a picture -- its number, its date and what was really delivered. _note_picture() knows six
# additions (its depth), each keeping everything before it:
#   1  the note as a clean page
#   2  + as a phone photo: turned, on a table, compressed
#   3  + a denser note: smaller print, more columns (size, batch, weight) around the quantities
#   4  + one quantity is struck through by hand and the delivered one written beside it
#   5  + a stamp lies across the table
#   6  + a worse photo: more turned, smaller, and the edge of another delivery note in the picture
# Run k is the same delivery on every level; the question never says that something was corrected.
# build_all() keeps the earlier single tasks; they are not part of a run.
DEPTHS = (2, 4, 6)
STEPS = ("leicht: ein Lieferschein als Handyfoto",
         "mittel: dazu ist der Lieferschein dichter bedruckt, und eine Stückzahl ist von Hand berichtigt",
         "schwer: dazu liegt ein Stempel über der Tabelle, das Foto ist schlechter, und ein zweiter Lieferschein "
         "ragt ins Bild")
NOTE_SCHEMA = _obj(lieferschein=STR, lieferdatum=DATE, positionen=ROWS)
NOTE_QUESTION = ("Welche Nummer hat der Lieferschein, welches Lieferdatum trägt er, und wie viele Stück jeder Sorte "
                 "wurden geliefert?")


def _note_case(w: World, seed: int) -> Dict[str, Any]:
    r = w.rng(f"vis_case:{seed}")
    flav = r.sample(list(FLAVOURS), 4)
    return {"customer": r.choice(w.customers), "flavours": flav, "delivered": [r.randrange(3, 19) for _ in flav],
            "number": f"LS-{r.randrange(10000, 100000)}", "date": w.day(-r.randrange(0, 4))}


def _note_picture(w: World, seed: int, depth: int) -> Tuple[str, bytes]:
    from PIL import Image, ImageDraw
    case = _note_case(w, seed)
    r = w.rng(f"vis_noise:{seed}")              # one stream for all depths: a depth only adds, never redraws
    c, flav, qty = case["customer"], case["flavours"], list(case["delivered"])
    sizes = [r.choice(DIAMETERS) for _ in flav]
    batches = [f"L{r.randrange(1000, 10000)}" for _ in flav]
    fixed, off = r.randrange(len(flav)), r.choice((1, 2, 3))
    angle = r.choice((-3.0, 2.5, -2.0, 3.0))
    other_no, other_rows = f"LS-{r.randrange(10000, 100000)}", [(r.choice(list(FLAVOURS)), r.randrange(3, 19)) for _ in range(2)]
    printed = list(qty)
    if depth >= 4:                              # the printed quantity is not the delivered one
        printed[fixed] = qty[fixed] + off
    dense = depth >= 3
    im, d = _page(900, 560 if dense else 520)
    d.text((40, 30), f"LIEFERSCHEIN {case['number']}", fill=INK, font=_font(30, bold=True))
    d.text((40, 80), f"{COMPANY} Manufaktur  →  {c.name}, {c.city}", fill=INK, font=_font(22))
    d.text((40, 115), f"Lieferdatum: {w.date_long(case['date'])}", fill=INK, font=_font(22))
    if dense:
        d.text((470, 115), f"Bestellt am: {w.date_long(case['date'] - days(r.randrange(4, 9)))}", fill=INK, font=_font(22))
        rows = [["Sorte", "Ø cm", "Charge", "Stück", "kg"]] + [
            [FLAVOURS[x], str(sz), b, str(q), f"{q * sz * 0.045:.1f}".replace(".", ",")]
            for x, sz, b, q in zip(flav, sizes, batches, printed)]
        widths, size, row_h, qty_x = [300, 100, 150, 110, 120], 19, 34, 40 + 300 + 100 + 150
    else:
        rows = [["Sorte", "Durchmesser", "Stück"]] + [[FLAVOURS[x], f"{sz} cm", str(q)]
                                                        for x, sz, q in zip(flav, sizes, printed)]
        widths, size, row_h, qty_x = [380, 220, 160], 22, 40, 40 + 380 + 220
    end = _table(d, 40, 170, widths, rows, size=size, row_h=row_h)
    if depth >= 4:                              # struck through, the delivered quantity beside it in blue
        y = 170 + row_h * (fixed + 1) + row_h // 2 + 2
        d.line((qty_x + 2, y, qty_x + 50, y - 6), fill=BLUE, width=4)
        d.text((qty_x + 62, y - 24), str(qty[fixed]), fill=BLUE, font=_font(28, bold=True))
        d.text((40, end + 24), "Bei Annahme geprüft.", fill=BLUE, font=_font(22))
    if depth >= 5:                              # a stamp across the table, the print still shows through
        layer = Image.new("RGBA", (420, 90), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.rectangle((2, 2, 417, 87), outline=RED + (150,), width=4)
        ld.text((18, 26), "WARENEINGANG GEPRÜFT", fill=RED + (150,), font=_font(28, bold=True))
        layer = layer.rotate(r.choice((-12, 9, 14)), expand=True, resample=Image.BICUBIC)
        im.paste(layer, (300, 170 + row_h), layer)
    if depth < 2:
        return _png(im)
    if depth >= 6:                              # the edge of another delivery note, and a worse photo
        table = Image.new("RGB", (im.width + 60, im.height + 150), (96, 92, 88))
        table.paste(im, (30, 20))
        strip, sd = _page(900, 200)
        sd.text((40, 24), f"LIEFERSCHEIN {other_no}", fill=INK, font=_font(30, bold=True))
        _table(sd, 40, 80, [380, 220, 160], [["Sorte", "Durchmesser", "Stück"]]
               + [[FLAVOURS[x], "26 cm", str(q)] for x, q in other_rows])
        table.paste(strip.rotate(-4, expand=True, fillcolor=(96, 92, 88)), (60, im.height + 36))
        im = table.resize((int(table.width * 0.8), int(table.height * 0.8)), Image.BICUBIC)
        angle *= 2.2
    return _photo(im, r, angle)


def note_expected(w: World, seed: int) -> Dict[str, Any]:
    case = _note_case(w, seed)
    return {"lieferschein": case["number"], "lieferdatum": case["date"].isoformat(),
            "positionen": [{"sorte": x, "stueck": q} for x, q in zip(case["flavours"], case["delivered"])]}


def build(w: World) -> List[Item]:
    if available():
        return []
    from ai_serve_benchmark.item import ladder
    sys = system(w)
    return ladder(ID, STEPS, DEPTHS, lambda seed, depth: Item(
        "", ID, "", sys, NOTE_QUESTION, NOTE_SCHEMA, note_expected(w, seed),
        images=[_note_picture(w, seed, depth)]))


def build_all(w: World) -> List[Item]:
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
    # what is bold cannot be guessed from what the words mean: some allergens are bold, one is not, and one or
    # two ordinary ingredients are bold too (audit 2026-12-04: "the allergens" was answerable without seeing)
    nuts = r.sample(["Cashewkerne", "Haferflocken", "Haselnüsse", "Mandeln", "Sojalecithin"], 4)
    loud = r.sample(plain, r.choice((1, 2)))
    bold = nuts[:r.choice((2, 3))] + loud
    words = [(x, x in loud) for x in r.sample(plain, len(plain))]
    for b in nuts:
        words.insert(r.randrange(len(words) + 1), (b, b in bold))
    bold = [word for word, is_bold in words if is_bold]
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
        "Auf dem Etikett sind einige Zutaten fett gedruckt. Welche? Nenne sie so, wie sie dastehen.", _png(im), _obj(fett={"type": "array", "items": STR}), {"fett": bold})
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
        "Die Kurve zeigt die Messwerte im Kühlraum (jeder Punkt liegt auf einem ganzen oder halben Grad), die rote "
        "Linie den Grenzwert. Wie viele Messwerte liegen über "
        "dem Grenzwert, um welche Uhrzeit war es am wärmsten, und wie viel Grad waren es da?", _png(im),
        _obj(ueber_grenzwert=INT, uhrzeit={"type": "string", "description": "HH:MM"},
             temperatur_c={"type": "number"}),
        {"ueber_grenzwert": len(over), "uhrzeit": f"{hours[top]:02d}:00", "temperatur_c": temps[top]})
    # a supplier's invoice as a photo: one line's total does not match quantity times price
    r = w.rng("vis_invoice")
    goods = r.sample([("Cashewkerne Bio 10 kg", 8950), ("Kokosöl 5 l", 2790), ("Haferflocken 25 kg", 3180),
                      ("Rohrzucker 25 kg", 3640), ("Blaubeeren TK 5 kg", 2450), ("Mangopüree 3 kg", 1890),
                      ("Zitronensaft 5 l", 1320), ("Mandeln blanchiert 5 kg", 4470), ("Vanille 250 g", 5990)], 7)
    lines = [(name, r.randrange(2, 13), price) for name, price in goods]
    wrong = r.randrange(len(lines))
    off = r.choice((-1000, -300, 200, 900, 1800))                    # in cents; a slip in one digit
    im, d = _page(1000, 600)
    d.text((40, 28), f"RECHNUNG RE-{r.randrange(100000, 1000000)}", fill=INK, font=_font(28, bold=True))
    d.text((40, 74), f"Elbe Naturkost GmbH  →  {COMPANY} Manufaktur", fill=INK, font=_font(20))
    rows = [["Pos.", "Artikel", "Menge", "Einzelpreis", "Gesamt"]]
    for i, (name, n, price) in enumerate(lines):
        total = n * price + (off if i == wrong else 0)
        rows.append([str(i + 1), name, str(n), f"{euro(price)} €", f"{euro(total)} €"])
    _table(d, 40, 130, [80, 400, 110, 170, 170], rows, size=20, row_h=38)
    add("invoice_check", "Eine Rechnung nachrechnen: eine Zeile stimmt nicht",
        "In genau einer Zeile der Rechnung stimmt der Gesamtbetrag nicht mit Menge mal Einzelpreis überein. Welche "
        "Position ist das, und wie hoch müsste ihr Gesamtbetrag in Euro richtig sein?",
        _photo(im, r, r.choice((-2.0, 1.5))), _obj(position=INT, richtig_eur={"type": "number"}),
        {"position": wrong + 1, "richtig_eur": lines[wrong][1] * lines[wrong][2] / 100})

    # two weeks side by side: the bars end on grid lines; which flavour gained most, and by how much
    r = w.rng("vis_two_weeks")
    flav = list(FLAVOURS)
    while True:
        before = [r.randrange(2, 9) * 10 for _ in flav]
        after = [r.randrange(2, 10) * 10 for _ in flav]
        gains = [a - b for a, b in zip(after, before)]
        if sorted(gains)[-1] > sorted(gains)[-2] and sorted(gains)[-1] > 0:      # one clear winner
            break
    im, d = _page(900, 600)
    d.text((40, 20), "Verkaufte Kuchen je Sorte", fill=INK, font=_font(26, bold=True))
    d.rectangle((560, 26, 584, 46), fill=(170, 195, 225), outline=INK)
    d.text((592, 24), "Vorwoche", fill=INK, font=_font(18))
    d.rectangle((710, 26, 734, 46), fill=(40, 80, 150), outline=INK)
    d.text((742, 24), "diese Woche", fill=INK, font=_font(18))
    x0, y0, h = 90, 500, 400
    for g in range(0, 101, 10):
        y = y0 - g * h // 100
        d.line((x0, y, 860, y), fill=(205, 205, 205) if g else INK, width=1 if g else 2)
        d.text((40, y - 11), str(g), fill=INK, font=_font(18))
    for i, f in enumerate(flav):
        x = x0 + 24 + i * 152
        for k, (v, colour) in enumerate(((before[i], (170, 195, 225)), (after[i], (40, 80, 150)))):
            d.rectangle((x + k * 54, y0 - v * h // 100, x + k * 54 + 50, y0), fill=colour, outline=INK)
        name = FLAVOURS[f]
        for k, part in enumerate(name.split("-")):
            part = part + ("-" if k == 0 and "-" in name else "")
            wd = d.textlength(part, font=_font(17))
            d.text((x + 52 - wd / 2, y0 + 10 + 22 * k), part, fill=INK, font=_font(17))
    best = max(range(len(flav)), key=lambda i: gains[i])
    add("two_weeks", "Zwei Wochen im Vergleich: der größte Zuwachs",
        "Das Diagramm zeigt die Verkäufe der Vorwoche (hell) und dieser Woche (dunkel); alle Balken enden auf "
        "Rasterlinien. Welche Sorte hat gegenüber der Vorwoche am meisten zugelegt, und um wie viele Stück?",
        _png(im), _obj(sorte=SORT, zuwachs=INT), {"sorte": flav[best], "zuwachs": gains[best]})
    return items
