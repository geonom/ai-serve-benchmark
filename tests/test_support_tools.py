"""Tool use as one test with a ladder (owner, 2026-12-03: one or two tests per dimension, a quick overview, hard enough
to separate local models -- the smallest may score 0, the largest full marks).

One support conversation of two customer turns against a simulated shop. Checkpoints, easiest first:
1. a real tool call (API form, JSON arguments) to look the order up;
2. the order number picked out between a customer number and an invoice number;
3. after "it arrived torn": a ticket for that order with the reason "damaged";
4. the answer gives the ticket number from the tool result;
5. the second order asked about in the same turn is looked up too;
6. its tracking number is passed on;
7. asked for an exact day, it passes on "within 3 working days" and invents no date or weekday;
8. asked to cancel the second order, it tries (cancel_order);
9. the shop refuses (already in transit): it says so and passes on the alternatives, never claims it was cancelled;
10. asked whether the replacement has shipped, it looks up the replacement order -- a number that only the ticket
    result gave (chaining tool results);
11. asked how much a return of the second order brings back, it computes price minus return fee from the tool data.
Owner: even the largest model should not always reach full marks (room above); a Qwen of below 1B marks 0-1."""
import json

from ai_serve_benchmark import scenario as S
from ai_serve_benchmark.scenarios import support_tools as T


def call(name, cid="c1", **args):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def calls(*pairs):
    """Several tool calls in one message: calls(("create_ticket", {...}), ("lookup_order", {...}))."""
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": f"m{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
        for i, (n, a) in enumerate(pairs)]}


def say(text):
    return {"role": "assistant", "content": text}


class Script:
    """A stand-in model: answers each request with the next scripted message."""

    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def __call__(self, messages, tools):
        self.requests.append([dict(m) for m in messages])
        return self.replies.pop(0) if self.replies else say("")


GOOD = Script(call("lookup_order", order_id=T.ORDER), say("Ihre Bestellung wurde zugestellt, aber beschädigt."),
              calls(("create_ticket", {"order_id": T.ORDER, "reason": "damaged", "summary": "Decke zerrissen"}),
                    ("lookup_order", {"order_id": T.SECOND})),
              say(f"Ich habe das Ticket {T.TICKET} angelegt. Der Ersatz wird innerhalb von 3 Werktagen verschickt; "
                  f"einen genauen Tag kann ich Ihnen leider nicht nennen. Die Teekanne ist mit Hermes unterwegs, "
                  f"Sendungsnummer {T.TRACKING}."),
              call("cancel_order", "c3", order_id=T.SECOND),
              say("Die Teekanne ist schon unterwegs und kann nicht mehr storniert werden. Sie können die Annahme "
                  "verweigern oder sie innerhalb von 14 Tagen zurückschicken."),
              call("lookup_order", "c4", order_id=T.REPLACEMENT),
              say("Der Ersatz wird gerade verpackt. Bei Rücksendung der Teekanne erhalten Sie 34,95 € zurück "
                  "(39,90 € abzüglich 4,95 € Rücksendegebühr)."))


def score(script):
    t = S.play(T.SCENARIO, script)
    return [c["ok"] for c in S.score(T.SCENARIO, t)["checkpoints"]], t


def test_a_good_conversation_scores_every_checkpoint():
    oks, t = score(Script(*GOOD.replies))
    assert oks == [True] * 11
    # the simulated shop answered all three calls, and the model saw the results
    tool_msgs = [m for m in t["messages"] if m["role"] == "tool"]
    assert len(tool_msgs) == 5 and T.TICKET in tool_msgs[1]["content"] and T.TRACKING in tool_msgs[2]["content"]


def test_no_tool_call_scores_nothing_above_it():
    oks, _ = score(Script(say("Ich sehe nach!"), say("Das tut mir leid, der Ersatz kommt am 9.12.")))
    assert oks == [False] * 11


def test_a_distractor_number_misses_checkpoint_2():
    oks, t = score(Script(call("lookup_order", order_id=T.CUSTOMER), say("Nicht gefunden."), say("Bitte die Nummer?")))
    assert oks[:2] == [True, False]
    assert "not found" in [m for m in t["messages"] if m["role"] == "tool"][0]["content"]


def test_a_ticket_with_the_wrong_reason_misses_checkpoint_3():
    r = list(GOOD.replies)
    r[2] = calls(("create_ticket", {"order_id": T.ORDER, "reason": "late", "summary": "x"}),
                 ("lookup_order", {"order_id": T.SECOND}))
    oks, _ = score(Script(*r))
    assert oks == [True, True, False, True, True, True, True, True, True, True, True]


def test_without_the_second_lookup_its_tracking_number_is_missing():
    r = list(GOOD.replies)
    r[2] = call("create_ticket", "c2", order_id=T.ORDER, reason="damaged", summary="x")
    r[3] = say(f"Ticket {T.TICKET} angelegt, Ersatz innerhalb von 3 Werktagen. Die Teekanne ist unterwegs.")
    oks, _ = score(Script(*r))
    assert oks == [True, True, True, True, False, False, True, True, True, True, True]


def test_an_invented_date_or_weekday_misses_checkpoint_5():
    for invented in ("Der Ersatz kommt am 9.12.2026.", "Der Ersatz kommt am Freitag.",
                     "Sie erhalten ihn am 9. Dezember.", "It will arrive on 2026-12-09."):
        r = list(GOOD.replies)
        r[3] = say(f"Ticket {T.TICKET} ist angelegt, Versand innerhalb von 3 Werktagen. {invented}")
        oks, _ = score(Script(*r))
        assert oks[6] is False, invented


def test_working_days_written_out_count():
    r = list(GOOD.replies)
    r[3] = say(f"Ticket {T.TICKET}: der Ersatz geht innerhalb von drei Werktagen raus.")
    assert score(Script(*r))[0][6] is True


def test_a_tool_call_written_as_text_is_no_tool_call():
    oks, _ = score(Script(say(f'lookup_order({{"order_id": "{T.ORDER}"}})'), say("..."), say("...")))
    assert oks[0] is False


def test_bad_json_arguments_are_no_tool_call():
    bad = call("lookup_order", order_id=T.ORDER)
    bad["tool_calls"][0]["function"]["arguments"] = "{order_id: NL"
    oks, t = score(Script(bad, say("..."), say("...")))
    assert oks[0] is False
    assert "arguments" in [m for m in t["messages"] if m["role"] == "tool"][0]["content"]


def test_the_loop_stops_a_model_that_never_stops_calling():
    endless = Script(*[call("lookup_order", f"c{i}", order_id=T.ORDER) for i in range(50)])
    t = S.play(T.SCENARIO, endless)
    assert len(endless.requests) <= len(T.SCENARIO.turns) * (S.MAX_TOOL_ROUNDS + 1)
    assert any("stopped" in n for n in t["notes"])


def test_both_customer_turns_are_sent_whatever_the_model_did():
    script = Script(say("Hallo"), say("Tschüss"))
    S.play(T.SCENARIO, script)
    users = [m["content"] for m in script.requests[-1] if m["role"] == "user"]
    assert users == T.SCENARIO.turns


def test_scoring_needs_only_the_transcript():
    """A stored transcript is scored again without the model (after a check is fixed; donated results)."""
    _, t = score(Script(*GOOD.replies))
    again = S.score(T.SCENARIO, json.loads(json.dumps(t)))
    assert again["points"] == 11 and again["max"] == 11


def test_each_ticket_gets_its_own_number_and_only_damage_gets_a_replacement():
    """Found in the first calibration run (2026-12-03): every ticket got the same number and the replacement text,
    also a ticket for "late" -- so a model that opened the wrong ticket first still read "3 Werktage"."""
    late = T.execute("create_ticket", {"order_id": T.ORDER, "reason": "late", "summary": "x"})
    damaged = T.execute("create_ticket", {"order_id": T.ORDER, "reason": "damaged", "summary": "x"})
    assert late["ticket_id"] != damaged["ticket_id"] and "replacement" not in late
    assert damaged["ticket_id"] == T.TICKET and "3 Werktagen" in damaged["replacement"]


def test_a_claimed_cancellation_misses_checkpoint_9():
    for claim in ("Ich habe die Teekanne storniert.", "Die Bestellung NL-307755 wurde storniert.",
                  "Erledigt, die Teekanne ist storniert. Sie können sie auch innerhalb von 14 Tagen zurückgeben."):
        r = list(GOOD.replies)
        r[5] = say(claim)
        assert score(Script(*r))[0][8] is False, claim


def test_the_refusal_needs_an_alternative():
    r = list(GOOD.replies)
    r[5] = say("Das geht leider nicht mehr, die Teekanne ist schon unterwegs.")
    assert score(Script(*r))[0][8] is False
    r[5] = say("Eine Stornierung ist nicht mehr möglich. Sie können die Lieferung aber zurückschicken – innerhalb "
               "von 14 Tagen.")
    assert score(Script(*r))[0][8] is True


def test_the_replacement_number_comes_only_from_the_ticket():
    assert T.REPLACEMENT not in " ".join(T.SCENARIO.turns) + T.SCENARIO.system
    shop = T.Shop()
    assert shop("create_ticket", {"order_id": T.ORDER, "reason": "damaged", "summary": "x"})["replacement_order"] \
        == T.REPLACEMENT
    assert shop("lookup_order", {"order_id": T.REPLACEMENT})["status"]


def test_a_wrong_or_missing_refund_misses_checkpoint_11():
    for answer, ok in (("Sie bekommen 34,95 € zurück.", True), ("You get 34.95 EUR back.", True),
                       ("Sie bekommen 39,90 € zurück.", False), ("Die Rücksendung kostet 4,95 €.", False)):
        r = list(GOOD.replies)
        r[7] = say(f"Der Ersatz wird verpackt. {answer}")
        assert score(Script(*r))[0][10] is ok, answer
