"""Planning with a checker built to save time: the conditions are set once, a check takes only the plan, and the
last checked plan can be handed in without writing it again; an answer given in the required form is taken as it
is. Beside planning_tools it shows how much of a tool's cost in time comes from how the tool is built. The checker
still knows kinds of condition only, never the case."""
from __future__ import annotations

import dataclasses
from typing import Dict, List

from ai_serve_benchmark import cases, lang, toolkit
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID, OF = "planning_tools_fast", "planning"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Planen mit Prüfer, sparsam gebaut"
SAMPLING_TASK = "reasoning"
HOW = toolkit.HOW_FAST.format(tools="den Prüfer (bedingungen_festlegen, pruefen, abgeben)",
                              hand_in=" oder gib den zuletzt geprüften Plan mit abgeben ab")
HOW_EN = toolkit.HOW_FAST_EN.format(tools="the checker (set_conditions, check, hand_in)",
                                    hand_in=" or hand in the plan checked last with hand_in")


def how() -> str:
    return lang.pick(HOW, HOW_EN)


def _answer_names(case_id: str) -> Dict[str, str]:
    """An English case's answer names, German -> English (its part `names` turned round), so that a plan handed
    in with abgeben/hand_in fits the case's schema. A German run: none (the German names)."""
    if lang.LANG != "en":
        return {}
    path = cases.lang_root() / OF / (case_id.split("/", 1)[1] + ".case")
    names = cases.parse(path.read_text(encoding="utf-8"), path.name).get("names") or {}
    return {german: english for english, german in names.items()}


def build(w: World) -> List[Item]:
    tools, told = toolkit.plan_set_tools(), how()
    return [dataclasses.replace(it, id=f"{ID}/{it.id.split('/', 1)[1]}", dimension=ID, tools=tools,
                                system=it.system.rstrip() + "\n\n" + told,
                                new_world=(lambda n=_answer_names(it.id): toolkit.PlanBook(n)) if lang.LANG == "en"
                                else toolkit.PlanBook,
                                max_rounds=toolkit.ROUNDS, answer_in_turn=True) for it in cases.load(OF)]
