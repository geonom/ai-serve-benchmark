"""Planning with a checker: the hand-written planning cases, and the model may have a plan checked against
conditions it names itself before it answers. The checker knows kinds of condition, not the case -- turning the
request into conditions stays the model's work; a condition it forgets or gets wrong is not checked."""
from __future__ import annotations

import dataclasses
from typing import List

from ai_serve_benchmark import cases, lang, toolkit
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID, OF = "planning_tools", "planning"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Planen mit Prüfer"
SAMPLING_TASK = "reasoning"
TOOLS, MAKE = toolkit.PLAN_TOOLS, toolkit.PlanChecker
HOW = toolkit.HOW_WORK.format(tools="den Prüfer (pruefen)")
HOW_EN = toolkit.HOW_WORK_EN.format(tools="the checker (check)")


def how() -> str:
    return lang.pick(HOW, HOW_EN)


def build(w: World) -> List[Item]:
    out, tools, told = [], toolkit.plan_tools(), how()
    for it in cases.load(OF):
        work, form = toolkit.split_form(it.system)      # the answer's form only comes with the closing question
        out.append(dataclasses.replace(it, id=f"{ID}/{it.id.split('/', 1)[1]}", dimension=ID, tools=tools,
                                       system=work + "\n\n" + told, answer_form=form, new_world=MAKE,
                                       max_rounds=toolkit.ROUNDS))
    return out
