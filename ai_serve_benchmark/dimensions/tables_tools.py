"""Tables with a calculator: the hand-written table cases, and the model may work out expressions with a
calculator before it answers. The calculator knows numbers, not the case -- setting up what to calculate stays the
model's work, so this shows what a tool does not solve."""
from __future__ import annotations

import dataclasses
from typing import List

from ai_serve_benchmark import cases, toolkit
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID, OF = "tables_tools", "tables"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Tabellen mit Rechner"
SAMPLING_TASK = "reasoning"
TOOLS, MAKE = toolkit.CALC_TOOLS, toolkit.Calculator
HOW = toolkit.HOW_WORK.format(tools="den Rechner (rechnen)")


def build(w: World) -> List[Item]:
    out = []
    for it in cases.load(OF):
        work, form = toolkit.split_form(it.system)      # the answer's form only comes with the closing question
        out.append(dataclasses.replace(it, id=f"{ID}/{it.id.split('/', 1)[1]}", dimension=ID, tools=TOOLS,
                                       system=work + "\n\n" + HOW, answer_form=form, new_world=MAKE,
                                       max_rounds=toolkit.ROUNDS))
    return out
