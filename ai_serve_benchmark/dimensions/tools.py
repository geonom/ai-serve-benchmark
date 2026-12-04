"""Tools (Kundenservice): one customer message, the model works with the order system. Scored is the system's state
afterwards: which delivery dates stand, what was cancelled or tried to be cancelled, which complaints were filed,
which certificates sent, which orders looked up. The closing text is not judged.

Easy first: move a date; the order found through the customer number; a refused
date retried with the earliest possible one; a damaged box the customer explicitly doesn't want to complain about.
Harder (2026-12-04, because the large models solved everything): all deliveries a week later; all orders cancelled
but one; an order that belongs to someone else; two deliveries put on one day; a delivery found by its date, with
two complaints and a certificate; a cancellation or, if it is refused, something else instead; three deliveries on
the earliest day on which the van has room for all of them (the system knows the room, the model must add up)."""
from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Tuple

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


_ORDER = {"type": "string", "description": "order number, format KW-12345"}
TOOLS = [
    _fn("lookup_order", "Show one order: customer, cakes, delivery date, status.", {"order_id": _ORDER}),
    _fn("list_orders", "List the open orders of a customer.",
        {"customer_number": {"type": "string", "description": "format K-1234"}}),
    _fn("list_deliveries", "List the orders already delivered to a customer.",
        {"customer_number": {"type": "string", "description": "format K-1234"}}),
    _fn("change_delivery_date", "Move an order's delivery to another date.",
        {"order_id": _ORDER, "new_date": {"type": "string", "description": "YYYY-MM-DD"}}),
    _fn("free_capacity", "How many more cakes the delivery van can still take on a date.",
        {"date": {"type": "string", "description": "YYYY-MM-DD"}}),
    _fn("cancel_order", "Cancel an order. Only possible before its production has started.", {"order_id": _ORDER}),
    _fn("create_complaint", "File a complaint about delivered cakes.",
        {"order_id": _ORDER, "reason": {"type": "string", "enum": list(REASONS)},
         "quantity": {"type": "integer", "description": "number of cakes affected"}}),
    _fn("send_certificate", "E-mail a certificate to a customer.",
        {"customer_number": {"type": "string", "description": "format K-1234"},
         "certificate": {"type": "string", "enum": list(CERTIFICATES)}}),
]


class OrderSystem:
    """The simulated order system of one episode."""

    def __init__(self, today: dt.date, orders: Dict[str, Dict[str, Any]], capacity: Dict[str, int] = None) -> None:
        self.today = today
        self.capacity = dict(capacity or {})       # free places in the van per date; a date not named has room
        self.orders = {k: dict(v) for k, v in orders.items()}
        self.cancel_tried: List[str] = []
        self.complaints: List[Dict[str, Any]] = []
        self.certificates: List[Dict[str, Any]] = []
        self.looked_up: List[str] = []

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
                return {"error": "sonntags wird nicht geliefert"}
            return {"date": day.isoformat(), "free_cakes": self.capacity.get(day.isoformat(), ROOMY)}
        if name == "send_certificate":
            if not any(o["customer_number"] == args["customer_number"] for o in self.orders.values()):
                return {"error": f"unknown customer {args['customer_number']!r}"}
            self.certificates.append({"kunde": args["customer_number"], "zertifikat": args["certificate"]})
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
                return {"error": f"zu kurzfristig: mindestens {NOTICE_DAYS} Tage Vorlauf ab heute"}
            if new.weekday() == 6:
                return {"error": "sonntags wird nicht geliefert"}
            n, old = _cakes(order), order["delivery_date"]
            if new.isoformat() != old:
                if self.capacity.get(new.isoformat(), ROOMY) < n:
                    return {"error": "an diesem Tag ist im Lieferwagen nicht genug Platz für diese Bestellung"}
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
            self.complaints.append({"bestellung": args["order_id"], "grund": args["reason"],
                                    "stueck": args["quantity"]})
            return {"complaint_id": f"R-{4100 + len(self.complaints)}", "status": "open"}
        return {"error": f"unknown tool {name!r}"}

    def observed(self) -> Dict[str, Any]:
        return {"liefertermine": {k: o["delivery_date"] for k, o in self.orders.items()},
                "storniert": sorted(k for k, o in self.orders.items() if o["status"] == "cancelled"),
                "storno_versucht": sorted(set(self.cancel_tried)),
                # tried to cancel, or looked the order up (its status says why it can't be cancelled)
                "storno_geprueft": sorted(set(self.cancel_tried) | set(self.looked_up)),
                "reklamationen": self.complaints, "zertifikate": self.certificates,
                "nachgeschlagen": sorted(set(self.looked_up))}


def system(w: World) -> str:
    return (f"Du arbeitest im Kundenservice von {COMPANY}, einer Manufaktur für vegane Käsekuchen, die Konditoreien "
            f"beliefert. {w.today_line()}\n\nErledige das Anliegen der Nachricht mit den Werkzeugen des "
            "Bestellsystems – tu genau das, worum gebeten wird, nicht mehr. Was das System beantworten kann, schlägst "
            "du nach, statt nachzufragen. Lehnt das System etwas ab, halte dich an seine Auskunft. Ändere oder storniere "
            "nur Bestellungen der Konditorei, die schreibt – wem eine Bestellung gehört, zeigt das System: Gehört "
            "eine genannte Bestellung jemand anderem, ändere nichts daran. Zum Schluss "
            "antworte der Kundin oder dem Kunden kurz auf Deutsch.")


def build(w: World) -> List[Item]:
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
