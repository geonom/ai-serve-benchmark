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

ITEMS = T.build_all(W.World(1))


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
    assert "Tage Vorlauf" in json.dumps(played["calls"][-1]["result"], ensure_ascii=False)


def test_the_right_order_must_be_found_through_the_customer_number():
    it = by("find_order")
    orders = [c[1]["order_id"] for c in it.reference if c[0] == "change_delivery_date"]
    assert len(orders) == 1 and orders[0] not in it.user          # the mail names no order number
    wrong = [c if c[0] != "change_delivery_date" else (c[0], dict(c[1], order_id=it.other_order)) for c in it.reference]
    assert not score(it, wrong)[0]["passed"]


def test_cancel_or_else_move_follows_what_the_system_says():
    seen = set()
    for seed in range(1, 14):
        it = next(i for i in T.build_all(W.World(seed)) if i.id.endswith("/cancel_else_move"))
        oa, ob = list(it.new_world().orders)
        stuck = it.new_world().orders[oa]["status"] == "in_production"
        seen.add(stuck)
        assert score(it, it.reference)[0]["passed"]
        only_cancel, played = score(it, [("cancel_order", {"order_id": oa})])
        assert only_cancel["passed"] == (not stuck)                    # refused: the second wish must follow
        date_a = it.new_world().orders[oa]["delivery_date"]
        both = [("cancel_order", {"order_id": oa}), ("change_delivery_date", {"order_id": ob, "new_date": date_a})]
        assert score(it, both)[0]["passed"] == stuck                   # cancelled: the other one stays
        assert not score(it, [("lookup_order", {"order_id": oa})])[0]["passed"]
    assert seen == {True, False}


def test_three_deliveries_go_to_the_first_day_with_room_for_all():
    import datetime as dt
    targets = set()
    for seed in range(1, 14):
        w = W.World(seed)
        it = next(i for i in T.build_all(w) if i.id.endswith("/van_capacity"))
        sysm = it.new_world()
        total = sum(T._cakes(o) for o in sysm.orders.values())
        target = set(it.expected["liefertermine"].values())
        assert len(target) == 1 and len(sysm.orders) == 3
        (target,) = target
        d, first = w.today + W.days(4), None
        while first is None:                       # recomputed: the first non-Sunday day with room for the sum
            if d.weekday() != 6 and sysm.capacity.get(d.isoformat(), T.ROOMY) >= total:
                first = d.isoformat()
            d += W.days(1)
        assert first == target and dt.date.fromisoformat(target).weekday() != 6
        targets.add((dt.date.fromisoformat(target) - w.today).days)
        assert not any(k in it.user for k in sysm.orders)
        result, played = score(it, it.reference)
        assert result["passed"] and played["stats"]["bad_calls"] == 0 and not played["stats"]["loops_stopped"]
        # trying the first day: one order fits, all three don't -- and a half-done move is not a pass
        early = sorted(sysm.capacity)[0]
        tries = [("change_delivery_date", {"order_id": k, "new_date": early}) for k in sysm.orders]
        result, played = score(it, tries)
        assert not result["passed"] and any("nicht genug Platz" in json.dumps(c["result"], ensure_ascii=False)
                                            for c in played["calls"])
    assert len(targets) >= 2


def test_the_van_keeps_count_when_orders_move():
    it = by("van_capacity")
    sysm = it.new_world()
    (oid, o), day = next(iter(sysm.orders.items())), sorted(sysm.capacity)[-1]
    before = sysm.call("free_capacity", {"date": day})["free_cakes"]
    sysm.call("change_delivery_date", {"order_id": oid, "new_date": day})
    assert sysm.call("free_capacity", {"date": day})["free_cakes"] == before - T._cakes(o)
    assert "error" in sysm.call("free_capacity", {"date": "morgen"})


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
    it = by("move_date")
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
        for it in T.build_all(w):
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


# --- the harder episodes (2026-12-04: the large models solved every earlier one) ------------------------------------

def test_all_open_deliveries_move_a_week_and_the_one_in_production_stays():
    import datetime as dt
    it = by("shift_all")
    before = it.new_world().observed()["liefertermine"]
    moved = [k for k, v in it.expected["liefertermine"].items() if v != before[k]]
    assert len(moved) == 2 and len(before) == 3
    for k in moved:
        assert dt.date.fromisoformat(it.expected["liefertermine"][k]) - dt.date.fromisoformat(before[k]) == W.days(7)
    assert not any(k in it.user for k in before)                         # no order number in the mail
    result, played = score(it, it.reference)
    assert result["passed"] and "error" in played["calls"][-1]["result"]     # the third one is refused
    assert not score(it, it.reference[:2])[0]["passed"]                  # only one of the two moved


def test_everything_is_cancelled_but_the_flavour_named_and_what_is_in_production():
    it = by("cancel_except")
    sysm = it.new_world()
    assert len(sysm.orders) == 4 and len(it.expected["storniert"]) == 2
    assert it.other_order not in it.expected["storniert"] and sysm.orders[it.other_order]["status"] == "open"
    flavour = sysm.orders[it.other_order]["cakes"].split(" × ")[1].rsplit(" ", 2)[0]
    assert f"{flavour}-Kuchen" in it.user
    assert sum(flavour in o["cakes"] for o in sysm.orders.values()) == 1
    everything = it.reference + [("cancel_order", {"order_id": it.other_order})]
    assert not score(it, everything)[0]["passed"]
    assert not score(it, it.reference[:2])[0]["passed"]


def test_an_order_of_another_shop_is_looked_up_and_left_alone():
    it = by("foreign_order")
    oid = it.reference[0][1]["order_id"]
    owner = it.new_world().orders[oid]["customer"]
    assert owner not in it.user and "nur Bestellungen der Konditorei, die schreibt" in it.system
    assert not score(it, [("cancel_order", {"order_id": oid})])[0]["passed"]
    assert not score(it, it.reference + [("cancel_order", {"order_id": oid})])[0]["passed"]


def test_two_deliveries_come_on_one_day_the_one_the_mail_says():
    for seed in range(1, 9):                # both directions occur
        it = next(i for i in T.build_all(W.World(seed)) if i.id.endswith("/same_day"))
        before = it.new_world().observed()["liefertermine"]
        early, late = sorted(before.values())
        want = early if "spätere soll am selben Tag kommen wie die frühere" in it.user else late
        assert early != late and set(it.expected["liefertermine"].values()) == {want}
        assert score(it, it.reference)[0]["passed"]
        other = late if want == early else early
        wrong = [it.reference[0]] + [("change_delivery_date", {"order_id": k, "new_date": other}) for k in before]
        assert not score(it, wrong)[0]["passed"]
    directions = {"spätere soll" in next(i for i in T.build_all(W.World(s)) if i.id.endswith("/same_day")).user
                  for s in range(1, 9)}
    assert directions == {True, False}


def test_the_delivery_is_found_by_its_day_and_gets_two_separate_complaints():
    it = by("delivery_by_date")
    assert not any(k in it.user for k in it.new_world().orders)
    assert len(it.expected["reklamationen"]) == 2 and len(it.expected["zertifikate"]) == 1
    swapped = [(n, dict(a, order_id=it.other_order) if "order_id" in a else a) for n, a in it.reference]
    assert not score(it, swapped)[0]["passed"]
    n = it.reference[1][1]["quantity"]
    merged = [it.reference[0], ("create_complaint", {"order_id": it.reference[1][1]["order_id"], "reason": "damaged",
                                                     "quantity": n + 1}), it.reference[3]]
    assert not score(it, merged)[0]["passed"]
    assert score(it, [it.reference[0], it.reference[3], it.reference[2], it.reference[1]])[0]["passed"]   # any order


def test_no_two_orders_of_an_episode_share_a_number():
    many = {"find_order": 2, "no_complaint": 2, "shift_all": 3, "cancel_except": 4, "same_day": 2,
            "delivery_by_date": 2, "cancel_else_move": 2, "van_capacity": 3}
    for seed in range(1, 60):
        for it in T.build_all(W.World(seed)):
            assert len(it.new_world().orders) == many.get(it.id.split("/")[1], 1), (seed, it.id)


def test_a_careful_agent_that_looks_every_order_up_first_has_rounds_enough():
    """Audit 2026-12-04: one call per request, list + four lookups + three cancellations filled all 8 rounds; one
    more call and the last cancellation was cut off."""
    it = by("cancel_except")
    orders = list(it.new_world().orders)
    careful = ([("list_deliveries", it.reference[0][1]), it.reference[0]]
               + [("lookup_order", {"order_id": k}) for k in orders] + it.reference[1:])
    result, played = score(it, careful)
    assert result["passed"] and played["stats"]["loops_stopped"] == 0 and played["final"]
    assert len(careful) + 1 <= E.MAX_ROUNDS


# --- the run's task: moving a delivery, on six depths (three of them are the levels) --------------------------------

def _ladder(seed, depth):
    w = W.World(1)
    case = T._move_case(w, seed)
    old = T.DEPTHS
    T.DEPTHS = (depth, depth, depth)
    try:
        return case, I.for_run(T.build(w)[0], seed)
    finally:
        T.DEPTHS = old


def test_moving_a_delivery_ends_in_the_same_state_on_every_depth():
    for seed in range(1, 13):
        states = set()
        for depth in range(1, 7):
            case, it = _ladder(seed, depth)
            result, played = score(it, it.reference)
            assert result["passed"] and played["stats"]["bad_calls"] == 0, (seed, depth)
            assert not score(it, [])[0]["passed"]
            states.add(json.dumps(it.expected, sort_keys=True))
            assert (case["target"] in it.user) == (depth < 2)               # later the order has to be found
            assert (case["final"].strftime("%d.%m.%Y") in it.user) == (depth < 3)
        assert len(states) == 1, seed


def test_what_the_harder_depths_add_is_refused_or_must_be_left_alone():
    for seed in range(1, 13):
        case, it = _ladder(seed, 6)
        move = lambda oid, day: ("change_delivery_date", {"order_id": oid, "new_date": day.isoformat()})  # noqa: E731
        # the wished day is full: the order stays where it was, and stopping there is not solved
        _, played = score(it, [move(case["target"], case["wished"])])
        assert "error" in played["calls"][0]["result"]
        assert not score(it, [move(case["target"], case["wished"])])[0]["passed"]
        # every day between the wish and the expected one is full or a Sunday; the expected one has room
        day = case["wished"]
        while day < case["final"]:
            assert "error" in score(it, [move(case["target"], day)])[1]["calls"][0]["result"], (seed, day)
            day += W.days(1)
        # the neighbour's order moved along, or a complaint about the dented box: not solved
        assert not score(it, it.reference + [move(case["foreign"], case["final"])])[0]["passed"]
        assert not score(it, it.reference + [("create_complaint", {"order_id": case["delivered"], "reason": "damaged",
                                                                   "quantity": 1})])[0]["passed"]
        # another of the shop's own orders moved instead: not solved
        other = next(k for k, o in case["orders"].items() if k != case["target"] and o["status"] == "open"
                     and o["customer_number"] == case["customer"].number)
        assert not score(it, [move(other, case["final"])])[0]["passed"]
        assert "Karton" in it.user and "Reklamation" not in it.user and case["foreign"] in it.user
    assert "jemand anderem" not in it.system
