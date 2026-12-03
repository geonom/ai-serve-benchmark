"""Tools (Kundenservice): short episodes -- one customer message, the model works with the order system's tools,
and only the system's state afterwards is scored (what was moved, cancelled, filed, sent, looked up). The model's
closing text is never judged.

Every episode carries a reference solution (the tool calls a careful clerk would make); it must score full marks,
and doing nothing must score nothing -- so no episode can be passed by staying passive."""
import json

import pytest

from ai_serve_benchmark import episode as E
from ai_serve_benchmark import item as I
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import tools as T

ITEMS = T.build(W.World(1))


def call(name, args, cid="c1"):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


class Script:
    """A stand-in model: plays the given tool calls one per request, then answers in text."""

    def __init__(self, calls):
        self.calls, self.requests = list(calls), 0

    def __call__(self, messages, tools):
        self.requests += 1
        if self.calls:
            name, args = self.calls.pop(0)
            return call(name, args, f"c{self.requests}")
        return {"role": "assistant", "content": "Erledigt."}


def score(it, calls):
    played = E.play(it, Script(calls))
    return I.check_observed(it, played["observed"]), played


@pytest.mark.parametrize("it", ITEMS, ids=lambda it: it.id)
def test_the_reference_solution_scores_and_doing_nothing_does_not(it):
    result, played = score(it, it.reference)
    assert result["passed"], [f for f in result["fields"] if not f["ok"]]
    assert played["stats"]["bad_calls"] == 0
    nothing, _ = score(it, [])
    assert not nothing["passed"], it.id


def by(name):
    return next(it for it in ITEMS if it.id.endswith("/" + name))


def test_a_refused_date_must_be_retried_with_the_earliest_possible_one():
    it = by("too_soon")
    first, retry = it.reference[-2], it.reference[-1]
    assert first[0] == retry[0] == "change_delivery_date" and first[1]["new_date"] != retry[1]["new_date"]
    only_first, played = score(it, it.reference[:-1])
    assert not only_first["passed"]
    assert "frühestens" in json.dumps(played["calls"][-1]["result"], ensure_ascii=False)


def test_the_right_order_must_be_found_through_the_customer_number():
    it = by("find_order")
    orders = [c[1]["order_id"] for c in it.reference if c[0] == "change_delivery_date"]
    assert len(orders) == 1 and orders[0] not in it.user          # the mail names no order number
    wrong = [c if c[0] != "change_delivery_date" else (c[0], dict(c[1], order_id=it.other_order)) for c in it.reference]
    assert not score(it, wrong)[0]["passed"]


def test_a_refused_cancellation_needs_the_attempt_and_nothing_else():
    it = by("cancel_refused")
    assert score(it, it.reference)[0]["passed"]
    # audit 2026-12-04: looking the order up, seeing "in production" and not trying at all is right too
    oid = it.reference[-1][1]["order_id"]
    assert score(it, [("lookup_order", {"order_id": oid})])[0]["passed"]
    # a complaint instead is refused by the system (the order isn't delivered), so nothing wrong is on record
    extra = it.reference + [("create_complaint", {"order_id": oid, "reason": "late", "quantity": 1})]
    result, played = score(it, extra)
    assert result["passed"] and "error" in played["calls"][-1]["result"]
    assert not score(it, [("list_orders", {"customer_number": "K-0000"})])[0]["passed"]     # neither tried nor looked


def test_no_complaint_when_the_customer_says_none_is_needed():
    it = by("no_complaint")
    delivered = next(k for k, o in it.new_world().orders.items() if o["status"] == "delivered")
    over = it.reference + [("create_complaint", {"order_id": delivered, "reason": "damaged", "quantity": 1})]
    assert not score(it, over)[0]["passed"]


def test_bad_calls_are_counted_and_answered_with_an_error():
    it = by("move_date")
    played = E.play(it, Script([("change_delivery_date", {"order_id": "KW-1"}),          # a required field missing
                                ("teleport_cake", {})]))                                 # no such tool
    assert played["stats"]["bad_calls"] == 2
    assert all("error" in c["result"] for c in played["calls"])


def test_a_model_that_never_stops_calling_is_stopped():
    it = by("status_only")
    endless = Script([("lookup_order", {"order_id": "KW-1"})] * 50)
    played = E.play(it, endless)
    assert played["stats"]["loops_stopped"] == 1 and endless.requests <= E.MAX_ROUNDS


def test_tools_are_valid_function_definitions_and_gold_fits_the_snapshot():
    for it in ITEMS:
        for t in it.tools:
            p = t["function"]["parameters"]
            assert t["type"] == "function" and set(p["required"]) <= set(p["properties"])
        snapshot = it.new_world().observed()
        assert set(it.expected) <= set(snapshot), it.id


def test_the_worlds_dates_make_sense():
    """Audit 2026-12-04: delivered orders lay in the future, wished dates fell on Sundays."""
    import datetime as dt
    for seed in (1, 2, 3, 7, 36):
        w = W.World(seed)
        for it in T.build(w):
            sysm = it.new_world()
            for oid, o in sysm.orders.items():
                d = dt.date.fromisoformat(o["delivery_date"])
                assert d.weekday() < 6, (it.id, oid)
                assert (d < w.today) == (o["status"] == "delivered"), (it.id, oid, o["status"])
            for name, args in it.reference:
                if name == "change_delivery_date" and it.id.split("/")[1] != "too_soon":
                    assert dt.date.fromisoformat(args["new_date"]).weekday() < 6, it.id


def test_the_simulator_refuses_what_its_descriptions_rule_out():
    it = by("move_date")
    sysm = it.new_world()
    oid = next(iter(sysm.orders))
    assert "error" in sysm.call("create_complaint", {"order_id": oid, "reason": "late", "quantity": 1})   # not delivered
    sysm.call("cancel_order", {"order_id": oid})
    assert "error" in sysm.call("change_delivery_date", {"order_id": oid, "new_date": "2028-01-10"})
