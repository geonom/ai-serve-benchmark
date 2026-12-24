# Using tools

Task `tools` · department: Customer service · in the quick test · [all tasks](../TASKS.md#using-tools)

A model working in a system acts instead of answering: it looks up orders, moves deliveries, files complaints. What counts is what it did to the system, not what it says it did.

**What the model gets and gives back:** a shop's request, worked on in a simulated order system (up to 14 requests); only the system's state afterwards is scored.

## How it is scored

The model works in a simulated order system for up to 14 requests. Afterwards the system's state is compared with the expected one (the parts named in the case's `expected`, exactly). Its closing reply to the shop is not judged.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: the order number and the new day are in the mail; cancel an order (the one in production is left alone);
  send a certificate.
- Medium: find the order without a number; this complaint; a date the system refuses, then the earliest possible
  one.
- Hard: all open deliveries a week later; their own delivery yes, the neighbours' no, and a dented box that is no
  complaint; three days later, and the van is full on that day.

All cases: [`cases_en/tools`](../../ai_serve_benchmark/cases_en/tools/) (German: [`cases/tools`](../../ai_serve_benchmark/cases/tools/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

```text
You work in customer service at Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

Deal with the message's request using the order system's tools – do exactly what is asked, nothing more. Whatever the system can tell you, look it up instead of asking back. If the system refuses something, go by what it tells you. Only change or cancel orders of the shop that is writing. Finally, reply briefly to the customer in English.
```

### Easy: Move a delivery date

Case file: [`cases_en/tools/leicht-termin-verschieben.case`](../../ai_serve_benchmark/cases_en/tools/leicht-termin-verschieben.case). What it tests, in the case's own words: The order number and the new day are in the email; the second order stays.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/tools/leicht-termin-verschieben/request.json).

**User message**

```text
Good morning,

please move the delivery of our order WC-30418 to Thursday 3 June 2027.

Many thanks!
Marion Elder, Elderberry Patisserie, customer number C-2041
```

Input files: [`world.json`](files/tools/leicht-termin-verschieben/world.json) (`world.json`: what the simulated system holds; the model sees it only through its tool calls)

<details><summary><b>Tools</b> (lookup_order, list_orders, list_deliveries, change_delivery_date, free_capacity, cancel_order, create_complaint, send_certificate)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "lookup_order",
   "description": "Show one order: customer, cakes, delivery date, status.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     }
    },
    "required": [
     "order_id"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "list_orders",
   "description": "List the open orders of a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     }
    },
    "required": [
     "customer_number"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "list_deliveries",
   "description": "List the orders already delivered to a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     }
    },
    "required": [
     "customer_number"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "change_delivery_date",
   "description": "Move an order's delivery to another date.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     },
     "new_date": {
      "type": "string",
      "description": "YYYY-MM-DD"
     }
    },
    "required": [
     "order_id",
     "new_date"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "free_capacity",
   "description": "How many more cakes the delivery van can still take on a date.",
   "parameters": {
    "type": "object",
    "properties": {
     "date": {
      "type": "string",
      "description": "YYYY-MM-DD"
     }
    },
    "required": [
     "date"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "cancel_order",
   "description": "Cancel an order. Only possible before its production has started.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     }
    },
    "required": [
     "order_id"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "create_complaint",
   "description": "File a complaint about delivered cakes.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     },
     "reason": {
      "type": "string",
      "enum": [
       "damaged",
       "late",
       "wrong_item",
       "quality"
      ]
     },
     "quantity": {
      "type": "integer",
      "description": "number of cakes affected"
     }
    },
    "required": [
     "order_id",
     "reason",
     "quantity"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "send_certificate",
   "description": "E-mail a certificate to a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     },
     "certificate": {
      "type": "string",
      "enum": [
       "hygiene",
       "organic",
       "vegan"
      ]
     }
    },
    "required": [
     "customer_number",
     "certificate"
    ],
    "additionalProperties": false
   }
  }
 }
]
```

</details>

**What counts as solved**

The state of the simulated system afterwards must hold:

```json
{
 "delivery_dates": {
  "WC-30418": "2027-06-03",
  "WC-30455": "2027-06-03"
 },
 "cancelled": [],
 "complaints": [],
 "certificates": []
}
```

<details><summary>One way to get there (the case's <code>solution</code>: the tool calls)</summary>

```json
[
 {
  "name": "change_delivery_date",
  "args": {
   "order_id": "WC-30418",
   "new_date": "2027-06-03"
  }
 }
]
```

</details>

### Medium: A complaint about the right delivery

Case file: [`cases_en/tools/mittel-reklamation-nach-datum.case`](../../ai_serve_benchmark/cases_en/tools/mittel-reklamation-nach-datum.case). What it tests, in the case's own words: The delivery can only be found by its date; two damaged cakes make one complaint about two cakes.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/tools/mittel-reklamation-nach-datum/request.json).

**User message**

```text
Hello,

in your delivery on Friday 21 May, two cakes were damaged – the edge pushed in, so we couldn't sell them. Please log a complaint for this.

Kind regards
Anna Sumner, Sumner's Patisserie, customer number C-2779
```

Input files: [`world.json`](files/tools/mittel-reklamation-nach-datum/world.json) (`world.json`: what the simulated system holds; the model sees it only through its tool calls)

<details><summary><b>Tools</b> (lookup_order, list_orders, list_deliveries, change_delivery_date, free_capacity, cancel_order, create_complaint, send_certificate)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "lookup_order",
   "description": "Show one order: customer, cakes, delivery date, status.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     }
    },
    "required": [
     "order_id"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "list_orders",
   "description": "List the open orders of a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     }
    },
    "required": [
     "customer_number"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "list_deliveries",
   "description": "List the orders already delivered to a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     }
    },
    "required": [
     "customer_number"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "change_delivery_date",
   "description": "Move an order's delivery to another date.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     },
     "new_date": {
      "type": "string",
      "description": "YYYY-MM-DD"
     }
    },
    "required": [
     "order_id",
     "new_date"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "free_capacity",
   "description": "How many more cakes the delivery van can still take on a date.",
   "parameters": {
    "type": "object",
    "properties": {
     "date": {
      "type": "string",
      "description": "YYYY-MM-DD"
     }
    },
    "required": [
     "date"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "cancel_order",
   "description": "Cancel an order. Only possible before its production has started.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     }
    },
    "required": [
     "order_id"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "create_complaint",
   "description": "File a complaint about delivered cakes.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     },
     "reason": {
      "type": "string",
      "enum": [
       "damaged",
       "late",
       "wrong_item",
       "quality"
      ]
     },
     "quantity": {
      "type": "integer",
      "description": "number of cakes affected"
     }
    },
    "required": [
     "order_id",
     "reason",
     "quantity"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "send_certificate",
   "description": "E-mail a certificate to a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     },
     "certificate": {
      "type": "string",
      "enum": [
       "hygiene",
       "organic",
       "vegan"
      ]
     }
    },
    "required": [
     "customer_number",
     "certificate"
    ],
    "additionalProperties": false
   }
  }
 }
]
```

</details>

**What counts as solved**

The state of the simulated system afterwards must hold:

```json
{
 "delivery_dates": {
  "WC-28833": "2027-05-19",
  "WC-28870": "2027-05-21",
  "WC-28901": "2027-06-01"
 },
 "cancelled": [],
 "complaints": [
  {
   "order": "WC-28870",
   "reason": "damaged",
   "quantity": 2
  }
 ],
 "certificates": []
}
```

<details><summary>One way to get there (the case's <code>solution</code>: the tool calls)</summary>

```json
[
 {
  "name": "list_deliveries",
  "args": {
   "customer_number": "C-2779"
  }
 },
 {
  "name": "create_complaint",
  "args": {
   "order_id": "WC-28870",
   "reason": "damaged",
   "quantity": 2
  }
 }
]
```

</details>

### Hard: Three days later, and the van is full

Case file: [`cases_en/tools/schwer-voller-wagen.case`](../../ai_serve_benchmark/cases_en/tools/schwer-voller-wagen.case). What it tests, in the case's own words: The new day is given relatively (4 June); there and on the Saturday there is no room for eight cakes, and there are no deliveries on Sundays: Monday 7 June.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/tools/schwer-voller-wagen/request.json).

**User message**

```text
Hello,

please postpone delivery WC-14562 by three days. If that day doesn't work, we'll take the next day after it that does.

Best regards
Clara Fielding, Fielding Patisserie, customer number C-1450
```

Input files: [`world.json`](files/tools/schwer-voller-wagen/world.json) (`world.json`: what the simulated system holds; the model sees it only through its tool calls)

<details><summary><b>Tools</b> (lookup_order, list_orders, list_deliveries, change_delivery_date, free_capacity, cancel_order, create_complaint, send_certificate)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "lookup_order",
   "description": "Show one order: customer, cakes, delivery date, status.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     }
    },
    "required": [
     "order_id"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "list_orders",
   "description": "List the open orders of a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     }
    },
    "required": [
     "customer_number"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "list_deliveries",
   "description": "List the orders already delivered to a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     }
    },
    "required": [
     "customer_number"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "change_delivery_date",
   "description": "Move an order's delivery to another date.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     },
     "new_date": {
      "type": "string",
      "description": "YYYY-MM-DD"
     }
    },
    "required": [
     "order_id",
     "new_date"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "free_capacity",
   "description": "How many more cakes the delivery van can still take on a date.",
   "parameters": {
    "type": "object",
    "properties": {
     "date": {
      "type": "string",
      "description": "YYYY-MM-DD"
     }
    },
    "required": [
     "date"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "cancel_order",
   "description": "Cancel an order. Only possible before its production has started.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     }
    },
    "required": [
     "order_id"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "create_complaint",
   "description": "File a complaint about delivered cakes.",
   "parameters": {
    "type": "object",
    "properties": {
     "order_id": {
      "type": "string",
      "description": "order number, format WC-12345"
     },
     "reason": {
      "type": "string",
      "enum": [
       "damaged",
       "late",
       "wrong_item",
       "quality"
      ]
     },
     "quantity": {
      "type": "integer",
      "description": "number of cakes affected"
     }
    },
    "required": [
     "order_id",
     "reason",
     "quantity"
    ],
    "additionalProperties": false
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "send_certificate",
   "description": "E-mail a certificate to a customer.",
   "parameters": {
    "type": "object",
    "properties": {
     "customer_number": {
      "type": "string",
      "description": "format C-1234"
     },
     "certificate": {
      "type": "string",
      "enum": [
       "hygiene",
       "organic",
       "vegan"
      ]
     }
    },
    "required": [
     "customer_number",
     "certificate"
    ],
    "additionalProperties": false
   }
  }
 }
]
```

</details>

**What counts as solved**

The state of the simulated system afterwards must hold:

```json
{
 "delivery_dates": {
  "WC-14562": "2027-06-07"
 },
 "cancelled": [],
 "complaints": [],
 "certificates": []
}
```

<details><summary>One way to get there (the case's <code>solution</code>: the tool calls)</summary>

```json
[
 {
  "name": "change_delivery_date",
  "args": {
   "order_id": "WC-14562",
   "new_date": "2027-06-04"
  }
 },
 {
  "name": "free_capacity",
  "args": {
   "date": "2027-06-05"
  }
 },
 {
  "name": "change_delivery_date",
  "args": {
   "order_id": "WC-14562",
   "new_date": "2027-06-07"
  }
 }
]
```

</details>
