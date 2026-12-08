"""Planning with a checker: the hand-written planning cases, and the model may have a plan checked against
conditions it names itself before it answers. The checker knows kinds of condition, not the case -- turning the
request into conditions stays the model's work; a condition it forgets or gets wrong is not checked."""
from __future__ import annotations

import dataclasses
from typing import List

from ai_serve_benchmark import cases, toolkit
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID, OF = "planning_tools", "planning"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Planen mit Prüfer"
SAMPLING_TASK = "reasoning"
TOOLS, MAKE = toolkit.PLAN_TOOLS, toolkit.PlanChecker
HOW = toolkit.HOW_WORK.format(tools="den Prüfer (pruefen)")


def build(w: World) -> List[Item]:
    out = []
    for it in cases.load(OF):
        work, form = toolkit.split_form(it.system)      # the answer's form only comes with the closing question
        out.append(dataclasses.replace(it, id=f"{ID}/{it.id.split('/', 1)[1]}", dimension=ID, tools=TOOLS,
                                       system=work + "\n\n" + HOW, answer_form=form, new_world=MAKE,
                                       max_rounds=toolkit.ROUNDS))
    return out
