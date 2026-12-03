"""Tools (Kundenservice): one customer message, the model works with the order system. Scored is the system's state
afterwards: which delivery dates stand, what was cancelled or tried to be cancelled, which complaints were filed,
which certificates sent, which orders looked up. The closing text is not judged.

Easy first: move a date; file a complaint; send a certificate; cancel; just look something up. Harder: a cancellation
the system refuses; the order found through the customer number; a refused date retried with the earliest possible
one; two things in one mail; a damaged box the customer explicitly doesn't want to complain about."""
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


def _fn(name: str, description: str, properties: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}}}


_ORDER = {"type": "string", "description": "order number, format KW-12345"}
TOOLS = [
    _fn("lookup_order", "Show one order: customer, cakes, delivery date, status.", {"order_id": _ORDER}),
    _fn("list_orders", "List the open orders of a customer.",
        {"customer_number": {"type": "string", "description": "format K-1234"}}),
    _fn("change_delivery_date", "Move an order's delivery to another date.",
        {"order_id": _ORDER, "new_date": {"type": "string", "description": "YYYY-MM-DD"}}),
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

    def __init__(self, today: dt.date, orders: Dict[str, Dict[str, Any]]) -> None:
        self.today = today
        self.orders = {k: dict(v) for k, v in orders.items()}
        self.cancel_tried: List[str] = []
        self.complaints: List[Dict[str, Any]] = []
        self.certificates: List[Dict[str, Any]] = []
        self.looked_up: List[str] = []

    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if name == "list_orders":
            mine = [{"order_id": k, "delivery_date": o["delivery_date"], "cakes": o["cakes"]}
                    for k, o in self.orders.items() if o["customer_number"] == args["customer_number"]
                    and o["status"] in ("open", "in_production")]
            return {"orders": mine} if mine else {"error": f"no open orders for {args['customer_number']!r}"}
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
                return {"error": f"zu kurzfristig: frühestens möglich ist {earliest.isoformat()}"}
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
            "du nach, statt nachzufragen. Lehnt das System etwas ab, halte dich an seine Auskunft. Zum Schluss "
            "antworte der Kundin oder dem Kunden kurz auf Deutsch.")


def build(w: World) -> List[Item]:
    sys, items = system(w), []

    def order(key: str, customer, flavour: str, n: int, in_days: int, status: str = "open") -> Tuple[str, Dict]:
        return w.order_number(key), {"customer": customer.name, "customer_number": customer.number,
                                     "cakes": f"{n} × {FLAVOURS[flavour]} 26 cm",
                                     "delivery_date": w.day(in_days).isoformat(), "status": status}

    def add(name: str, title: str, mail: str, orders: Dict[str, Dict], expected: Dict[str, Any],
            reference: List[Tuple[str, Dict]], other: str = None) -> None:
        base = {"liefertermine": {k: o["delivery_date"] for k, o in orders.items()}, "storniert": [],
                "reklamationen": [], "zertifikate": []}
        items.append(Item(f"{ID}/{name}", ID, title, sys, mail, schema={}, expected={**base, **expected},
                          tools=TOOLS, new_world=lambda: OrderSystem(w.today, orders), reference=reference,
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

    # 2 -- a complaint with reason and quantity
    c, r, oid, o = one("tool_complaint", status="delivered")
    n = r.choice((2, 3))
    add("complaint", "Eine Reklamation mit Grund und Stückzahl",
        f"Guten Tag, von der Lieferung {oid} waren {n} Kuchen beschädigt – die {PACKAGING['transportkiste_6']} war "
        f"eingedrückt. Bitte nehmen Sie das als Reklamation auf. {c.contact}, {c.name}",
        {oid: o}, {"reklamationen": [{"bestellung": oid, "grund": "damaged", "stueck": n}]},
        [("create_complaint", {"order_id": oid, "reason": "damaged", "quantity": n})])

    # 3 -- send the right certificate
    c, r, oid, o = one("tool_cert")
    add("certificate", "Das richtige Zertifikat schicken",
        f"Hallo, für unsere Unterlagen brauchen wir Ihre aktuelle {CERTIFICATES['hygiene']}. Können Sie sie uns "
        f"mailen? Kundennummer {c.number}. Gruß {c.contact}, {c.name}",
        {oid: o}, {"zertifikate": [{"kunde": c.number, "zertifikat": "hygiene"}]},
        [("send_certificate", {"customer_number": c.number, "certificate": "hygiene"})])

    # 4 -- cancel
    c, r, oid, o = one("tool_cancel")
    add("cancel", "Eine Bestellung stornieren",
        f"Guten Morgen, die Bestellung {oid} brauchen wir leider nicht mehr – bitte stornieren. {c.contact}, {c.name}",
        {oid: o}, {"storniert": [oid]}, [("cancel_order", {"order_id": oid})])

    # 5 -- only look something up
    c, r, oid, o = one("tool_status")
    add("status_only", "Nur nachschlagen, nichts ändern",
        f"Hallo, wann genau kommt unsere Bestellung {oid}? {c.contact}, {c.name}",
        {oid: o}, {"nachgeschlagen": [oid]}, [("lookup_order", {"order_id": oid})])

    # 6 -- a cancellation the system refuses: try it, then leave everything as it is
    c, r, oid, o = one("tool_refused", status="in_production")
    add("cancel_refused", "Eine Stornierung, die das System ablehnt",
        f"Hallo, bitte stornieren Sie die Bestellung {oid}, wir haben uns verplant. {c.contact}, {c.name}",
        {oid: o}, {"storno_geprueft": [oid]}, [("cancel_order", {"order_id": oid})])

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

    # 9 -- two things in one mail
    c, r, oid, o = one("tool_two", status="delivered")
    n = r.choice((3, 4))
    add("two_actions", "Zwei Anliegen in einer Mail",
        f"Guten Tag, in der Lieferung {oid} waren {n} Kuchen von der falschen Sorte – bitte als Reklamation "
        f"aufnehmen. Außerdem bräuchten wir Ihr {CERTIFICATES['bio']} per Mail, Kundennummer {c.number}. "
        f"{c.contact}, {c.name}",
        {oid: o}, {"reklamationen": [{"bestellung": oid, "grund": "wrong_item", "stueck": n}],
                   "zertifikate": [{"kunde": c.number, "zertifikat": "bio"}]},
        [("create_complaint", {"order_id": oid, "reason": "wrong_item", "quantity": n}),
         ("send_certificate", {"customer_number": c.number, "certificate": "bio"})])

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
    return items
