# Tables with a calculator

Task `tables_tools` · department: Production, purchasing · in the quick test · [all tasks](../TASKS.md#tables-with-a-calculator)

The table cases again, with a calculator the model may call. It shows whether letting a tool do the arithmetic helps a model -- choosing what to calculate stays its work.

**What the model gets and gives back:** the table cases; the model may let a calculator work out expressions -- what to calculate stays its work.

## How it is scored

The model may call the calculator during the conversation; then it is asked for the answer in the case's JSON schema. Solved when every number matches, as in the table task. Calling the calculator is neither required nor scored.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels



All cases: [`cases_en/tables`](../../ai_serve_benchmark/cases_en/tables/) (German: [`cases/tables`](../../ai_serve_benchmark/cases/tables/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

```text
You work in the office of Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

Colleagues from production, purchasing, the warehouse, dispatch and accounts send you tables from the business with a question about them. Work out what they want to know.

Rules:
1. Calculate only with the figures in the message.
2. Do not round intermediate results. All prices and amounts of money are net; amounts of money in the answer are in pounds with two decimal places, rounded to the nearest penny (half a penny rounds up).
3. Containers (sacks, buckets, drums, crates, pallets), batches, oven loads and people only come whole: if a calculation does not come out exactly, the next larger whole number counts.
4. We order only what is missing: the requirement minus the freely available stock, in the smallest number of whole containers that covers it.
5. Each field of the answer names its unit; convert figures given in other units (1 kg = 1000 g, 1 hour = 60 minutes).

You can use the calculator (calculate), in at most six rounds with any number of calls per round. After that you get the form in which you answer.
```

### Easy: Raw material cost of a batch

Case file: [`cases_en/tables/leicht-rohstoffkosten-charge.case`](../../ai_serve_benchmark/cases_en/tables/leicht-rohstoffkosten-charge.case). What it tests, in the case's own words: Add up quantity times price over six rows and spread the total over the single cake.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/tables_tools/leicht-rohstoffkosten-charge/request.json) (first request).

**User message**

```text
Costing sheet Classic 20 cm – one batch makes 40 cakes

| Ingredient | Quantity per batch | Purchase price |
|---|---|---|
| Cashew nuts | 14.0 kg | £8.60 per kg |
| Coconut oil | 3.5 kg | £4.40 per kg |
| Agave syrup | 2.5 kg | £5.20 per kg |
| Lemon juice | 2.0 l | £2.90 per l |
| Oats (base) | 6.0 kg | £1.90 per kg |
| Dates (base) | 4.0 kg | £6.50 per kg |

Question from financial control: What do the raw materials for one batch cost, and what does that come to per cake?
```

<details><summary><b>Tools</b> (calculate)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "calculate",
   "description": "Evaluates an arithmetic expression: numbers with a decimal point, + - * / , brackets, ** (power), // (whole-number division), % (remainder) and the functions round_up(x), round_down(x), round(x, places), min(...), max(...), abs(x).",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "expression"
    ],
    "properties": {
     "expression": {
      "type": "string"
     }
    }
   }
  }
 }
]
```

</details>

After the work with the tools, the answer is asked for in one more request ([`request-answer.json`](files/tables_tools/leicht-rohstoffkosten-charge/request-answer.json)), ending with:

```text
Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- working (text): your working in brief notes, before you give the results (not scored)
- cost_batch_gbp (number): what the raw materials for one batch cost together, in pounds
- cost_per_cake_gbp (number): the raw material cost per cake in pounds
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "working",
  "cost_batch_gbp",
  "cost_per_cake_gbp"
 ],
 "properties": {
  "working": {
   "type": "string"
  },
  "cost_batch_gbp": {
   "type": "number"
  },
  "cost_per_cake_gbp": {
   "type": "number"
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "cost_batch_gbp": 192.0,
 "cost_per_cake_gbp": 4.8
}
```

Why, as the case file's `solution` part says it:

```text
cost_batch_gbp: 120.40 + 15.40 + 13.00 + 5.80 + 11.40 + 26.00 = 192.00.
cost_per_cake_gbp: 192.00 / 40 = 4.80.
```

### Medium: The week's freight by tariff

Case file: [`cases_en/tables/mittel-fracht-kw20.case`](../../ai_serve_benchmark/cases_en/tables/mittel-fracht-kw20.case). What it tests, in the case's own words: Place each consignment of a dispatch list in the tariff table by weight and zone; one customer collecting does not count, one consignment has a surcharge.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/tables_tools/mittel-fracht-kw20/request.json) (first request).

**User message**

```text
Frostway Chilled Haulage tariff 2027, price per consignment

| Weight of consignment | Zone 1 | Zone 2 | Zone 3 |
|---|---|---|---|
| up to 50 kg | £24.00 | £31.00 | £39.50 |
| over 50 up to 100 kg | £36.00 | £46.50 | £58.00 |
| over 100 up to 200 kg | £52.00 | £67.00 | £84.50 |
| over 200 up to 400 kg | £78.00 | £99.00 | £126.00 |

Saturday delivery surcharge: £18.00 per consignment

Dispatch list week 20 (17/05–22/05/2027)

| Day | Customer | Zone | Weight | Note |
|---|---|---|---|---|
| Mon 17/05 | Blossom Sugar Patisserie, Leeds | 2 | 86 kg | |
| Tue 18/05 | Sugar Arch Café, Derby | 1 | 42 kg | |
| Tue 18/05 | Compass Rose Cake Studio, Aberdeen | 3 | 134 kg | |
| Wed 19/05 | Daybreak Bakehouse, Exeter | 3 | 48 kg | |
| Thu 20/05 | Silver Spoon Patisserie, York | 2 | 215 kg | |
| Thu 20/05 | Patisserie Lime Court, Bath | 2 | 63 kg | collecting themselves, no haulier |
| Fri 21/05 | Sandford & Daughters Patisserie, Nottingham | 1 | 118 kg | |
| Sat 22/05 | Sugar Arch Café, Derby | 1 | 57 kg | Saturday delivery |
| Total | | | 763 kg | |

Question from accounts: How many consignments went with Frostway in week 20, and what freight should their invoice for the week show?
```

<details><summary><b>Tools</b> (calculate)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "calculate",
   "description": "Evaluates an arithmetic expression: numbers with a decimal point, + - * / , brackets, ** (power), // (whole-number division), % (remainder) and the functions round_up(x), round_down(x), round(x, places), min(...), max(...), abs(x).",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "expression"
    ],
    "properties": {
     "expression": {
      "type": "string"
     }
    }
   }
  }
 }
]
```

</details>

After the work with the tools, the answer is asked for in one more request ([`request-answer.json`](files/tables_tools/mittel-fracht-kw20/request-answer.json)), ending with:

```text
Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- working (text): your working in brief notes, before you give the results (not scored)
- consignments (whole number): the number of the week's consignments that went with the haulier
- freight_gbp (number): what the haulier charges for these consignments by its tariff, surcharges included, in pounds
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "working",
  "consignments",
  "freight_gbp"
 ],
 "properties": {
  "working": {
   "type": "string"
  },
  "consignments": {
   "type": "integer"
  },
  "freight_gbp": {
   "type": "number"
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "consignments": 7,
 "freight_gbp": 399.5
}
```

Why, as the case file's `solution` part says it:

```text
consignments: 8 rows − 1 collection (Lime Court) = 7.
freight_gbp: 46.50 (86 kg, Z2) + 24.00 (42 kg, Z1) + 84.50 (134 kg, Z3) + 39.50 (48 kg, Z3) + 99.00 (215 kg, Z2) + 52.00 (118 kg, Z1) + 36.00 + 18.00 (57 kg, Z1, Saturday) = 399.50.
```

### Hard: Shifts for an order without hazelnut

Case file: [`cases_en/tables/schwer-haselnussfreie-schichten.case`](../../ai_serve_benchmark/cases_en/tables/schwer-haselnussfreie-schichten.case). What it tests, in the case's own words: Find the free shifts in the line plan and decide from the allergen table and the cleaning rule in which of them the line is hazelnut-free.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/tables_tools/schwer-haselnussfreie-schichten/request.json) (first request).

**User message**

```text
Line plan week 22 (31/05–04/06/2027)

| Day | Line 1 early | Line 1 late | Line 2 early | Line 2 late |
|---|---|---|---|---|
| Mon 31/05 | Classic | Blueberry | Chocolate Hazelnut | Chocolate Hazelnut |
| Tue 01/06 | Lemon & Poppy Seed | Nougat Tartlets | free | Deep clean |
| Wed 02/06 | free | Chocolate Hazelnut | Almond Brittle | free |
| Thu 03/06 | Deep clean | free | Mango & Passion Fruit | free |
| Fri 04/06 | free | Classic | Nougat Tartlets | free |

At the start of the week line 1 is hazelnut-free, line 2 is not.
Output per shift: line 1 120 cakes, line 2 80 cakes.

Allergens according to the product specification

| Product | contains |
|---|---|
| Classic | Cashew |
| Lemon & Poppy Seed | Cashew |
| Blueberry | Cashew |
| Mango & Passion Fruit | Cashew |
| Chocolate Hazelnut | Cashew, Hazelnut |
| Nougat Tartlets | Cashew, Hazelnut, Soya |
| Almond Brittle | Cashew, Almond |

Allergen management work instruction (extract):
- A line is hazelnut-free from a deep clean until a product with hazelnut runs on it again.
- Orders with the assurance "without hazelnut" run only in shifts in which the line is hazelnut-free.
- A deep clean occupies the line for the whole shift.

Question from production planning: Silver Spoon Patisserie would like additional Classic in week 22 with the assurance "without hazelnut". How many shifts are still free that week, in how many of them may the order run, on which day is the earliest of these, and how many cakes could we make at most in these shifts?
```

<details><summary><b>Tools</b> (calculate)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "calculate",
   "description": "Evaluates an arithmetic expression: numbers with a decimal point, + - * / , brackets, ** (power), // (whole-number division), % (remainder) and the functions round_up(x), round_down(x), round(x, places), min(...), max(...), abs(x).",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "expression"
    ],
    "properties": {
     "expression": {
      "type": "string"
     }
    }
   }
  }
 }
]
```

</details>

After the work with the tools, the answer is asked for in one more request ([`request-answer.json`](files/tables_tools/schwer-haselnussfreie-schichten/request-answer.json)), ending with:

```text
Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- working (text): your working in brief notes, before you give the results (not scored)
- free_shifts (whole number): the number of the week's shifts that are free in the plan, both lines together
- suitable_shifts (whole number): the number of free shifts in which the order may run
- first_day (one of: Monday, Tuesday, Wednesday, Thursday, Friday): the weekday of the earliest shift in which the order may run
- cakes_max (whole number): how many cakes at most can be made in all the shifts in which the order may run, together
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "working",
  "free_shifts",
  "suitable_shifts",
  "first_day",
  "cakes_max"
 ],
 "properties": {
  "working": {
   "type": "string"
  },
  "free_shifts": {
   "type": "integer"
  },
  "suitable_shifts": {
   "type": "integer"
  },
  "first_day": {
   "type": "string",
   "enum": [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday"
   ]
  },
  "cakes_max": {
   "type": "integer"
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "free_shifts": 7,
 "suitable_shifts": 4,
 "first_day": "Wednesday",
 "cakes_max": 400
}
```

Why, as the case file's `solution` part says it:

```text
free_shifts: line 1: Wed early, Thu late, Fri early; line 2: Tue early, Wed late, Thu late, Fri late → 7.
suitable_shifts: line 1 no longer hazelnut-free from Tue late (Nougat), again from Thu early (deep clean) → Thu late, Fri early; line 2 hazelnut-free from Tue late (deep clean), Almond Brittle contains no hazelnut, no longer from Fri early (Nougat) → Wed late, Thu late; together 4.
first_day: Wed late on line 2 → Wednesday.
cakes_max: 2 × 120 + 2 × 80 = 400.
```
