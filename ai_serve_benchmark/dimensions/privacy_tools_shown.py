"""Blacking out with tools that show the result: as privacy_tools.py, but `ersetzen` answers with the text as it
stands now beside the number of places blacked out. Run beside privacy_tools it shows whether a model that works
one call at a time, or searches again after every replacement, was missing that view."""
from __future__ import annotations

from typing import List

from ai_serve_benchmark.dimensions import privacy_tools
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID = "privacy_tools_shown"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Schwärzen mit Werkzeugen, die den Stand zeigen"
SAMPLING_TASK = "general"


def build(w: World) -> List[Item]:
    return privacy_tools.build(w, dim=ID, shown=True)
