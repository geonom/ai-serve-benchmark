# Planning with tools

Task `planning_tools` · department: Dispatch, production · in the quick test · [all tasks](../TASKS.md#planning-with-tools)

The planning cases again, with a checker the model may call: it names the conditions itself and gets back which ones a draft plan breaks.

**What the model gets and gives back:** the planning cases; the model may have a plan checked against conditions it names itself.

## How it is scored

As in planning: the final plan (asked for in the JSON schema at the end) must break none of the case's own conditions. The checker the model may call checks only the conditions the model itself passed to it.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels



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

You can use the checker (check), in at most six rounds with any number of calls per round. After that you get the form in which you answer.
```

### Easy: Four appointments for the new flavour

Case file: [`cases_en/planning/leicht-neue-sorte-vier-termine.case`](../../ai_serve_benchmark/cases_en/planning/leicht-neue-sorte-vier-termine.case). What it tests, in the case's own words: Putting appointments on weekdays when some are only possible on a later day than others.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/planning_tools/leicht-neue-sorte-vier-termine/request.json) (first request).

**User message**

```text
Note from Clare (Product Development)

For the new Poppy Seed & Lemon flavour I need four appointments next week, Monday to Friday:

- Test bake in the development kitchen.
- Tasting with Sales. The cake has to chill right through overnight, so the tasting is on a later day than the test bake.
- Photos for the catalogue. For these too the cake has to be chilled through: on a later day than the test bake.
- Sign-off of the label. That can only happen once the recipe is fixed after the tasting: on a later day than the tasting.


Identifiers for the plan – items: test_bake, tasting, photos, label. Slots: monday, tuesday, wednesday, thursday, friday.
```

<details><summary><b>Tools</b> (check)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "check",
   "description": "Checks a plan against conditions you name and returns which of them it breaks. The plan gives each item a slot. Kinds of condition: at_most (in each of the slots -- if not given: in each one -- the items -- if not given: all of them -- together come to at most count; counts the sizes, otherwise each item as 1) · only_in (the items only in these slots) · not_in (the items never in these slots) · together (the items in the same slot) · apart (no two of the items in the same slot) · later_than (each of the items in a later slot than the item reference; the order is that of slots). Only the conditions named are checked; an item missing from the plan only counts if it is in sizes.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "plan",
     "slots",
     "conditions"
    ],
    "properties": {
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
     },
     "slots": {
      "type": "array",
      "items": {
       "type": "string"
      }
     },
     "sizes": {
      "type": "object",
      "description": "one number per item, e.g. {\"p1\": 2}"
     },
     "conditions": {
      "type": "array",
      "items": {
       "type": "object",
       "additionalProperties": false,
       "required": [
        "kind"
       ],
       "properties": {
        "kind": {
         "type": "string",
         "enum": [
          "at_most",
          "only_in",
          "not_in",
          "together",
          "apart",
          "later_than"
         ]
        },
        "items": {
         "type": "array",
         "items": {
          "type": "string"
         }
        },
        "slots": {
         "type": "array",
         "items": {
          "type": "string"
         }
        },
        "count": {
         "type": "number"
        },
        "reference": {
         "type": "string"
        }
       }
      }
     }
    }
   }
  }
 }
]
```

</details>

After the work with the tools, the answer is asked for in one more request ([`request-answer.json`](files/planning_tools/leicht-neue-sorte-vier-termine/request-answer.json)), ending with:

```text
Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- reasoning (text): your reasoning in brief notes, before you give the plan (not scored)
- plan (list): one entry for each item in the request
  - item (text): the identifier of the item, as the request gives it
  - slot (text): the identifier of the slot this item gets, as the request gives it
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
  "test_bake",
  "tasting",
  "photos",
  "label"
 ],
 "slots": [
  "monday",
  "tuesday",
  "wednesday",
  "thursday",
  "friday"
 ],
 "after": [
  [
   "tasting",
   "test_bake"
  ],
  [
   "photos",
   "test_bake"
  ],
  [
   "label",
   "tasting"
  ]
 ]
}
```

Expected from that: `{"verstoesse": []}`. The case file's `solution` part gives one answer that passes.

### Medium: Oven plan with three temperatures

Case file: [`cases_en/planning/mittel-ofenplan-temperaturen.case`](../../ai_serve_benchmark/cases_en/planning/mittel-ofenplan-temperaturen.case). What it tests, in the case's own words: Putting batches into baking windows: one temperature per window, limited trays, bases before fillings.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/planning_tools/mittel-ofenplan-temperaturen/request.json) (first request).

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

<details><summary><b>Tools</b> (check)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "check",
   "description": "Checks a plan against conditions you name and returns which of them it breaks. The plan gives each item a slot. Kinds of condition: at_most (in each of the slots -- if not given: in each one -- the items -- if not given: all of them -- together come to at most count; counts the sizes, otherwise each item as 1) · only_in (the items only in these slots) · not_in (the items never in these slots) · together (the items in the same slot) · apart (no two of the items in the same slot) · later_than (each of the items in a later slot than the item reference; the order is that of slots). Only the conditions named are checked; an item missing from the plan only counts if it is in sizes.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "plan",
     "slots",
     "conditions"
    ],
    "properties": {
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
     },
     "slots": {
      "type": "array",
      "items": {
       "type": "string"
      }
     },
     "sizes": {
      "type": "object",
      "description": "one number per item, e.g. {\"p1\": 2}"
     },
     "conditions": {
      "type": "array",
      "items": {
       "type": "object",
       "additionalProperties": false,
       "required": [
        "kind"
       ],
       "properties": {
        "kind": {
         "type": "string",
         "enum": [
          "at_most",
          "only_in",
          "not_in",
          "together",
          "apart",
          "later_than"
         ]
        },
        "items": {
         "type": "array",
         "items": {
          "type": "string"
         }
        },
        "slots": {
         "type": "array",
         "items": {
          "type": "string"
         }
        },
        "count": {
         "type": "number"
        },
        "reference": {
         "type": "string"
        }
       }
      }
     }
    }
   }
  }
 }
]
```

</details>

After the work with the tools, the answer is asked for in one more request ([`request-answer.json`](files/planning_tools/mittel-ofenplan-temperaturen/request-answer.json)), ending with:

```text
Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- reasoning (text): your reasoning in brief notes, before you give the plan (not scored)
- plan (list): one entry for each item in the request
  - item (text): the identifier of the item, as the request gives it
  - slot (text): the identifier of the slot this item gets, as the request gives it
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

### Hard: Loading bay plan for seven deliveries

Case file: [`cases_en/planning/schwer-rampenplan-anlieferungen.case`](../../ai_serve_benchmark/cases_en/planning/schwer-rampenplan-anlieferungen.case). What it tests, in the case's own words: Putting deliveries into loading bay windows with driver times, pallet limits, a shared lorry, a separation and an order; two addenda change a pallet count and a driver's time.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/planning_tools/schwer-rampenplan-anlieferungen/request.json) (first request).

**User message**

```text
From: Tom (Warehouse)
Subject: Loading bay plan for the deliveries on Wednesday 26 May

On Wednesday we have five time windows at the loading bay: 07:00, 08:00, 09:00, 10:00 and 11:00. We can handle at most 10 pallets per window. In the 09:00 window the forklift is away for its inspection, so with the pallet truck only 4 pallets are possible. A delivery is unloaded in one window, not split.

Booked in:
| Delivery | Supplier | Goods | Pallets | earliest possible window | latest possible window |
|---|---|---|---|---|---|
| D1 | Kentish Fruit Growers | blueberries, frozen | 6 | 07:00 | 10:00 |
| D2 | Hanse Nut Imports | cashew nuts | 8 | 08:00 | 11:00 |
| D3 | Northern Cartons | single boxes | 5 | 07:00 | 11:00 |
| D4 | Wendover Oil Mill | coconut oil | 4 | 07:00 | 10:00 |
| D5 | Brandt Haulage | dates | 3 | 08:00 | 11:00 |
| D6 | Brandt Haulage | agave syrup | 2 | 08:00 | 11:00 |
| D7 | Sanderson's Mill | oat flakes, certified nut-free | 4 | 07:00 | 08:00 |

Also:
- D5 and D6 come on the same lorry, so in the same window.
- The cashew nuts (D2) and the certified nut-free oat flakes (D7) must not be at the loading bay in the same window.
- The boxes (D3) need the floor space where the coconut oil (D4) is repacked beforehand: D3 goes into a later window than D4.

Addendum from this afternoon:
- Hanse Nut Imports are bringing 10 pallets instead of 8.
- The driver from Kentish Fruit Growers cannot make it before the 09:00 window.

Please assign each delivery to a window.

Identifiers for the plan – items: D1, D2, D3, D4, D5, D6, D7. Slots: 07:00, 08:00, 09:00, 10:00, 11:00.
```

<details><summary><b>Tools</b> (check)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "check",
   "description": "Checks a plan against conditions you name and returns which of them it breaks. The plan gives each item a slot. Kinds of condition: at_most (in each of the slots -- if not given: in each one -- the items -- if not given: all of them -- together come to at most count; counts the sizes, otherwise each item as 1) · only_in (the items only in these slots) · not_in (the items never in these slots) · together (the items in the same slot) · apart (no two of the items in the same slot) · later_than (each of the items in a later slot than the item reference; the order is that of slots). Only the conditions named are checked; an item missing from the plan only counts if it is in sizes.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "plan",
     "slots",
     "conditions"
    ],
    "properties": {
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
     },
     "slots": {
      "type": "array",
      "items": {
       "type": "string"
      }
     },
     "sizes": {
      "type": "object",
      "description": "one number per item, e.g. {\"p1\": 2}"
     },
     "conditions": {
      "type": "array",
      "items": {
       "type": "object",
       "additionalProperties": false,
       "required": [
        "kind"
       ],
       "properties": {
        "kind": {
         "type": "string",
         "enum": [
          "at_most",
          "only_in",
          "not_in",
          "together",
          "apart",
          "later_than"
         ]
        },
        "items": {
         "type": "array",
         "items": {
          "type": "string"
         }
        },
        "slots": {
         "type": "array",
         "items": {
          "type": "string"
         }
        },
        "count": {
         "type": "number"
        },
        "reference": {
         "type": "string"
        }
       }
      }
     }
    }
   }
  }
 }
]
```

</details>

After the work with the tools, the answer is asked for in one more request ([`request-answer.json`](files/planning_tools/schwer-rampenplan-anlieferungen/request-answer.json)), ending with:

```text
Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- reasoning (text): your reasoning in brief notes, before you give the plan (not scored)
- plan (list): one entry for each item in the request
  - item (text): the identifier of the item, as the request gives it
  - slot (text): the identifier of the slot this item gets, as the request gives it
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
  "D1": 6,
  "D2": 10,
  "D3": 5,
  "D4": 4,
  "D5": 3,
  "D6": 2,
  "D7": 4
 },
 "slots": [
  "07:00",
  "08:00",
  "09:00",
  "10:00",
  "11:00"
 ],
 "allowed": {
  "D1": [
   "09:00",
   "10:00"
  ],
  "D2": [
   "08:00",
   "09:00",
   "10:00",
   "11:00"
  ],
  "D4": [
   "07:00",
   "08:00",
   "09:00",
   "10:00"
  ],
  "D5": [
   "08:00",
   "09:00",
   "10:00",
   "11:00"
  ],
  "D6": [
   "08:00",
   "09:00",
   "10:00",
   "11:00"
  ],
  "D7": [
   "07:00",
   "08:00"
  ]
 },
 "capacity": [
  {
   "max": 10
  },
  {
   "slots": [
    "09:00"
   ],
   "max": 4
  }
 ],
 "same": [
  [
   "D5",
   "D6"
  ]
 ],
 "apart": [
  [
   "D2",
   "D7"
  ]
 ],
 "after": [
  [
   "D3",
   "D4"
  ]
 ]
}
```

Expected from that: `{"verstoesse": []}`. The case file's `solution` part gives one answer that passes.
