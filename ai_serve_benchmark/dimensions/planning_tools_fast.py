"""Planning with a checker built to save time: the conditions are set once, a check takes only the plan, and the
last checked plan can be handed in without writing it again; an answer given in the required form is taken as it
is. Beside planning_tools it shows how much of a tool's cost in time comes from how the tool is built. The checker
still knows kinds of condition only, never the case."""
from __future__ import annotations

import dataclasses
from typing import List

from ai_serve_benchmark import cases, toolkit
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID, OF = "planning_tools_fast", "planning"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Planen mit Prüfer, sparsam gebaut"
SAMPLING_TASK = "reasoning"
HOW = toolkit.HOW_FAST.format(tools="den Prüfer (bedingungen_festlegen, pruefen, abgeben)",
                              hand_in=" oder gib den zuletzt geprüften Plan mit abgeben ab")


def build(w: World) -> List[Item]:
    return [dataclasses.replace(it, id=f"{ID}/{it.id.split('/', 1)[1]}", dimension=ID, tools=toolkit.PLAN_SET_TOOLS,
                                system=it.system.rstrip() + "\n\n" + HOW, new_world=toolkit.PlanBook,
                                max_rounds=toolkit.ROUNDS, answer_in_turn=True) for it in cases.load(OF)]
