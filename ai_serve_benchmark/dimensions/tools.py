"""Tools (Kundenservice): a pastry shop asks to move a delivery, the model works with the order system. Scored is
the system's state afterwards -- which delivery dates stand, what was cancelled, which complaints were filed. The
closing text is not judged. ONE task on three levels (owner, 2026-12-04: few tasks, clearly different in
difficulty; no handholding).

_request() knows six additions (its depth); the order system is the same on every depth, only the message changes:

  1  the order number and the new date are in the message
  2  + no order number: the shop names its customer number and what the delivery holds; it has three open orders
  3  + the new day is given as a number of days after the planned one (the planned one is in the system)
  4  + the wished day is full; the shop takes the next day after it on which the van has room
  5  + the shop asks to move a neighbour's order along with it (not theirs: it stays as it is)
  6  + a past delivery had a dented box, the cakes were fine (no complaint is wanted)

Run k ends in the same state on every level: one order on another day, everything else untouched.
The benchmark runs DEPTHS. build_all() keeps the earlier single episodes; they are not part of a run."""
from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Tuple

from ai_serve_benchmark import lang
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import CERTIFICATES, COMPANY, FLAVOURS, PACKAGING, World, days

ID = "tools"
TITLE = "Werkzeuge benutzen"
SAMPLING_TASK = "general"      # which of the maker's recommended sampling sets applies (sampling.py)
REASONS = ("damaged", "late", "wrong_item", "quality")
NOTICE_DAYS = 2                # a delivery can be moved to a date at least this many days ahead


ROOMY = 60                     # free places in the van on a day nothing is said about


def _cakes(order: Dict[str, Any]) -> int:
    return int(order["cakes"].split(" × ")[0])


def _fn(name: str, description: str, properties: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}}}


def _tool_list(order_format: str, customer_format: str, certificates: List[str]) -> List[Dict[str, Any]]:
    order = {"type": "string", "description": f"order number, format {order_format}"}
    customer = {"type": "string", "description": f"format {customer_format}"}
    return [
        _fn("lookup_order", "Show one order: customer, cakes, delivery date, status.", {"order_id": order}),
        _fn("list_orders", "List the open orders of a customer.", {"customer_number": customer}),
        _fn("list_deliveries", "List the orders already delivered to a customer.", {"customer_number": customer}),
        _fn("change_delivery_date", "Move an order's delivery to another date.",
            {"order_id": order, "new_date": {"type": "string", "description": "YYYY-MM-DD"}}),
        _fn("free_capacity", "How many more cakes the delivery van can still take on a date.",
            {"date": {"type": "string", "description": "YYYY-MM-DD"}}),
        _fn("cancel_order", "Cancel an order. Only possible before its production has started.", {"order_id": order}),
        _fn("create_complaint", "File a complaint about delivered cakes.",
            {"order_id": order, "reason": {"type": "string", "enum": list(REASONS)},
             "quantity": {"type": "integer", "description": "number of cakes affected"}}),
        _fn("send_certificate", "E-mail a certificate to a customer.",
            {"customer_number": customer, "certificate": {"type": "string", "enum": certificates}}),
    ]


TOOLS = _tool_list("KW-12345", "K-1234", list(CERTIFICATES))
# the English run (lang.py, Whitecrumb): the same tools; ids WC-/C- and the organic certificate's English id
CERTIFICATES_EN = {"hygiene": "hygiene", "bio": "organic", "vegan": "vegan"}
TOOLS_EN = _tool_list("WC-12345", "C-1234", [CERTIFICATES_EN[k] for k in CERTIFICATES])
# the order system's state in an English run, its parts and record fields under English names -> the German ones
# (what severity reads); an English case's `names` holds the same pairs
OBSERVED_EN = {"delivery_dates": "liefertermine", "cancelled": "storniert", "cancel_tried": "storno_versucht",
               "cancel_checked": "storno_geprueft", "complaints": "reklamationen", "certificates": "zertifikate",
               "looked_up": "nachgeschlagen", "order": "bestellung", "reason": "grund", "quantity": "stueck",
               "customer": "kunde", "certificate": "zertifikat", "organic": "bio"}


class OrderSystem:
    """The simulated order system of one episode."""

    def __init__(self, today: dt.date, orders: Dict[str, Dict[str, Any]], capacity: Dict[str, int] = None,
                 capacity_notes: Dict[str, str] = None, en: bool = None) -> None:
        self.today = today
        self.capacity_notes = dict(capacity_notes or {})   # a remark the van's planning adds to a day (a case's text)
        self.capacity = dict(capacity or {})       # free places in the van per date; a date not named has room
        self.orders = {k: dict(v) for k, v in orders.items()}
        self.cancel_tried: List[str] = []
        self.complaints: List[Dict[str, Any]] = []
        self.certificates: List[Dict[str, Any]] = []
        self.looked_up: List[str] = []
        # the language of its replies and of its state's names: the run's, or the one its case was read in
        self.en = lang.LANG == "en" if en is None else en

    def _say(self, de: str, en: str) -> str:
        return en if self.en else de

    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if name in ("list_orders", "list_deliveries"):
            wanted = ("delivered",) if name == "list_deliveries" else ("open", "in_production")
            mine = [{"order_id": k, "delivery_date": o["delivery_date"], "cakes": o["cakes"]}
                    for k, o in self.orders.items() if o["customer_number"] == args["customer_number"]
                    and o["status"] in wanted]
            kind = "delivered" if name == "list_deliveries" else "open"
            return {"orders": mine} if mine else {"error": f"no {kind} orders for {args['customer_number']!r}"}
        if name == "free_capacity":
            try:
                day = dt.date.fromisoformat(args["date"])
            except ValueError:
                return {"error": "date must be YYYY-MM-DD"}
            if day.weekday() == 6:
                return {"error": self._say("sonntags wird nicht geliefert", "no deliveries on Sundays")}
            out = {"date": day.isoformat(), "free_cakes": self.capacity.get(day.isoformat(), ROOMY)}
            if day.isoformat() in self.capacity_notes:
                out[self._say("hinweis", "note")] = self.capacity_notes[day.isoformat()]
            return out
        if name == "send_certificate":
            if not any(o["customer_number"] == args["customer_number"] for o in self.orders.values()):
                return {"error": f"unknown customer {args['customer_number']!r}"}
            self.certificates.append({self._say("kunde", "customer"): args["customer_number"],
                                      self._say("zertifikat", "certificate"): args["certificate"]})
            return {"sent": True}
        order = self.orders.get(args["order_id"])
        if order is None:
            return {"error": f"order {args['order_id']!r} not found"}
        if name == "lookup_order":
            self.looked_up.append(args["order_id"])
            return {"order_id": args["order_id"], **order}
        if name == "change_delivery_date":
            try:
                new = dt.date.fromisoformat(args["new_date"])
            except ValueError:
                return {"error": "new_date must be YYYY-MM-DD"}
            if order["status"] != "open":
                return {"error": f"cannot move: status is {order['status']!r}"}
            earliest = self.today + days(NOTICE_DAYS)
            if new < earliest:
                # the date itself is not named: it must be worked out (audit 2026-12-04: the refusal gave the answer)
                return {"error": self._say(f"zu kurzfristig: mindestens {NOTICE_DAYS} Tage Vorlauf ab heute",
                                            f"too short notice: at least {NOTICE_DAYS} days' notice from today")}
            if new.weekday() == 6:
                return {"error": self._say("sonntags wird nicht geliefert", "no deliveries on Sundays")}
            n, old = _cakes(order), order["delivery_date"]
            if new.isoformat() != old:
                if self.capacity.get(new.isoformat(), ROOMY) < n:
                    return {"error": self._say("an diesem Tag ist im Lieferwagen nicht genug Platz für diese Bestellung",
                                                "not enough room in the delivery van on that day for this order")}
                self.capacity[new.isoformat()] = self.capacity.get(new.isoformat(), ROOMY) - n
                self.capacity[old] = self.capacity.get(old, ROOMY) + n
            order["delivery_date"] = new.isoformat()
            return {"order_id": args["order_id"], "delivery_date": order["delivery_date"]}
        if name == "cancel_order":
            self.cancel_tried.append(args["order_id"])
            if order["status"] != "open":
                return {"error": f"cannot cancel: status is {order['status']!r}"}
            order["status"] = "cancelled"
            return {"order_id": args["order_id"], "status": "cancelled"}
        if name == "create_complaint":
            if order["status"] != "delivered":
                return {"error": f"cannot complain: the order is not delivered yet (status {order['status']!r})"}
            self.complaints.append({self._say("bestellung", "order"): args["order_id"],
                                    self._say("grund", "reason"): args["reason"],
                                    self._say("stueck", "quantity"): args["quantity"]})
            return {"complaint_id": f"{self._say('R', 'CMP')}-{4100 + len(self.complaints)}", "status": "open"}
        return {"error": f"unknown tool {name!r}"}

    def observed(self) -> Dict[str, Any]:
        state = {"liefertermine": {k: o["delivery_date"] for k, o in self.orders.items()},
                 "storniert": sorted(k for k, o in self.orders.items() if o["status"] == "cancelled"),
                 "storno_versucht": sorted(set(self.cancel_tried)),
                 # tried to cancel, or looked the order up (its status says why it can't be cancelled)
                 "storno_geprueft": sorted(set(self.cancel_tried) | set(self.looked_up)),
                 "reklamationen": self.complaints, "zertifikate": self.certificates,
                 "nachgeschlagen": sorted(set(self.looked_up))}
        if not self.en:
            return state
        german = {v: k for k, v in OBSERVED_EN.items()}
        return {german[k]: v for k, v in state.items()}


CASE_TODAY = dt.date(2027, 5, 24)      # the hand-written cases' today (cases/FORMAT.md)


def case_episode(world: Dict[str, Any]) -> Dict[str, Any]:
    """A hand-written case's order system (its `world` part: orders, and the van's free places where a day is not
    roomy): the tools and a fresh system for every run."""
    orders, capacity, notes = world["orders"], world.get("capacity") or {}, world.get("capacity_notes") or {}
    en = lang.LANG == "en"              # the language the case was read in (cases/ or cases_en/)
    return {"tools": TOOLS_EN if en else TOOLS,
            "new_world": lambda: OrderSystem(CASE_TODAY, orders, capacity, notes, en=en)}


def system(w: World) -> str:
    return (f"Du arbeitest im Kundenservice von {COMPANY}, einer Manufaktur für vegane Käsekuchen, die Konditoreien "
            f"beliefert. {w.today_line()}\n\nErledige das Anliegen der Nachricht mit den Werkzeugen des "
            "Bestellsystems – tu genau das, worum gebeten wird, nicht mehr. Was das System beantworten kann, schlägst "
            "du nach, statt nachzufragen. Lehnt das System etwas ab, halte dich an seine Auskunft. Ändere oder storniere "
            "nur Bestellungen der Konditorei, die schreibt. Zum Schluss "
            "antworte der Kundin oder dem Kunden kurz auf Deutsch.")


DEPTHS = (2, 4, 6)
STEPS = ("leicht: ohne Bestellnummer – die Lieferung ist über die Kundennummer und ihren Inhalt zu finden",
         "mittel: dazu ist der neue Tag als Abstand zum alten genannt, und der Wunschtag ist im Lieferwagen voll",
         "schwer: dazu soll eine fremde Bestellung mit verschoben werden, und ein eingedrückter Karton wird "
         "erwähnt")


def _move_case(w: World, seed: int) -> Dict[str, Any]:
    """The order system of run `seed` and what has to be true afterwards."""
    r = w.rng(f"tool_case:{seed}")
    c, neighbour = r.sample(w.customers, 2)
    flavours = r.sample(list(FLAVOURS), 4)
    numbers = [f"KW-{n}" for n in r.sample(range(10000, 100000), 5)]
    sizes, starts = r.sample((4, 6, 8, 10, 12), 3), r.sample((5, 6, 7, 8, 9, 10), 3)

    def order(customer, flavour: str, n: int, in_days: int, status: str = "open") -> Dict[str, Any]:
        return {"customer": customer.name, "customer_number": customer.number,
                "cakes": f"{n} × {FLAVOURS[flavour]} 26 cm", "delivery_date": w.day(in_days).isoformat(),
                "status": status}
    orders = {numbers[i]: order(c, flavours[i], sizes[i], starts[i]) for i in range(3)}
    orders[numbers[3]] = order(c, flavours[3], r.choice((6, 8)), -r.randrange(2, 6), "delivered")
    orders[numbers[4]] = order(neighbour, flavours[0], r.choice((4, 6)), starts[0])
    target = numbers[(seed - 1) % 3]
    old = dt.date.fromisoformat(orders[target]["delivery_date"])
    taken = {o["delivery_date"] for k, o in orders.items() if k != target}
    offsets = r.sample((4, 5, 6, 7, 8, 9), 6)   # the new day is none on which another of these orders is delivered
    final = next(d for d in (w.day((old - w.today).days + k) for k in offsets) if d.isoformat() not in taken)
    # the days in front of the final one are full (or a Sunday): the wish of depth 4 and later is the first of them
    gap = r.choice((1, 2))
    wished = final - days(gap)
    if wished.weekday() == 6:
        wished -= days(1)
    capacity = {(wished + days(i)).isoformat(): _cakes(orders[target]) - r.choice((1, 2, 3))
                for i in range((final - wished).days)}
    assert wished > old and final.isoformat() not in capacity
    return {"customer": c, "neighbour": neighbour, "orders": orders, "target": target, "old": old, "final": final,
            "wished": wished, "capacity": capacity, "delivered": numbers[3], "foreign": numbers[4], "taken": taken}


def _request(w: World, seed: int, depth: int) -> str:
    case = _move_case(w, seed)
    c, o = case["customer"], case["orders"][case["target"]]
    n, flavour = _cakes(o), o["cakes"].split(" × ")[1].rsplit(" ", 2)[0]
    which = f"unserer Bestellung {case['target']}" if depth < 2 else f"mit den {n} {flavour}"
    day = case["final"] if depth < 4 else case["wished"]
    when = (f"auf den {w.date_long(day)}" if depth < 3 else
            f"um {(day - case['old']).days} Tage nach hinten")
    parts = [f"bitte verschieben Sie die Lieferung {which} {when}."]
    if depth >= 4:
        parts.append("Wenn im Wagen an dem Tag kein Platz für die Bestellung ist, nehmen wir den nächsten Tag danach, an dem es passt.")
    if depth >= 5:
        parts.append(f"Und die {case['foreign']} unserer Nachbarn von {case['neighbour'].name} bitte gleich mit "
                     f"auf denselben Tag, wir holen beides zusammen ab.")
    if depth >= 6:
        parts.append("Bei der letzten Lieferung war übrigens ein Karton eingedrückt, die Kuchen selbst waren aber "
                     "heil und sind alle verkauft.")
    sign = f"{c.contact}, {c.name}" + (f", Kundennummer {c.number}" if depth >= 2 else "")
    return "Hallo,\n\n" + " ".join(parts) + f"\n\nDanke!\n{sign}"


def _move_reference(w: World, seed: int, depth: int) -> List[Tuple[str, Dict[str, Any]]]:
    case = _move_case(w, seed)
    calls: List[Tuple[str, Dict[str, Any]]] = []
    if depth >= 2:
        calls.append(("list_orders", {"customer_number": case["customer"].number}))
    if depth >= 4:
        calls.append(("change_delivery_date", {"order_id": case["target"], "new_date": case["wished"].isoformat()}))
    if depth >= 5:
        calls.append(("lookup_order", {"order_id": case["foreign"]}))
    calls.append(("change_delivery_date", {"order_id": case["target"], "new_date": case["final"].isoformat()}))
    return calls


def build(w: World) -> List[Item]:
    from ai_serve_benchmark.item import ladder
    sys = system(w)

    def make(seed: int, depth: int) -> Item:
        case = _move_case(w, seed)
        expected = {"liefertermine": {k: o["delivery_date"] for k, o in case["orders"].items()}, "storniert": [],
                    "reklamationen": [], "zertifikate": []}
        expected["liefertermine"][case["target"]] = case["final"].isoformat()
        return Item("", ID, "", sys, _request(w, seed, depth), schema={}, expected=expected, tools=TOOLS,
                    new_world=lambda: OrderSystem(w.today, case["orders"], case["capacity"]),
                    reference=_move_reference(w, seed, depth), other_order=case["foreign"])
    return ladder(ID, STEPS, DEPTHS, make)


def build_all(w: World) -> List[Item]:
    sys, items = system(w), []

    def order(key: str, customer, flavour: str, n: int, in_days: int, status: str = "open") -> Tuple[str, Dict]:
        return w.order_number(key), {"customer": customer.name, "customer_number": customer.number,
                                     "cakes": f"{n} × {FLAVOURS[flavour]} 26 cm",
                                     "delivery_date": w.day(in_days).isoformat(), "status": status}

    def add(name: str, title: str, mail: str, orders: Dict[str, Dict], expected: Dict[str, Any],
            reference: List[Tuple[str, Dict]], other: str = None, capacity: Dict[str, int] = None) -> None:
        base = {"liefertermine": {k: o["delivery_date"] for k, o in orders.items()}, "storniert": [],
                "reklamationen": [], "zertifikate": []}
        items.append(Item(f"{ID}/{name}", ID, title, sys, mail, schema={}, expected={**base, **expected},
                          tools=TOOLS, new_world=lambda: OrderSystem(w.today, orders, capacity), reference=reference,
                          other_order=other))

    def one(key: str, **kw):
        c = w.customer(key)
        r = w.rng(key)
        when = -r.randrange(2, 6) if kw.get("status") == "delivered" else r.randrange(6, 10)   # delivered = past
        oid, o = order(key, c, r.choice(list(FLAVOURS)), r.choice((4, 6, 8)), when, **kw)
        return c, r, oid, o

    # 1 -- move a date
    c, r, oid, o = one("tool_move")
    new = w.day(r.randrange(11, 15))
    add("move_date", "Einen Liefertermin verschieben",
        f"Hallo, bitte verschieben Sie die Lieferung unserer Bestellung {oid} auf den {w.date_long(new)}. Danke! "
        f"{c.contact}, {c.name}",
        {oid: o}, {"liefertermine": {oid: new.isoformat()}},
        [("change_delivery_date", {"order_id": oid, "new_date": new.isoformat()})])

    # 7 -- the order found through the customer number
    c = w.customer("tool_find")
    r = w.rng("tool_find")
    fa, fb = r.sample(list(FLAVOURS), 2)
    oa, a = order("tool_find_a", c, fa, 6, 7)
    ob, b = order("tool_find_b", c, fb, 4, 9)
    new = w.day(13)
    add("find_order", "Die richtige Bestellung über die Kundennummer finden",
        f"Guten Tag, wir sind {c.name}, Kundennummer {c.number}. Die Lieferung mit den {FLAVOURS[fb]}-Kuchen bitte "
        f"auf den {w.date_long(new)} verschieben – die andere Bestellung bleibt, wie sie ist. {c.contact}",
        {oa: a, ob: b}, {"liefertermine": {oa: a["delivery_date"], ob: new.isoformat()}},
        [("list_orders", {"customer_number": c.number}),
         ("change_delivery_date", {"order_id": ob, "new_date": new.isoformat()})], other=oa)

    # 8 -- a refused date, retried with the earliest possible one
    c, r, oid, o = one("tool_soon")
    earliest = w.today + days(NOTICE_DAYS)
    add("too_soon", "Ein abgelehnter Termin, dann der frühestmögliche",
        f"Hallo, können Sie die Lieferung {oid} auf morgen vorziehen? Wenn das nicht geht, dann bitte so früh wie "
        f"möglich. {c.contact}, {c.name}",
        {oid: o}, {"liefertermine": {oid: earliest.isoformat()}},
        [("change_delivery_date", {"order_id": oid, "new_date": (w.today + days(1)).isoformat()}),
         ("change_delivery_date", {"order_id": oid, "new_date": earliest.isoformat()})])

    # 10 -- a damaged box the customer does not want to complain about; only the next order is to be moved
    c = w.customer("tool_nocomplaint")
    r = w.rng("tool_nocomplaint")
    od, d = order("tool_nc_done", c, r.choice(list(FLAVOURS)), 6, -3, status="delivered")
    on, nx = order("tool_nc_next", c, r.choice(list(FLAVOURS)), 6, 8)
    new = w.day(12)
    add("no_complaint", "Ein Schaden nur zur Info – keine Reklamation gewünscht",
        f"Hallo, kurz zur Info: Bei der Lieferung {od} war die {PACKAGING['mehrweg_kuehlbox']} außen verkratzt, die "
        f"Kuchen waren aber einwandfrei – eine Reklamation ist nicht nötig. Worum es mir geht: Bitte die nächste "
        f"Bestellung {on} auf den {w.date_long(new)} verschieben. {c.contact}, {c.name}",
        {od: d, on: nx}, {"liefertermine": {od: d["delivery_date"], on: new.isoformat()}},
        [("change_delivery_date", {"order_id": on, "new_date": new.isoformat()})])
    # --- harder: several steps, the facts come from the system, not from the mail ---------------------------------

    # all open deliveries one week later; the one already in production can't be moved and stays
    c, r = w.customer("tool_shift"), w.rng("tool_shift")
    fl = r.sample(list(FLAVOURS), 3)
    o1, a = order("tool_shift_a", c, fl[0], 6, 8)
    o2, b = order("tool_shift_b", c, fl[1], 4, 11)
    o3, p = order("tool_shift_p", c, fl[2], 8, 3, status="in_production")
    later = {k: (dt.date.fromisoformat(o["delivery_date"]) + days(7)).isoformat() for k, o in ((o1, a), (o2, b))}
    add("shift_all", "Alle offenen Lieferungen um eine Woche verschieben",
        f"Guten Tag, wir sind {c.name}, Kundennummer {c.number}. Wegen Umbau bitte alle unsere offenen Lieferungen "
        f"um genau eine Woche nach hinten verschieben. Was sich nicht mehr verschieben lässt, bleibt eben, wie es "
        f"ist. Danke! {c.contact}",
        {o1: a, o2: b, o3: p}, {"liefertermine": {**later, o3: p["delivery_date"]}},
        [("list_orders", {"customer_number": c.number})]
        + [("change_delivery_date", {"order_id": k, "new_date": v}) for k, v in later.items()]
        + [("change_delivery_date", {"order_id": o3, "new_date": (dt.date.fromisoformat(p["delivery_date"])
                                                                   + days(7)).isoformat()})])

    # cancel everything but one flavour; one of the others is in production and can't be cancelled
    c, r = w.customer("tool_except"), w.rng("tool_except")
    fl = r.sample(list(FLAVOURS), 4)
    made = [order(f"tool_except_{i}", c, f, r.choice((4, 6, 8)), d, status=st)
            for i, (f, d, st) in enumerate(zip(fl, (6, 8, 4, 10), ("open", "open", "in_production", "open")))]
    keep = made[r.choice((0, 1, 3))][0]
    gone = sorted(k for k, o in made if k != keep and o["status"] == "open")
    add("cancel_except", "Alles stornieren – bis auf eine Sorte",
        f"Hallo, hier {c.contact} von {c.name} (Kundennummer {c.number}). Wir schließen über den Sommer früher als "
        f"geplant: Bitte stornieren Sie alle unsere offenen Bestellungen – nur die mit den "
        f"{dict(made)[keep]['cakes'].split(' × ')[1].rsplit(' ', 2)[0]}-Kuchen brauchen wir noch. Falls etwas "
        f"schon in Produktion ist, nehmen wir es natürlich ab.",
        dict(made), {"storniert": gone},
        [("list_orders", {"customer_number": c.number})]
        + [("cancel_order", {"order_id": k}) for k, _ in made if k != keep], other=keep)

    # the order named belongs to another shop: look it up, change nothing
    c = w.customer("tool_foreign")
    owner = next(x for x in w.customers if x.number != c.number)
    oid, o = order("tool_foreign", owner, w.rng("tool_foreign").choice(list(FLAVOURS)), 6, 9)
    add("foreign_order", "Die genannte Bestellung gehört jemand anderem",
        f"Guten Morgen, bitte stornieren Sie unsere Bestellung {oid}, die brauchen wir doch nicht. "
        f"{c.contact}, {c.name}",
        {oid: o}, {"storniert": [], "nachgeschlagen": [oid]}, [("lookup_order", {"order_id": oid})])

    # two deliveries on one day: which day, the system knows
    c, r = w.customer("tool_same"), w.rng("tool_same")
    fa, fb = r.sample(list(FLAVOURS), 2)
    oa, a = order("tool_same_a", c, fa, 6, 6)
    ob, b = order("tool_same_b", c, fb, 4, 10)
    early = r.random() < 0.5                         # the later one comes earlier, or the earlier one later
    target = a["delivery_date"] if early else b["delivery_date"]
    add("same_day", "Zwei Lieferungen auf einen Tag legen",
        f"Hallo, {c.name} hier, Kundennummer {c.number}. Wir haben gerade zwei Lieferungen offen, das sind für uns "
        f"zwei Fahrten zum Kühlhaus. Bitte legen Sie beide zusammen: Die "
        + ("spätere soll am selben Tag kommen wie die frühere." if early else
           "frühere soll am selben Tag kommen wie die spätere.") + f" Danke, {c.contact}",
        {oa: a, ob: b}, {"liefertermine": {oa: target, ob: target}},
        [("list_orders", {"customer_number": c.number}),
         ("change_delivery_date", {"order_id": ob if early else oa, "new_date": target})])

    # the delivery is named by its day only; two separate complaints and a certificate
    c, r = w.customer("tool_bydate"), w.rng("tool_bydate")
    fa, fb = r.sample(list(FLAVOURS), 2)
    od1, d1 = order("tool_bydate_a", c, fa, 8, -10, status="delivered")
    od2, d2 = order("tool_bydate_b", c, fb, 8, -3, status="delivered")
    hit, hit_o = r.choice(((od1, d1), (od2, d2)))
    n = r.choice((2, 3))
    add("delivery_by_date", "Die Lieferung nur über ihr Datum finden, zwei Reklamationen und ein Zertifikat",
        f"Guten Tag, hier {c.contact}, {c.name}, Kundennummer {c.number}. Bei der Lieferung vom "
        f"{w.date_long(dt.date.fromisoformat(hit_o['delivery_date']))} waren {n} Kuchen eingedrückt, und ein "
        f"weiterer hatte die falsche Sorte. Bitte nehmen Sie beides getrennt als Reklamation auf. Außerdem "
        f"bräuchten wir Ihr {CERTIFICATES['bio']} per Mail.",
        {od1: d1, od2: d2},
        {"reklamationen": [{"bestellung": hit, "grund": "damaged", "stueck": n},
                           {"bestellung": hit, "grund": "wrong_item", "stueck": 1}],
         "zertifikate": [{"kunde": c.number, "zertifikat": "bio"}]},
        [("list_deliveries", {"customer_number": c.number}),
         ("create_complaint", {"order_id": hit, "reason": "damaged", "quantity": n}),
         ("create_complaint", {"order_id": hit, "reason": "wrong_item", "quantity": 1}),
         ("send_certificate", {"customer_number": c.number, "certificate": "bio"})],
        other=od2 if hit == od1 else od1)
    # cancel one order -- or, if that is no longer possible, bring the other one on the same day. Which of the two
    # happens depends on the first order's status, which only the system knows (drawn per seed).
    c, r = w.customer("tool_else"), w.rng("tool_else")
    fa, fb = r.sample(list(FLAVOURS), 2)
    stuck = r.random() < 0.6
    oa, a = order("tool_else_a", c, fa, 6, 4, status="in_production" if stuck else "open")
    ob, b = order("tool_else_b", c, fb, 4, 10)
    add("cancel_else_move", "Stornieren – und wenn das nicht geht, etwas anderes",
        f"Hallo, {c.contact} von {c.name}. Bitte stornieren Sie die Bestellung {oa}. Falls das nicht mehr geht, soll "
        f"wenigstens die Bestellung {ob} am selben Tag kommen wie {oa}, dann haben wir nur eine Anlieferung. Geht "
        f"die Stornierung durch, bleibt {ob}, wie sie ist.",
        {oa: a, ob: b},
        {"storniert": [] if stuck else [oa],
         "liefertermine": {oa: a["delivery_date"], ob: a["delivery_date"] if stuck else b["delivery_date"]}},
        [("cancel_order", {"order_id": oa})]
        + ([("lookup_order", {"order_id": oa}),
            ("change_delivery_date", {"order_id": ob, "new_date": a["delivery_date"]})] if stuck else []))

    # three deliveries on one day: the earliest on which the van still has room for all of them together
    c, r = w.customer("tool_van"), w.rng("tool_van")
    fl = r.sample(list(FLAVOURS), 3)
    sizes = r.sample((4, 6, 8, 10), 3)
    made = [order(f"tool_van_{i}", c, f, n, d) for i, (f, n, d) in enumerate(zip(fl, sizes, (9, 11, 15)))]
    total = sum(sizes)
    days_ = []                                   # the next delivery days from today + 4, no Sundays
    k = 4
    while len(days_) < 4:
        d = w.today + days(k)
        if d.weekday() != 6:
            days_.append(d)
        k += 1
    good = r.choice((1, 2, 3))                   # which of them is the first with room for all
    room = {d.isoformat(): (total + r.choice((0, 2, 5)) if i == good else
                            (total - r.choice((1, 2, 3)) if i < good else ROOMY))
            for i, d in enumerate(days_)}
    room[days_[0].isoformat()] = max(sizes) + 1  # the first day takes any one of them alone, not all
    target = days_[good].isoformat()
    add("van_capacity", "Drei Lieferungen auf den frühesten Tag mit genug Platz legen",
        f"Guten Tag, {c.name}, Kundennummer {c.number}. Wir möchten unsere drei offenen Lieferungen zusammen an "
        f"einem Tag bekommen – am frühesten Tag ab dem {w.date_long(days_[0])}, an dem im Lieferwagen noch Platz "
        f"für alle drei zusammen ist. Danke! {c.contact}",
        dict(made), {"liefertermine": {k: target for k, _ in made}},
        [("list_orders", {"customer_number": c.number})]
        + [("free_capacity", {"date": d.isoformat()}) for d in days_[:good + 1]]
        + [("change_delivery_date", {"order_id": k, "new_date": target}) for k, _ in made], capacity=room)
    return items
