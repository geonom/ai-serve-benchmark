"""Tables with a calculator built to save time: one call takes a whole list of expressions, and an answer the
model gives in the required form is taken as it is (no further request). Beside tables_tools it shows how much of
a tool's cost in time comes from how the tool is built (owner, 2026-12-06: tools need not cost three to five times
the time when they are built to fit)."""
from __future__ import annotations

import dataclasses
from typing import List

from ai_serve_benchmark import cases, toolkit
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID, OF = "tables_tools_fast", "tables"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Tabellen mit Rechner, sparsam gebaut"
SAMPLING_TASK = "reasoning"
HOW = toolkit.HOW_FAST.format(tools="den Rechner (rechnen, mit beliebig vielen Ausdrücken auf einmal)", hand_in="")


def build(w: World) -> List[Item]:
    return [dataclasses.replace(it, id=f"{ID}/{it.id.split('/', 1)[1]}", dimension=ID, tools=toolkit.CALC_LIST_TOOLS,
                                system=it.system.rstrip() + "\n\n" + HOW, new_world=toolkit.Calculator,
                                max_rounds=toolkit.ROUNDS, answer_in_turn=True) for it in cases.load(OF)]
