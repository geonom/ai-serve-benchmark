"""Planning next week's deliveries (Vertrieb, Versand): every order gets a weekday so that all conditions hold.
ONE task on three levels (owner, 2026-12-04: few tasks, clearly different in difficulty; no handholding).

There is no single right answer: every plan that breaks no condition is solved. The answer is judged by what it
does -- derive() checks the plan against the conditions of its level and lists what it breaks; expected is an
empty list. The reference is one plan that holds on every level.

_sheet() knows six additions (its depth), each keeping everything before it:

  1  the orders with pieces and the days between which each may be delivered; how many cakes fit a day
  2  + some shops are closed on one weekday
  3  + two tours, each only on some days; a shop's town decides its tour
  4  + on one day less fits than on the others
  5  + two orders that must go together, and one that must come later than another
  6  + two notes that change the table: an order grew or shrank, a shop takes its order only from a later day on

Putting every order on its first possible day never works, nor does the last possible day. The benchmark runs
DEPTHS."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from ai_serve_benchmark.item import Item, ladder
from ai_serve_benchmark.world import COMPANY, World

ID = "planning"
TITLE = "Lieferungen planen"
SAMPLING_TASK = "reasoning"

DEPTHS = (1, 3, 6)        # from a run of all six depths, 2026-12-05
STEPS = ("leicht: Bestellungen mit Stückzahl und Lieferfenster, dazu eine Obergrenze je Tag",
         "mittel: dazu Ruhetage einzelner Kunden und zwei Touren, die nur an bestimmten Tagen fahren",
         "schwer: dazu ein Tag mit weniger Platz, Bestellungen, die zusammen oder nacheinander gehen müssen, und "
         "zwei Nachträge, die die Tabelle ändern")

DAYS = ("montag", "dienstag", "mittwoch", "donnerstag", "freitag")
DAY_WORDS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag")
N_ORDERS = 8


def _obj(**props: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


# ueberlegung comes first and is not scored: with thinking off a model has nowhere else to try a plan out
SCHEMA = _obj(ueberlegung={"type": "string"},
              plan={"type": "array", "items": _obj(bestellung={"type": "string"},
                                                   tag={"type": "string", "enum": list(DAYS)})})


def system(w: World) -> str:
    return (f"Du arbeitest im Versand von {COMPANY}, einer Manufaktur für vegane Käsekuchen. {w.today_line()}\n\n"
            "Plane die Auslieferungen der nächsten Woche: Jede Bestellung bekommt genau einen Liefertag von Montag "
            "bis Freitag, und alles, was im Blatt steht, muss eingehalten sein. Antworte nur mit dem JSON-Objekt.")


def _case(w: World, seed: int) -> Dict[str, Any]:
    """The week of run `seed`, drawn until it has what every level needs: a hidden plan that holds everywhere,
    while the first-possible-day plan and the last-possible-day plan both overfill a day."""
    for attempt in range(400):
        r = w.rng(f"plan_case:{seed}:{attempt}")
        shops = r.sample(w.customers, 6)
        tour_of = {c.name: ("Nord" if i % 2 == 0 else "Süd") for i, c in enumerate(shops)}
        tour_days = {"Nord": sorted(r.sample(range(5), 3)), "Süd": sorted(r.sample(range(5), 3))}
        if set(tour_days["Nord"]) | set(tour_days["Süd"]) != set(range(5)) or tour_days["Nord"] == tour_days["Süd"]:
            continue
        numbers = [f"KW-{n}" for n in r.sample(range(10000, 100000), N_ORDERS)]
        # two shops order twice: one pair goes together, the other one after the other
        owners = [shops[0], shops[0], shops[1], shops[1]] + [shops[2 + i % 4] for i in range(N_ORDERS - 4)]
        orders = []
        for i, (number, shop) in enumerate(zip(numbers, owners)):
            day = r.choice(tour_days[tour_of[shop.name]])
            orders.append({"nr": number, "shop": shop, "pieces": r.randrange(6, 31), "day": day})
        orders[1]["day"] = orders[0]["day"]                                 # together
        later_days = [d for d in tour_days[tour_of[shops[1].name]]]
        if len(later_days) < 2:
            continue
        orders[2]["day"], orders[3]["day"] = later_days[0], r.choice(later_days[1:])       # one after the other
        for o in orders:                        # the window around the hidden day, at least two days wide
            first = max(0, o["day"] - r.randrange(0, 3))
            last = min(4, o["day"] + r.randrange(0, 3))
            if first == last:
                first, last = (first - 1, last) if first > 0 else (first, last + 1)
            o["first"], o["last"] = first, last
        load = [sum(o["pieces"] for o in orders if o["day"] == d) for d in range(5)]
        cap = max(load) + r.randrange(0, 4)
        low_day = min(range(5), key=lambda d: (load[d], d))
        low_cap = load[low_day] + r.randrange(0, 3)
        if low_cap >= cap - 5 or low_cap < 6:
            continue
        # a closed day per shop: inside the window of one of its orders, never the hidden day of any of them
        closed: Dict[str, int] = {}
        for shop in r.sample(shops, 4):
            mine = [o for o in orders if o["shop"] is shop]
            free = sorted({d for o in mine for d in range(o["first"], o["last"] + 1)} - {o["day"] for o in mine})
            if free:
                closed[shop.name] = r.choice(free)
        if len(closed) < 3:
            continue
        # the two notes of the deepest level: one order's pieces as the table shows them, one window's late start
        grown = r.choice(orders[4:])
        table_pieces = max(4, grown["pieces"] + r.choice((-6, -4, 4, 6)))
        late = next((o for o in r.sample(orders[4:], len(orders) - 4)
                     if o is not grown and o["day"] > o["first"]), None)
        if late is None:
            continue
        case = {"orders": orders, "cap": cap, "low_day": low_day, "low_cap": low_cap, "closed": closed,
                "tour_of": tour_of, "tour_days": tour_days, "together": (orders[0]["nr"], orders[1]["nr"]),
                "after": (orders[3]["nr"], orders[2]["nr"]),       # (later, earlier)
                "grown": grown["nr"], "table_pieces": table_pieces, "late": late["nr"], "late_first": late["day"],
                "shown": r.sample(range(N_ORDERS), N_ORDERS)}
        hidden = {o["nr"]: DAYS[o["day"]] for o in orders}
        if any(violations(case, depth, hidden) for depth in range(1, 7)):
            continue
        # no plan by rote: each order on its first possible day, or on its last, overfills a day on every level
        if all(violations(case, 1, {o["nr"]: DAYS[o[edge]] for o in orders}) for edge in ("first", "last")):
            return case
    raise RuntimeError(f"no week found for run {seed}")


def violations(case: Dict[str, Any], depth: int, plan: Dict[str, Optional[str]],
               listed: Optional[List[Tuple[str, str]]] = None) -> List[str]:
    """What a plan breaks on a level, in words. `listed` are the answer's entries as given (for doubles and
    unknown numbers); `plan` maps an order number to its day."""
    out: List[str] = []
    orders = {o["nr"]: o for o in case["orders"]}
    if listed is not None:
        seen: Dict[str, int] = {}
        for nr, _ in listed:
            seen[nr] = seen.get(nr, 0) + 1
        out += [f"{nr} steht {n}-mal im Plan" for nr, n in seen.items() if n > 1 and nr in orders]
        out += [f"{nr} ist keine Bestellung des Blatts" for nr in seen if nr not in orders]
    load = [0] * 5
    for nr, o in orders.items():
        day = plan.get(nr)
        if day not in DAYS:
            out.append(f"{nr} hat keinen Liefertag")
            continue
        d = DAYS.index(day)
        load[d] += o["pieces"]
        first = case["late_first"] if depth >= 6 and nr == case["late"] else o["first"]
        if d < first:
            out.append(f"{nr} am {DAY_WORDS[d]}: vor dem ersten möglichen Tag")
        if d > o["last"]:
            out.append(f"{nr} am {DAY_WORDS[d]}: nach dem letzten möglichen Tag")
        if depth >= 2 and case["closed"].get(o["shop"].name) == d:
            out.append(f"{nr} am {DAY_WORDS[d]}: Ruhetag des Kunden")
        if depth >= 3 and d not in case["tour_days"][case["tour_of"][o["shop"].name]]:
            out.append(f"{nr} am {DAY_WORDS[d]}: an dem Tag fährt die Tour nicht")
    for d in range(5):
        limit = case["low_cap"] if depth >= 4 and d == case["low_day"] else case["cap"]
        if load[d] > limit:
            out.append(f"{DAY_WORDS[d]}: {load[d]} Kuchen, höchstens {limit}")
    if depth >= 5:
        a, b = case["together"]
        if plan.get(a) in DAYS and plan.get(b) in DAYS and plan[a] != plan[b]:
            out.append(f"{a} und {b} gehen nicht am selben Tag")
        later, earlier = case["after"]
        if plan.get(later) in DAYS and plan.get(earlier) in DAYS and DAYS.index(plan[later]) <= DAYS.index(plan[earlier]):
            out.append(f"{later} kommt nicht nach {earlier}")
    return out


def _sheet(w: World, seed: int, depth: int) -> str:
    c = _case(w, seed)
    by_nr = {o["nr"]: o for o in c["orders"]}
    rows = []
    for i in c["shown"]:
        o = c["orders"][i]
        pieces = c["table_pieces"] if depth >= 6 and o["nr"] == c["grown"] else o["pieces"]
        rows.append(f"| {o['nr']} | {o['shop'].name}, {o['shop'].city} | {pieces} | {DAY_WORDS[o['first']]} | "
                    f"{DAY_WORDS[o['last']]} |")
    parts = ["Bestellungen für die nächste Woche:\n| Bestellung | Kunde | Stück | frühestens | spätestens |\n"
             "|---|---|---|---|---|\n" + "\n".join(rows)]
    limit = f"Der Lieferwagen fasst je Tag höchstens {c['cap']} Kuchen."
    if depth >= 4:
        limit += (f" Am {DAY_WORDS[c['low_day']]} fährt der kleine Wagen, weil der große in der Werkstatt ist: "
                  f"höchstens {c['low_cap']} Kuchen.")
    parts.append(limit)
    if depth >= 2:
        parts.append("Ruhetage der Kunden (keine Annahme):\n" + "\n".join(
            f"- {name}: {DAY_WORDS[d]}" for name, d in c["closed"].items()))
    if depth >= 3:
        towns = {t: sorted({o["shop"].city for o in c["orders"] if c["tour_of"][o["shop"].name] == t})
                 for t in ("Nord", "Süd")}
        parts.append("Touren:\n" + "\n".join(
            f"- {t}tour ({', '.join(towns[t])}): fährt {', '.join(DAY_WORDS[d] for d in c['tour_days'][t])}"
            for t in ("Nord", "Süd")))
    if depth >= 5:
        a, b = c["together"]
        later, earlier = c["after"]
        parts.append(f"Vom Vertrieb:\n- {a} und {b} sind für dieselbe Feier und gehen in einer Lieferung.\n"
                     f"- {later} ist die Nachbestellung zu {earlier} und kommt an einem späteren Tag als diese.")
    if depth >= 6:
        grown, late = by_nr[c["grown"]], by_nr[c["late"]]
        parts.append(f"Nachträge von heute:\n- {grown['shop'].name} hat {c['grown']} auf {grown['pieces']} Stück "
                     f"geändert.\n- {late['shop'].name} kann {c['late']} erst ab {DAY_WORDS[c['late_first']]} "
                     f"annehmen.")
    parts.append("Lege für jede Bestellung den Liefertag fest.")
    return "\n\n".join(parts)


def reference(w: World, seed: int) -> Dict[str, Any]:
    c = _case(w, seed)
    return {"ueberlegung": "(Musterlösung ohne Überlegung)",
            "plan": [{"bestellung": o["nr"], "tag": DAYS[o["day"]]} for o in c["orders"]]}


def build(w: World) -> List[Item]:
    sys = system(w)

    def make(seed: int, depth: int) -> Item:
        case = _case(w, seed)

        def derive(answer: Dict[str, Any]) -> Dict[str, Any]:
            listed = [(str(e.get("bestellung", "")).strip().upper(), e.get("tag")) for e in answer.get("plan") or []
                      if isinstance(e, dict)]
            return {"verstoesse": violations(case, depth, dict(listed), listed)}
        return Item("", ID, "", sys, _sheet(w, seed, depth), SCHEMA, {"verstoesse": []}, derive=derive,
                    reference=reference(w, seed))
    return ladder(ID, STEPS, DEPTHS, make)


# ---- hand-written cases (cases/planning/*.case): one checker for every planning situation ----

def _key(value: Any) -> str:
    return str(value).strip().casefold()


def _group(value: Any) -> List[str]:
    return [_key(v) for v in (value if isinstance(value, list) else [value])]


def case_derive(check: Dict[str, Any]):
    """The checker of a hand-written case: `check` holds the conditions of the request, the returned
    derive(answer) lists what the answer's plan breaks as {"verstoesse": [...]} (empty = solved).

    The answer is {"ueberlegung": text, "plan": [{"posten": id, "platz": id}, ...]}: every thing ("Posten": an
    order, a batch, a shift, a pallet ...) gets exactly one slot ("Platz": a day, an oven window, a person, a
    cold-store bay ...). Ids are compared without regard to case and outer blanks. A thing that is missing,
    planned more than once, unknown, or put into an unknown slot is a violation.

    `check` (only "things" and "slots" are needed, every other key is one kind of condition):

      things     {"id": size, ...} or ["id", ...] (size 1): what is planned
      slots      ["id", ...]: where it may go, in their order (the order counts for after / not_after)
      allowed    {"thing": ["slot", ...]}: this thing only into these slots (a thing not named: any slot)
      closed     [{"things": [...], "slots": [...]}]: none of these things into any of these slots
      capacity   [{"max": n, "slots": [...], "things": [...]}]: in each of these slots (left out: every slot)
                 the sizes of these things (left out: all things) sum to at most n
      same       [["a", "b", ...]]: these things share one slot
      apart      [["a", "b", ["c", "d"], ...]]: an entry is a list of groups (a group = one id or a list of
                 ids); things of different groups never share a slot. ["a", "b", "c"]: no two of them together
      after      [["later", "earlier"]]: the first thing lies in a strictly later slot than the second
      not_after  [{"things": [...], "after": [...], "unless_between": "c"}]: none of `things` lies in the same
                 slot as or a later slot than one of `after` -- unless thing c lies strictly between the two
                 (without "unless_between": never)
    """
    things_in = check["things"]
    sizes = ({_key(k): v for k, v in things_in.items()} if isinstance(things_in, dict)
             else {_key(k): 1 for k in things_in})
    slots = [_key(s) for s in check["slots"]]
    pos = {s: i for i, s in enumerate(slots)}
    allowed = {_key(k): _group(v) for k, v in (check.get("allowed") or {}).items()}
    closed = [(_group(c["things"]), _group(c["slots"])) for c in check.get("closed") or []]
    capacity = [(c["max"], _group(c["slots"]) if "slots" in c else slots,
                 _group(c["things"]) if "things" in c else list(sizes)) for c in check.get("capacity") or []]
    same = [_group(g) for g in check.get("same") or []]
    apart = [[_group(g) for g in entry] for entry in check.get("apart") or []]
    after = [(_key(a), _key(b)) for a, b in check.get("after") or []]
    not_after = [(_group(c["things"]), _group(c["after"]),
                  _key(c["unless_between"]) if c.get("unless_between") is not None else None)
                 for c in check.get("not_after") or []]

    def derive(answer: Dict[str, Any]) -> Dict[str, Any]:
        out: List[str] = []
        entries = answer.get("plan") if isinstance(answer, dict) else None
        listed = [(_key(e.get("posten", "")), _key(e.get("platz", "")))
                  for e in (entries if isinstance(entries, list) else []) if isinstance(e, dict)]
        count: Dict[str, int] = {}
        for thing, _ in listed:
            count[thing] = count.get(thing, 0) + 1
        out += [f"{t} steht {n}-mal im Plan" for t, n in count.items() if n > 1 and t in sizes]
        out += [f"{t or '(leer)'} ist kein Posten der Anfrage" for t in count if t not in sizes]
        plan: Dict[str, str] = {}
        given = dict(listed)
        for thing in sizes:
            if thing not in given:
                out.append(f"{thing} fehlt im Plan")
            elif given[thing] not in pos:
                out.append(f"{thing}: den Platz {given[thing] or '(leer)'} gibt es nicht")
            else:
                plan[thing] = given[thing]
        for thing, slot in plan.items():
            if thing in allowed and slot not in allowed[thing]:
                out.append(f"{thing} auf {slot}: dort nicht möglich")
            if any(thing in ts and slot in ss for ts, ss in closed):
                out.append(f"{thing} auf {slot}: dort ausgeschlossen")
        for limit, in_slots, of_things in capacity:
            for slot in in_slots:
                load = sum(sizes[t] for t in of_things if plan.get(t) == slot)
                if load > limit:
                    out.append(f"{slot}: {load} belegt, höchstens {limit}")
        for group in same:
            placed = [t for t in group if t in plan]
            if len({plan[t] for t in placed}) > 1:
                out.append(f"{' und '.join(placed)} liegen nicht auf demselben Platz")
        for groups in apart:
            for i, group in enumerate(groups):
                others = [t for g in groups[i + 1:] for t in g if t in plan]
                out += [f"{a} und {b} liegen beide auf {plan[a]}" for a in group if a in plan
                        for b in others if plan[a] == plan[b]]
        for later, earlier in after:
            if later in plan and earlier in plan and pos[plan[later]] <= pos[plan[earlier]]:
                out.append(f"{later} liegt nicht nach {earlier}")
        for group, firsts, between in not_after:
            for thing in group:
                for first in firsts:
                    if thing not in plan or first not in plan or pos[plan[thing]] < pos[plan[first]]:
                        continue
                    if between in plan and pos[plan[first]] < pos[plan[between]] < pos[plan[thing]]:
                        continue
                    out.append(f"{thing} liegt nicht vor {first}"
                               + (f", und {between} liegt nicht dazwischen" if between else ""))
        return {"verstoesse": out}
    return derive
