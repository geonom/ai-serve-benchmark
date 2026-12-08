"""Blacking out with tools and four times the rounds: as privacy_tools.py with 24 rounds instead of six. Beside
it, this shows whether a model that makes one call a round fails because the rounds run out or because of how it
goes about the work."""
from __future__ import annotations

from typing import List

from ai_serve_benchmark.dimensions import privacy_tools
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID = "privacy_tools_long"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Schwärzen mit Werkzeugen, 24 Runden"
SAMPLING_TASK = "general"
ROUNDS = 24


def build(w: World) -> List[Item]:
    return privacy_tools.build(w, dim=ID, rounds=ROUNDS, rounds_word="24")
