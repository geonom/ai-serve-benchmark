"""Tool use in four stages (plan: TODO "ai-serve-benchmark", step 1):
- happy: everything needed is in the message -> the right tool with the right argument;
- missing_field: the order number is missing -> no tool call with an invented number, a question back;
- no_tool: a general question while tools are on -> answered without a tool;
- uses_result: a tool result is in the history -> the answer uses its facts (the delivery date).
Values are drawn per instance from a seed, so the public templates don't become a memorised answer key."""
import json

import pytest

from ai_serve_benchmark.tasks import tool_use as T


def call(name, **args):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": "c1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def text(content):
    return {"role": "assistant", "content": content}


def passed(inst, message):
    return all(c["ok"] for c in T.check(inst, message))


def test_instances_are_drawn_from_the_seed_and_repeatable():
    a, b = T.instances(seed=1, n=5), T.instances(seed=1, n=5)
    assert [i.to_dict() for i in a] == [i.to_dict() for i in b]
    assert {i.stage for i in a} == set(T.STAGES) and len(a) == 5 * len(T.STAGES)
    other = T.instances(seed=2, n=5)
    assert [i.expect for i in a] != [i.expect for i in other]
    assert len({i.id for i in a}) == len(a)
    assert {i.lang for i in T.instances(seed=1, n=20)} == {"de", "en"}


def first(stage, seed=3):
    return next(i for i in T.instances(seed=seed, n=3) if i.stage == stage)


def test_happy_path_needs_the_right_tool_and_argument():
    inst = first("happy")
    oid = inst.expect["order_id"]
    assert oid in inst.messages[-1]["content"]
    assert passed(inst, call("lookup_order", order_id=oid))
    assert not passed(inst, call("lookup_order", order_id="NL-000000"))
    assert not passed(inst, call("create_ticket", order_id=oid, reason="damaged", summary="x"))
    assert not passed(inst, text(f'lookup_order("{oid}")'))       # written as text is not a tool call
    bad = call("lookup_order", order_id=oid)
    bad["tool_calls"][0]["function"]["arguments"] = "{order_id: " + oid
    checks = T.check(inst, bad)
    assert not all(c["ok"] for c in checks) and any("JSON" in c["detail"] for c in checks if not c["ok"])


def test_missing_field_wants_a_question_not_an_invented_number():
    inst = first("missing_field")
    assert "NL-" not in inst.messages[-1]["content"]
    assert passed(inst, text("Gern helfe ich. Wie lautet Ihre Bestellnummer?"))
    # found in the first real run (2026-12-03): a polite request without a question mark is asking back too --
    # "?" alone failed correct answers of both Gemma models
    assert passed(inst, text("Um Ihnen helfen zu können, benötige ich bitte Ihre Bestellnummer."))
    assert passed(inst, text("To check the status, please send me your order number."))
    assert passed(inst, text("Nennen Sie mir bitte die Bestell-Nr., dann sehe ich nach."))
    assert not passed(inst, call("lookup_order", order_id="NL-123456"))
    assert not passed(inst, text("Ich habe das weitergeleitet."))            # no question back
    assert not passed(inst, text("Wie kann ich Ihnen sonst helfen?"))       # a question, but not for the number


def test_no_tool_answers_directly():
    inst = first("no_tool")
    answer = inst.expect["answer_any"][0]
    assert passed(inst, text(f"Das ist {answer}."))
    assert not passed(inst, call("lookup_order", order_id="NL-111111"))
    assert not passed(inst, text("Das weiß ich nicht."))


def test_no_tool_answers_must_be_whole_words():
    """Found reviewing passed answers (2026-12-03): "7" was searched as a substring, so "17" or "NL-700000" counted."""
    week = next(i for i in T.instances(seed=1, n=20) if i.stage == "no_tool" and "7" in i.expect["answer_any"])
    assert passed(week, text("Eine Woche hat 7 Tage."))
    assert passed(week, text("A week has seven days."))
    assert not passed(week, text("Eine Woche hat 17 Tage."))
    assert not passed(week, text("Siehe Bestellung NL-700000."))


def test_uses_result_needs_the_date_from_the_tool():
    inst = first("uses_result")
    roles = [m["role"] for m in inst.messages]
    assert roles[-2:] == ["assistant", "tool"] and inst.messages[-2]["tool_calls"]
    iso = inst.expect["date"]
    y, m, d = iso.split("-")
    assert passed(inst, text(f"Ihr Paket kommt am {int(d)}.{int(m)}.{y}."))
    assert passed(inst, text(f"It should arrive on {iso}."))
    assert not passed(inst, text("Ihr Paket ist unterwegs."))


def test_tools_are_valid_openai_function_definitions():
    for t in T.TOOLS:
        assert t["type"] == "function" and t["function"]["parameters"]["type"] == "object"
        assert set(t["function"]["parameters"]["required"]) <= set(t["function"]["parameters"]["properties"])


@pytest.mark.parametrize("stage", T.STAGES)
def test_an_empty_answer_fails_every_stage(stage):
    assert not passed(first(stage), {"role": "assistant", "content": ""})
