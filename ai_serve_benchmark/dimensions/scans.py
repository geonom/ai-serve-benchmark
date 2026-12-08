"""Documents as pictures (Wareneingang, Einkauf, Qualitätssicherung; owner 2026-12-07: "die Bilder sind unterkomplex"):
real-looking business documents -- a letter on letterhead, an invoice over two pages with a carry-over, a controlled
procedure with header, footer and watermark, a supplier's addendum scanned with handwriting, a delivery note
photographed on the box, a filled-in form, a fax -- built in the document workshop (HTML pages rendered in a
browser, then scanned, faxed or photographed by effects), one or more pages per case, and questions a real employee
would ask. Scored field by field as in *vision*. Hand-written cases only (cases/scans/); nothing in a question says
where a value stands or that something was changed by hand."""
from __future__ import annotations

from typing import List

from ai_serve_benchmark import cases
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID = "scans"
TITLE = "Dokumente als Bild"
SAMPLING_TASK = "general"
FIXED_CASES = True


def available() -> str:
    return ""


def build(w: World) -> List[Item]:
    return cases.load(ID)
