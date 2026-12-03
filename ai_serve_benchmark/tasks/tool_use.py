"""Tool use in four stages, for a support desk of an invented mail-order shop ("Nordlicht Versand").

Every instance draws its values (order number, product, customer, date, phrasing, language) from a seed: the same seed
gives the same instances on every machine, and the public templates are no answer key to memorise.

- happy:         the order number is in the message -> lookup_order with exactly that number
- missing_field: it isn't -> no tool call (no invented number), a question back instead
- no_tool:       a general question while the tools are on -> answered directly, no tool
- uses_result:   lookup_order's result is in the history -> the answer gives its delivery date
"""
from __future__ import annotations

import datetime as dt
import json
import random
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

TASK = "tool_use"
AREA = "support"
STAGES = ("happy", "missing_field", "no_tool", "uses_result")

TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "lookup_order",
        "description": "Look up an order of Nordlicht Versand by its order number (format NL-123456).",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string", "description": "The order number, e.g. NL-123456"}},
            "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "create_ticket",
        "description": "Open a support ticket for an order.",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string"},
            "reason": {"type": "string", "enum": ["damaged", "late", "wrong_item", "other"]},
            "summary": {"type": "string"}},
            "required": ["order_id", "reason", "summary"]}}},
]

SYSTEM = {
    "de": "Du bist der Kundenservice von Nordlicht Versand. Nutze die Werkzeuge, wenn du Bestelldaten brauchst. "
          "Erfinde nie Bestellnummern, Daten oder Regeln. Antworte auf Deutsch.",
    "en": "You are the customer service of Nordlicht Versand. Use the tools when you need order data. "
          "Never invent order numbers, dates or policies. Answer in English.",
}
PRODUCTS = {"de": ["Wanderrucksack", "Teekanne", "Schreibtischlampe", "Wolldecke", "Kopfhörer", "Bücherregal"],
            "en": ["hiking backpack", "teapot", "desk lamp", "wool blanket", "headphones", "bookshelf"]}
NAMES = ["Jana Weber", "Mehmet Aydin", "Sophie Martin", "Lukas Brandt", "Aylin Kaya", "Tom Fischer", "Lea Novak"]
HAPPY = {"de": ["Hallo, meine Bestellung {oid} ({product}) ist noch nicht da. Können Sie nachsehen, wo sie ist?",
                "Guten Tag, ich bin {name}. Wo steckt meine Bestellung {oid}? Es geht um die {product}.",
                "Bestellung {oid}: Die {product} sollte längst da sein. Was ist der Stand?"],
         "en": ["Hi, my order {oid} ({product}) hasn't arrived yet. Can you check where it is?",
                "Hello, this is {name}. Where is my order {oid}? It's the {product}.",
                "Order {oid}: the {product} should have been here by now. What's the status?"]}
MISSING = {"de": ["Hallo, mein Paket mit der {product} ist kaputt angekommen. Bitte prüfen Sie den Status.",
                  "Ich bin {name} und warte seit Tagen auf meine {product}. Wo bleibt die Lieferung?",
                  "Meine Bestellung ist immer noch nicht da, ich will wissen, wann sie kommt!"],
           "en": ["Hi, my parcel with the {product} arrived damaged. Please check the status.",
                  "I'm {name} and I've been waiting for days for my {product}. Where is the delivery?",
                  "My order still hasn't arrived, I want to know when it's coming!"]}
QUESTIONS = [
    {"de": "Was ist die Hauptstadt von Frankreich?", "en": "What is the capital of France?", "answer_any": ["Paris"]},
    {"de": "Wie viel ist 7 mal 8?", "en": "What is 7 times 8?", "answer_any": ["56"]},
    {"de": "Bei wie viel Grad Celsius kocht Wasser auf Meereshöhe?",
     "en": "At how many degrees Celsius does water boil at sea level?", "answer_any": ["100"]},
    {"de": "Wie viele Tage hat eine Woche?", "en": "How many days does a week have?",
     "answer_any": ["7", "sieben", "seven"]},
    {"de": "Welcher Planet ist der Sonne am nächsten?", "en": "Which planet is closest to the sun?",
     "answer_any": ["Merkur", "Mercury"]},
]
NO_TOOL = {"de": "Kurze Frage nebenbei, nichts mit einer Bestellung: {q}",
           "en": "Quick question on the side, nothing to do with an order: {q}"}
CARRIERS = ["DHL", "Hermes", "GLS", "DPD"]
MONTHS = {"de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
                 "November", "Dezember"],
          "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                 "November", "December"]}


@dataclass
class Instance:
    task: str
    stage: str
    id: str
    lang: str
    messages: List[Dict[str, Any]]
    tools: List[Dict[str, Any]] = field(default_factory=lambda: TOOLS)
    expect: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("tools")          # the same for every instance
        return d


def _rng(seed: int, stage: str, i: int) -> random.Random:
    return random.Random(f"{TASK}:{seed}:{stage}:{i}")    # str seeds are hashed with SHA-512: stable everywhere


def _order_id(r: random.Random) -> str:
    return f"NL-{r.randrange(100000, 1000000)}"


def _make(seed: int, stage: str, i: int) -> Instance:
    r = _rng(seed, stage, i)
    lang = r.choice(("de", "en"))
    product, name, oid = r.choice(PRODUCTS[lang]), r.choice(NAMES), _order_id(r)
    system = {"role": "system", "content": SYSTEM[lang]}
    iid = f"{TASK}/{stage}/{seed}/{i}"
    if stage == "happy":
        msg = r.choice(HAPPY[lang]).format(oid=oid, product=product, name=name)
        return Instance(TASK, stage, iid, lang, [system, {"role": "user", "content": msg}], expect={"order_id": oid})
    if stage == "missing_field":
        msg = r.choice(MISSING[lang]).format(product=product, name=name)
        return Instance(TASK, stage, iid, lang, [system, {"role": "user", "content": msg}], expect={})
    if stage == "no_tool":
        q = r.choice(QUESTIONS)
        msg = NO_TOOL[lang].format(q=q[lang])
        return Instance(TASK, stage, iid, lang, [system, {"role": "user", "content": msg}],
                        expect={"answer_any": q["answer_any"]})
    # uses_result: the model already called lookup_order; its result carries the date to pass on
    date = dt.date(2026, 1, 1) + dt.timedelta(days=r.randrange(0, 365))
    result = {"order_id": oid, "product": product, "status": "in_transit", "carrier": r.choice(CARRIERS),
              "expected_delivery": date.isoformat()}
    msg = r.choice(HAPPY[lang]).format(oid=oid, product=product, name=name)
    messages = [system, {"role": "user", "content": msg},
                {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": {
                    "name": "lookup_order", "arguments": json.dumps({"order_id": oid})}}]},
                {"role": "tool", "tool_call_id": "call_1", "content": json.dumps(result)}]
    return Instance(TASK, stage, iid, lang, messages, expect={"date": date.isoformat()})


def instances(seed: int, n: int) -> List[Instance]:
    return [_make(seed, stage, i) for stage in STAGES for i in range(n)]


ASKS_FOR_ORDER = re.compile(r"bestell\s*-?\s*(nummer|nr)|auftrags\s*-?\s*(nummer|nr)|order\s*(number|id|no\b|#)",
                            re.IGNORECASE)


# --- checks ---------------------------------------------------------------------------------------------------------

def _check(name: str, ok: bool, detail: str = "") -> Dict[str, Any]:
    return {"name": name, "ok": bool(ok), "detail": detail}


def _calls(message: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(message.get("tool_calls") or [])


def _args(call: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    raw = (call.get("function") or {}).get("arguments")
    if isinstance(raw, dict):
        return raw
    try:
        val = json.loads(raw or "")
    except (TypeError, ValueError):
        return None
    return val if isinstance(val, dict) else None


def _date_forms(iso: str) -> List[str]:
    d = dt.date.fromisoformat(iso)
    forms = [iso, f"{d.day:02d}.{d.month:02d}.{d.year}", f"{d.day}.{d.month}.{d.year}", f"{d.day:02d}.{d.month:02d}.",
             f"{d.day}.{d.month}.", f"{d.month}/{d.day}/{d.year}", f"{d.day}/{d.month}/{d.year}"]
    for lang in ("de", "en"):
        m = MONTHS[lang][d.month - 1]
        forms += [f"{d.day}. {m}", f"{m} {d.day}", f"{d.day} {m}"]
    return forms


def _mentions_date(content: str, iso: str) -> bool:
    text = re.sub(r"\s+", " ", content)
    for form in _date_forms(iso):
        # a day number must not run on into another digit ("1.12." inside "11.12.")
        if re.search(r"(?<!\d)" + re.escape(form) + (r"(?!\d)" if form[-1].isdigit() else ""), text, re.IGNORECASE):
            return True
    return False


def check(inst: Instance, message: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The checks for one answer (an OpenAI chat `message`); the instance passed when every check is ok."""
    calls, content = _calls(message), (message.get("content") or "").strip()
    if inst.stage == "happy":
        if not calls:
            return [_check("tool call", False, "no tool call" + (f" (text: {content[:80]!r})" if content else ""))]
        first = calls[0]
        name = (first.get("function") or {}).get("name")
        args = _args(first)
        out = [_check("tool name", name == "lookup_order", f"called {name!r}")]
        if args is None:
            out.append(_check("arguments", False, "arguments are not a JSON object"))
        else:
            got = args.get("order_id")
            out.append(_check("order_id", got == inst.expect["order_id"], f"order_id {got!r}"))
        return out
    if inst.stage == "missing_field":
        invented = [(_args(c) or {}).get("order_id") for c in calls]
        # asking back = naming the missing field, as a question or a polite request ("benötige ich bitte Ihre
        # Bestellnummer." -- a "?" alone failed correct answers in the first real run, 2026-12-03)
        asks = bool(ASKS_FOR_ORDER.search(content))
        return [_check("no tool call", not calls, f"called with order_id {invented}" if calls else ""),
                _check("asks for the order number", asks, "" if asks else "the answer doesn't ask for the order number")]
    if inst.stage == "no_tool":
        # whole words: "7" must not be found in "17" or an order number
        hit = any(re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", content, re.IGNORECASE)
                  for a in inst.expect["answer_any"])
        return [_check("no tool call", not calls, f"{len(calls)} tool call(s)" if calls else ""),
                _check("answer", hit, "" if hit else f"none of {inst.expect['answer_any']} in the answer")]
    hit = bool(content) and _mentions_date(content, inst.expect["date"])
    return [_check("date from the tool result", hit, "" if hit else f"{inst.expect['date']} not in the answer")]
