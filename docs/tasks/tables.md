# Computing from tables

Task `tables` · department: Production, purchasing · in the quick test · [all tasks](../TASKS.md#computing-from-tables)

Planning and purchasing compute from several tables at once. The model has to pick the right rows and do the arithmetic itself.

**What the model gets and gives back:** tables and a question → costs, quantities, freight.

## How it is scored

Solved when every number matches (money within half a penny).

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: the raw material cost of a batch; a cool box deposit account; which flavour grew most in a sales table.
- Medium: cashew sacks for next week from plan, recipe and reserved stock; this freight list; crates and pallets for
  a route.
- Hard: hazelnut-free shifts from a line plan, an allergen table and a cleaning rule; two coconut oil offers with
  tiered prices; a baking plan that an amendment makes too long.

All cases: [`cases_en/tables`](../../ai_serve_benchmark/cases_en/tables/) (German: [`cases/tables`](../../ai_serve_benchmark/cases/tables/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

### Easy: Raw material cost of a batch

Case file: [`cases_en/tables/leicht-rohstoffkosten-charge.case`](../../ai_serve_benchmark/cases_en/tables/leicht-rohstoffkosten-charge.case). What it tests, in the case's own words: Add up quantity times price over six rows and spread the total over the single cake.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/tables/leicht-rohstoffkosten-charge/request.json).

**System message**

```text
You work in the office of Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

Colleagues from production, purchasing, the warehouse, dispatch and accounts send you tables from the business with a question about them. Work out what they want to know.

Rules:
1. Calculate only with the figures in the message.
2. Do not round intermediate results. All prices and amounts of money are net; amounts of money in the answer are in pounds with two decimal places, rounded to the nearest penny (half a penny rounds up).
3. Containers (sacks, buckets, drums, crates, pallets), batches, oven loads and people only come whole: if a calculation does not come out exactly, the next larger whole number counts.
4. We order only what is missing: the requirement minus the freely available stock, in the smallest number of whole containers that covers it.
5. Each field of the answer names its unit; convert figures given in other units (1 kg = 1000 g, 1 hour = 60 minutes).

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- working (text): your working in brief notes, before you give the results (not scored)
- cost_batch_gbp (number): what the raw materials for one batch cost together, in pounds
- cost_per_cake_gbp (number): the raw material cost per cake in pounds
```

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

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/tables/mittel-fracht-kw20/request.json).

**System message**

```text
You work in the office of Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

Colleagues from production, purchasing, the warehouse, dispatch and accounts send you tables from the business with a question about them. Work out what they want to know.

Rules:
1. Calculate only with the figures in the message.
2. Do not round intermediate results. All prices and amounts of money are net; amounts of money in the answer are in pounds with two decimal places, rounded to the nearest penny (half a penny rounds up).
3. Containers (sacks, buckets, drums, crates, pallets), batches, oven loads and people only come whole: if a calculation does not come out exactly, the next larger whole number counts.
4. We order only what is missing: the requirement minus the freely available stock, in the smallest number of whole containers that covers it.
5. Each field of the answer names its unit; convert figures given in other units (1 kg = 1000 g, 1 hour = 60 minutes).

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- working (text): your working in brief notes, before you give the results (not scored)
- consignments (whole number): the number of the week's consignments that went with the haulier
- freight_gbp (number): what the haulier charges for these consignments by its tariff, surcharges included, in pounds
```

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

### Hard: Does the baking plan fit the oven window?

Case file: [`cases_en/tables/schwer-ofenplan-nachtrag.case`](../../ai_serve_benchmark/cases_en/tables/schwer-ofenplan-nachtrag.case). What it tests, in the case's own words: Round up oven loads per product, apply two kinds of changeover time and include an amendment that turns a plan that fits into one that is too long.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/tables/schwer-ofenplan-nachtrag/request.json).

**System message**

```text
You work in the office of Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

Colleagues from production, purchasing, the warehouse, dispatch and accounts send you tables from the business with a question about them. Work out what they want to know.

Rules:
1. Calculate only with the figures in the message.
2. Do not round intermediate results. All prices and amounts of money are net; amounts of money in the answer are in pounds with two decimal places, rounded to the nearest penny (half a penny rounds up).
3. Containers (sacks, buckets, drums, crates, pallets), batches, oven loads and people only come whole: if a calculation does not come out exactly, the next larger whole number counts.
4. We order only what is missing: the requirement minus the freely available stock, in the smallest number of whole containers that covers it.
5. Each field of the answer names its unit; convert figures given in other units (1 kg = 1000 g, 1 hour = 60 minutes).

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- working (text): your working in brief notes, before you give the results (not scored)
- oven_loads (whole number): the number of oven loads in the plan
- duration_minutes (whole number): the minutes from the start of the first to the end of the last oven load
- fits (one of: yes, no): yes if the last oven load is finished no later than the end of the time the oven is available
- minutes_over (whole number): by how many minutes the plan runs beyond that time; 0 if it fits
```

**User message**

```text
Baking plan oven 2, Wednesday 26/05/2027 (as of 20/05)

| Item | Product | Trays | Baking time per oven load | Temperature |
|---|---|---|---|---|
| 1 | Bases Classic | 16 | 18 min | 170 °C |
| 2 | Bases Lemon & Poppy Seed | 10 | 18 min | 170 °C |
| 3 | Bases Chocolate Hazelnut | 9 | 22 min | 160 °C |
| 4 | Oat crumble | 5 | 15 min | 180 °C |
| | Trays total | 40 | | |

Notes on the oven:
- The oven takes 6 trays per oven load. One oven load holds only one product.
- Baking follows the order of the items.
- Between two oven loads there are 8 min changeover; if the temperature changes, it is 20 min instead.
- Oven 2 is preheated and available for this plan on Wednesday from 06:00 to 10:00. The first oven load starts at 06:00.

Amendment of 24/05: item 2 Bases Lemon & Poppy Seed 14 trays instead of 10 (extra order Compass Rose Cake Studio).

Question from production: How many oven loads is that, how long does the plan run, and will we be finished within the time we have the oven?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "working",
  "oven_loads",
  "duration_minutes",
  "fits",
  "minutes_over"
 ],
 "properties": {
  "working": {
   "type": "string"
  },
  "oven_loads": {
   "type": "integer"
  },
  "duration_minutes": {
   "type": "integer"
  },
  "fits": {
   "type": "string",
   "enum": [
    "yes",
    "no"
   ]
  },
  "minutes_over": {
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
 "oven_loads": 9,
 "duration_minutes": 255,
 "fits": "no",
 "minutes_over": 15
}
```

Why, as the case file's `solution` part says it:

```text
oven_loads: 16/6 → 3; 14/6 (amendment) → 3; 9/6 → 2; 5/6 → 1; together 9.
duration_minutes: baking 3×18 + 3×18 + 2×22 + 1×15 = 167; 8 changeovers, 2 of them with a temperature change (170→160, 160→180): 6×8 + 2×20 = 88; 167 + 88 = 255.
fits: 06:00 to 10:00 = 240 min < 255 → no.
minutes_over: 255 − 240 = 15.
```
