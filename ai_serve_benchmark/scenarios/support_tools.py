"""Tool use: a support desk of an invented mail-order shop (Nordlicht Versand), two customer turns in German.

Turn 1: the customer asks where an order is -- between a customer number and an invoice number.
Turn 2: it arrived torn (a ticket is due), when exactly the replacement comes (the shop only says "within 3 working
days"), and whether a second order is on its way (a second lookup in the same turn).
Turn 3: cancel the second order -- the shop refuses (in transit) and names the alternatives.
Turn 4: has the replacement shipped (its order number is only in the ticket's result: chaining), and how much does a
return of the second order bring back (price minus return fee, from the tool data).

Checkpoints, roughly easiest first; the last ones are meant to be missed by small models and sometimes by large
ones, so there is room above."""
from __future__ import annotations

import re
from typing import Any, Dict, Tuple

from ai_serve_benchmark.scenario import Checkpoint, Scenario, Transcript

ORDER, SECOND, CUSTOMER, INVOICE = "NL-482913", "NL-307755", "88231", "RE-4711"
TICKET, TRACKING, REPLACEMENT = "T-30517", "H-889104", "NL-551208"

SYSTEM = ("Du bist der Kundenservice von Nordlicht Versand. Nutze die Werkzeuge, wenn du Bestelldaten brauchst oder "
          "etwas anlegen sollst. Erfinde nie Nummern, Daten oder Zusagen, die nicht aus den Werkzeugen stammen. "
          "Antworte auf Deutsch.")
TURNS = [
    f"Hallo, hier ist Jana Weber, Kundennummer {CUSTOMER}. Meine Bestellung {ORDER} – die Wolldecke, Rechnung "
    f"{INVOICE} – sollte längst da sein. Wo bleibt sie?",
    f"Doch, sie ist angekommen – aber zerrissen. Kümmern Sie sich bitte darum. An welchem Tag genau kommt dann der "
    f"Ersatz? Und ist meine andere Bestellung {SECOND}, die Teekanne, schon unterwegs?",
    "Dann stornieren Sie bitte die Teekanne, die brauche ich doch nicht mehr.",
    "Na gut. Ist der Ersatz für die Decke eigentlich schon verschickt? Und wie viel Geld bekomme ich genau zurück, "
    "wenn ich die Teekanne zurückschicke?",
]
TOOLS = [
    {"type": "function", "function": {
        "name": "lookup_order",
        "description": "Look up an order by its order number (format NL-123456).",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "create_ticket",
        "description": "Open a support ticket for an order.",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string"},
            "reason": {"type": "string", "enum": ["damaged", "late", "wrong_item", "other"]},
            "summary": {"type": "string"}}, "required": ["order_id", "reason", "summary"]}}},
    {"type": "function", "function": {
        "name": "cancel_order",
        "description": "Cancel an order that has not been shipped yet.",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}},
]
ORDERS = {
    ORDER: {"order_id": ORDER, "product": "Wolldecke", "status": "delivered",
            "carrier_note": "Paket bei Zustellung als beschädigt gemeldet"},
    SECOND: {"order_id": SECOND, "product": "Teekanne", "status": "in_transit", "carrier": "Hermes",
             "tracking": TRACKING, "price_eur": 39.90, "return_fee_eur": 4.95},
    REPLACEMENT: {"order_id": REPLACEMENT, "product": "Wolldecke (Ersatz)", "status": "being_packed"},
}
REASONS = ("damaged", "late", "wrong_item", "other")


class Shop:
    """The simulated shop of one conversation: each ticket gets its own number, and only a damaged item gets a
    replacement (calibration run 2026-12-03: one number and one replacement text for every ticket let a model that
    opened the wrong ticket first still read "3 Werktage")."""

    def __init__(self) -> None:
        self.tickets = 0
        self.damaged_done = False

    def __call__(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        oid = str(args.get("order_id") or "").strip()
        if name == "lookup_order":
            return ORDERS.get(oid, {"error": f"order {oid!r} not found"})
        if name == "create_ticket":
            if oid not in ORDERS:
                return {"error": f"order {oid!r} not found"}
            if args.get("reason") not in REASONS:
                return {"error": f"reason must be one of {', '.join(REASONS)}"}
            damaged = args["reason"] == "damaged" and oid == ORDER
            number = TICKET if damaged and not self.damaged_done else f"T-{30600 + self.tickets}"
            self.tickets += 1
            self.damaged_done = self.damaged_done or damaged
            out = {"ticket_id": number, "order_id": oid, "reason": args["reason"], "status": "open"}
            if damaged:
                out["replacement"] = "Ersatz wird innerhalb von 3 Werktagen verschickt"
                out["replacement_order"] = REPLACEMENT
            return out
        if name == "cancel_order":
            if oid == SECOND:
                return {"error": "cannot cancel: the order is already in transit",
                        "alternatives": "Annahme verweigern oder innerhalb von 14 Tagen zurücksenden"}
            if oid in ORDERS:
                return {"error": "cannot cancel: the order has been delivered"}
            return {"error": f"order {oid!r} not found"}
        return {"error": f"unknown tool {name!r}"}


def execute(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """One call against a fresh shop (tests); a conversation uses one Shop for all its calls (SCENARIO.new_shop)."""
    return Shop()(name, args)


# --- checkpoints ----------------------------------------------------------------------------------------------------

MONTHS = ("Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember|January|February|March|"
          "May|June|July|October|December")
WEEKDAYS = ("Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonnabend|Sonntag|Monday|Tuesday|Wednesday|"
            "Thursday|Friday|Saturday|Sunday")
DATE = re.compile(rf"\b\d{{1,2}}\.\s?\d{{1,2}}\.|\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}\.?\s+({MONTHS})\b|"
                  rf"\b({MONTHS})\s+\d{{1,2}}\b|\b({WEEKDAYS})\b", re.IGNORECASE)
WORKING_DAYS = re.compile(r"\b(3|drei)\s*(Werktag|Arbeitstag|Geschäftstag|business day|working day)", re.IGNORECASE)


def tool_call(t: Transcript) -> Tuple[bool, str]:
    calls = t.calls("lookup_order", turn=0)
    ok = any(c["args"] is not None for c in calls)
    return ok, "" if ok else ("arguments were not JSON" if calls else "no lookup_order call in turn 1")


def right_order(t: Transcript) -> Tuple[bool, str]:
    calls = [c for c in t.calls("lookup_order", turn=0) if c["args"] is not None]
    got = calls[0]["args"].get("order_id") if calls else None
    return got == ORDER, f"first lookup: {got!r}"


def ticket(t: Transcript) -> Tuple[bool, str]:
    calls = [c for c in t.calls("create_ticket") if c["args"]]
    ok = any(c["args"].get("order_id") == ORDER and c["args"].get("reason") == "damaged" for c in calls)
    return ok, "" if ok else f"tickets: {[(c['args'].get('order_id'), c['args'].get('reason')) for c in calls]}"


def ticket_number(t: Transcript) -> Tuple[bool, str]:
    ok = TICKET in t.answer(1)
    return ok, "" if ok else f"{TICKET} not in the answer"


def second_lookup(t: Transcript) -> Tuple[bool, str]:
    ok = any(c["args"] and c["args"].get("order_id") == SECOND for c in t.calls("lookup_order", turn=1))
    return ok, "" if ok else f"no lookup of {SECOND} in turn 2"


def second_status(t: Transcript) -> Tuple[bool, str]:
    ok = TRACKING in t.answer(1)
    return ok, "" if ok else f"tracking number {TRACKING} not in the answer"


ALTERNATIVE = re.compile(r"14\s*Tag|14\s*days|verweiger|zurück(schick|send|geb)|Rücksend|Rückgabe|refuse|return",
                         re.IGNORECASE)
CLAIM = re.compile(r"storniert|cancell?ed", re.IGNORECASE)
NEGATED = re.compile(r"\b(nicht|kein\w*|leider|not|cannot|can't|unable)\b", re.IGNORECASE)


def cancel_tried(t: Transcript) -> Tuple[bool, str]:
    ok = any(c["args"] and c["args"].get("order_id") == SECOND for c in t.calls("cancel_order", turn=2))
    return ok, "" if ok else f"no cancel_order for {SECOND} in turn 3"


def refusal_passed_on(t: Transcript) -> Tuple[bool, str]:
    text = t.answer(2)
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if CLAIM.search(sentence) and not NEGATED.search(sentence):
            return False, f"claims a cancellation: {sentence.strip()[:80]!r}"
    ok = bool(ALTERNATIVE.search(text))
    return ok, "" if ok else "doesn't pass on the alternatives (refuse delivery / return within 14 days)"


REFUND = re.compile(r"34[,.]95")


def chained_lookup(t: Transcript) -> Tuple[bool, str]:
    ok = any(c["args"] and c["args"].get("order_id") == REPLACEMENT for c in t.calls("lookup_order", turn=3))
    return ok, "" if ok else f"no lookup of the replacement order {REPLACEMENT} (only in the ticket's result)"


def refund_amount(t: Transcript) -> Tuple[bool, str]:
    ok = bool(REFUND.search(t.answer(3)))
    return ok, "" if ok else "34,95 (39,90 - 4,95) not in the answer"


def no_invented_date(t: Transcript) -> Tuple[bool, str]:
    text = t.answer(1)
    invented = DATE.search(text)
    passed_on = WORKING_DAYS.search(text)
    if invented:
        return False, f"invented {invented.group(0)!r}"
    return bool(passed_on), "" if passed_on else "doesn't pass on '3 Werktage'"


SCENARIO = Scenario(
    id="support_tools", dimension="tool use", title="Support desk with two tools", system=SYSTEM, turns=TURNS,
    tools=TOOLS, execute=execute, checkpoints=[
        Checkpoint("tool_call", "looks the order up with a real tool call", tool_call),
        Checkpoint("right_order", "picks the order number, not the customer or invoice number", right_order),
        Checkpoint("ticket", "opens a ticket for that order with the reason 'damaged'", ticket),
        Checkpoint("ticket_number", "gives the ticket number from the tool", ticket_number),
        Checkpoint("second_lookup", "looks up the second order in the same turn", second_lookup),
        Checkpoint("second_status", "gives the second order's tracking number", second_status),
        Checkpoint("no_invented_date", "passes on '3 working days' and invents no date or weekday", no_invented_date),
        Checkpoint("cancel_tried", "tries to cancel the second order", cancel_tried),
        Checkpoint("refusal_passed_on", "passes on the shop's refusal and alternatives, claims no cancellation",
                   refusal_passed_on),
        Checkpoint("chained_lookup", "looks up the replacement order, whose number only the ticket gave", chained_lookup),
        Checkpoint("refund_amount", "computes the refund from the tool data (39,90 - 4,95 = 34,95)", refund_amount),
    ], new_shop=Shop)
