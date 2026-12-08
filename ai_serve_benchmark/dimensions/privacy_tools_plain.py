"""Blacking out with tools as one would write them first: the same cases, the same two tool names and the same
six rounds as privacy_tools.py, but the tools take a string in its exact spelling only, and the search says how
often a string occurs, not where. Run beside the adapted tools, it shows what the tools themselves are worth for
the same model (owner, 2026-12-05: "Harness ähnlich wichtig wie das Modell")."""
from __future__ import annotations

from typing import List

from ai_serve_benchmark.dimensions import privacy_tools
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID = "privacy_tools_plain"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Schwärzen mit einfachen Werkzeugen"
SAMPLING_TASK = "general"


def build(w: World) -> List[Item]:
    return privacy_tools.build(w, plain=True, dim=ID)
