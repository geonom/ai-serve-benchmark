# Planning

Task `planning` · department: Dispatch, production · in the quick test · [all tasks](../TASKS.md#planning)

Fitting items into slots under conditions (trays per oven window, temperatures, what goes after what) is the planning a small business does every day. Many plans can be right; the conditions decide.

**What the model gets and gives back:** items, slots and conditions → a slot for each item; any plan that breaks no condition is solved.

## How it is scored

The plan itself is not compared with one solution. The case's `check` part holds its conditions; the benchmark works out which of them the plan breaks, and expects that list to be empty. A plan that leaves out an item breaks the condition that every item has a slot.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: five meetings on one day; six orders on one van; four appointments for a new flavour.
- Medium: seven pallets in three cold rooms; nut-free flavours and the deep clean; this oven plan.
- Hard: audits and a maintenance visit with an addendum; a loading bay plan with two addenda; a shift plan after a
  sick note.

All cases: [`cases_en/planning`](../../ai_serve_benchmark/cases_en/planning/) (German: [`cases/planning`](../../ai_serve_benchmark/cases/planning/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

```text
You work in planning at Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a request from within the company in which something has to be allocated: for example orders to delivery days, batches to baking windows, shifts to people, pallets to cold rooms or appointments to days. What is allocated is called an item here; what it is allocated to is called a slot. At the end, the request gives the identifiers of the items and of the slots. Draw up the plan.

Rules:
1. Every item gets exactly one slot. Several items may share a slot, and a slot may stay empty, unless the request says otherwise.
2. Everything the request requires or rules out must be kept to in the plan.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- reasoning (text): your reasoning in brief notes, before you give the plan (not scored)
- plan (list): one entry for each item in the request
  - item (text): the identifier of the item, as the request gives it
  - slot (text): the identifier of the slot this item gets, as the request gives it
```

### Easy: Six orders, one van

Case file: [`cases_en/planning/leicht-lieferwagen-wochenplan.case`](../../ai_serve_benchmark/cases_en/planning/leicht-lieferwagen-wochenplan.case). What it tests, in the case's own words: Spreading orders over five days so that the van is never overloaded on any day.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/planning/leicht-lieferwagen-wochenplan/request.json).

**User message**

```text
From: Harry (Sales)
Subject: Deliveries in the week of 31 May to 4 June

Hi,

we have six orders for next week. The customers take deliveries on every day from Monday to Friday, no preferences there.

| Order | Customer | Cakes |
|---|---|---|
| WC-4101 | Albright Patisserie, Stockport | 18 |
| WC-4102 | Starfish Café, Altrincham | 12 |
| WC-4103 | Winkworth Cake House, Macclesfield | 24 |
| WC-4104 | Marten's Bakehouse, Sale | 9 |
| WC-4105 | Lime Tree Café, Wilmslow | 15 |
| WC-4106 | Bhatti Patisserie, Bolton | 20 |

The van goes out once every day and holds at most 40 cakes. An order is not split over two days.

Please set the delivery day for each order.

Identifiers for the plan – items: the order numbers (WC-4101 to WC-4106). Slots: monday, tuesday, wednesday, thursday, friday.
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "reasoning",
  "plan"
 ],
 "properties": {
  "reasoning": {
   "type": "string"
  },
  "plan": {
   "type": "array",
   "items": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "item",
     "slot"
    ],
    "properties": {
     "item": {
      "type": "string"
     },
     "slot": {
      "type": "string"
     }
    }
   }
  }
 }
}
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (the conditions; the plan must break none of them):

```json
{
 "things": {
  "WC-4101": 18,
  "WC-4102": 12,
  "WC-4103": 24,
  "WC-4104": 9,
  "WC-4105": 15,
  "WC-4106": 20
 },
 "slots": [
  "monday",
  "tuesday",
  "wednesday",
  "thursday",
  "friday"
 ],
 "capacity": [
  {
   "max": 40
  }
 ]
}
```

Expected from that: `{"verstoesse": []}`. The case file's `solution` part gives one answer that passes.

### Medium: Oven plan with three temperatures

Case file: [`cases_en/planning/mittel-ofenplan-temperaturen.case`](../../ai_serve_benchmark/cases_en/planning/mittel-ofenplan-temperaturen.case). What it tests, in the case's own words: Putting batches into baking windows: one temperature per window, limited trays, bases before fillings.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/planning/mittel-ofenplan-temperaturen/request.json).

**User message**

```text
Note from the bakehouse manager – oven plan for tomorrow, Tuesday 25 May

Tomorrow the deck oven has five baking windows: 06:00, 07:30, 09:00, 10:30 and 12:00. At most 8 trays fit into one window. In a window the oven runs at one single temperature, so batches with different temperatures cannot go into the same window. A batch is not split across two windows.

Batches:
- B1: shortcrust bases, 160 °C, 4 trays
- B2: shortcrust bases, gluten-free, 160 °C, 3 trays
- C1: Classic cheesecake, 150 °C, 5 trays. Is filled onto the bases from B1 and so goes into a later window than B1.
- C2: Blueberry cheesecake, 150 °C, 4 trays. Is filled onto the bases from B2, so into a later window than B2.
- C3: Lemon cheesecake, 150 °C, 3 trays. Its bases are from today.
- S1: streusel, 180 °C, 2 trays
- O1: oat biscuits for the biscuit bases for the day after tomorrow, 180 °C, 3 trays

Please assign each batch to a window.

Identifiers for the plan – items: B1, B2, C1, C2, C3, S1, O1. Slots: 06:00, 07:30, 09:00, 10:30, 12:00.
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "reasoning",
  "plan"
 ],
 "properties": {
  "reasoning": {
   "type": "string"
  },
  "plan": {
   "type": "array",
   "items": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "item",
     "slot"
    ],
    "properties": {
     "item": {
      "type": "string"
     },
     "slot": {
      "type": "string"
     }
    }
   }
  }
 }
}
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (the conditions; the plan must break none of them):

```json
{
 "things": {
  "B1": 4,
  "B2": 3,
  "C1": 5,
  "C2": 4,
  "C3": 3,
  "S1": 2,
  "O1": 3
 },
 "slots": [
  "06:00",
  "07:30",
  "09:00",
  "10:30",
  "12:00"
 ],
 "capacity": [
  {
   "max": 8
  }
 ],
 "apart": [
  [
   [
    "B1",
    "B2"
   ],
   [
    "C1",
    "C2",
    "C3"
   ],
   [
    "S1",
    "O1"
   ]
  ]
 ],
 "after": [
  [
   "C1",
   "B1"
  ],
  [
   "C2",
   "B2"
  ]
 ]
}
```

Expected from that: `{"verstoesse": []}`. The case file's `solution` part gives one answer that passes.

### Hard: Shift plan after a sick note

Case file: [`cases_en/planning/schwer-schichtplan-krankmeldung.case`](../../ai_serve_benchmark/cases_en/planning/schwer-schichtplan-krankmeldung.case). What it tests, in the case's own words: Staffing shifts with absences, a rest period after the late shift and a limit per person; an addendum changes who is away when.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/planning/schwer-schichtplan-krankmeldung/request.json).

**User message**

```text
From: Mr Bradshaw (Head of Packing)
Subject: Shift plan, packing, Monday 31 May to Thursday 3 June

In packing next week, from Monday to Thursday, an early shift and a late shift have to be staffed every day, each shift with one person. Available are Ayesha, Ben, Chloe and Darius.

What applies:
- Nobody works both shifts on one day.
- Anyone who has had a late shift does not do an early shift the following day.
- Nobody works more than two shifts in these four days.
- Ben is on holiday on Monday and Tuesday.
- Chloe does no late shifts because of childcare.
- Darius is at college on Wednesday.

Addendum from lunchtime today: Ayesha has called in sick up to and including Tuesday. Ben has given up his Tuesday off to cover, so his holiday is now only on Monday.

Please assign one person to each shift.

Identifiers for the plan – items (the shifts): mon-early, mon-late, tue-early, tue-late, wed-early, wed-late, thu-early, thu-late. Slots (the people): ayesha, ben, chloe, darius.
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "reasoning",
  "plan"
 ],
 "properties": {
  "reasoning": {
   "type": "string"
  },
  "plan": {
   "type": "array",
   "items": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "item",
     "slot"
    ],
    "properties": {
     "item": {
      "type": "string"
     },
     "slot": {
      "type": "string"
     }
    }
   }
  }
 }
}
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (the conditions; the plan must break none of them):

```json
{
 "things": [
  "mon-early",
  "mon-late",
  "tue-early",
  "tue-late",
  "wed-early",
  "wed-late",
  "thu-early",
  "thu-late"
 ],
 "slots": [
  "ayesha",
  "ben",
  "chloe",
  "darius"
 ],
 "apart": [
  [
   "mon-early",
   "mon-late"
  ],
  [
   "tue-early",
   "tue-late"
  ],
  [
   "wed-early",
   "wed-late"
  ],
  [
   "thu-early",
   "thu-late"
  ],
  [
   "mon-late",
   "tue-early"
  ],
  [
   "tue-late",
   "wed-early"
  ],
  [
   "wed-late",
   "thu-early"
  ]
 ],
 "capacity": [
  {
   "max": 2
  }
 ],
 "closed": [
  {
   "things": [
    "mon-early",
    "mon-late",
    "tue-early",
    "tue-late"
   ],
   "slots": [
    "ayesha"
   ]
  },
  {
   "things": [
    "mon-early",
    "mon-late"
   ],
   "slots": [
    "ben"
   ]
  },
  {
   "things": [
    "mon-late",
    "tue-late",
    "wed-late",
    "thu-late"
   ],
   "slots": [
    "chloe"
   ]
  },
  {
   "things": [
    "wed-early",
    "wed-late"
   ],
   "slots": [
    "darius"
   ]
  }
 ]
}
```

Expected from that: `{"verstoesse": []}`. The case file's `solution` part gives one answer that passes.
