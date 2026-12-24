# A question about a document

Task `documents` · department: Quality assurance · in the quick test · [all tasks](../TASKS.md#a-question-about-a-document)

Answering from a document (a data sheet, a contract, a price list) means finding the one line that counts among look-alikes, and noticing when a later addendum changes it.

**What the model gets and gives back:** a business document and a question → the values asked for, or null.

## How it is scored

The answer holds the values asked for, or null where the document does not give one. Solved when every field matches.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: one row or one rule to find -- lab results against a cashew specification, the next pH-meter calibration, a
  cancellation 40 hours before delivery.
- Medium: one thing among look-alikes or several things -- this data sheet, a price list with footnotes, the minutes
  of a production meeting.
- Hard: a later part changes an earlier one -- a framework agreement with an addendum, a recall procedure with its
  superseded version in the appendix, a shift plan with a list of changes.

All cases: [`cases_en/documents`](../../ai_serve_benchmark/cases_en/documents/) (German: [`cases/documents`](../../ai_serve_benchmark/cases/documents/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

### Easy: Cancellation 40 hours before delivery

Case file: [`cases_en/documents/leicht-storno-40-stunden.case`](../../ai_serve_benchmark/cases_en/documents/leicht-storno-40-stunden.case). What it tests, in the case's own words: Hit the right step of a scale in the terms of delivery and see that an express surcharge does not appear there.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/documents/leicht-storno-40-stunden/request.json).

**System message**

```text
You work at Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a document from our business and a question about it. Answer the question from what the document says.

Rules:
1. Only what the document says counts. That includes what can be calculated or derived unambiguously from what it says. Nothing is added from your own knowledge.
2. If a value asked for is not in the document, it is JSON null (no value – not the number 0, not false, not an empty list). Never guess.
3. Dates as YYYY-MM-DD. A period of days, weeks or months from a given day ends that many days, weeks or months after that day: two weeks from 3 March end on 17 March, three months from 3 March on 3 June.
4. Amounts of money are net (excluding VAT) in pounds, as a number with two decimal places.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- cancellation_percent (whole number or null): the share of the order value in per cent that we charge for this cancellation
- express_surcharge_gbp (number or null): the surcharge for an express delivery in pounds
```

**User message**

```text
DOCUMENT:
TERMS OF DELIVERY FOR TRADE CUSTOMERS
Whitecrumb Ltd · valid from 01/01/2027

1. Orders
We accept orders through the web shop, by email or by phone. The order deadline is 12:00 on the third working day before the requested delivery day. The minimum order value is £120.00 net per delivery.

2. Delivery days
We deliver Tuesday to Saturday with our own refrigerated van or a refrigerated haulier, not on Sundays or bank holidays. The customer chooses the delivery window (6:00 to 11:00 or 12:00 to 16:00) when ordering.

3. Delivery charges
We charge £14.90 net per delivery. From an order value of £300.00 net, delivery is free.

4. Changes and cancellations
An order can be changed or cancelled free of charge up to 72 hours before the delivery time. For a later cancellation we charge 50 % of the order value; for a cancellation less than 24 hours before the delivery time, the full order value.

5. Acceptance of goods
The goods must be checked for quantity, condition and temperature on handover and refrigerated immediately. If nobody is there during the agreed delivery window, we charge £25.00 net for the second attempt.

6. Returnable cool boxes
Returnable cool boxes remain our property. We charge a £20.00 deposit per box; it is credited if the box is returned clean within 14 days.

7. Complaints
Defects must be reported to customer service within 24 hours of delivery, with a photo and the batch number.

8. Payment
Invoices are due in full 14 days after the invoice date.

QUESTION: Silver Spoon Patisserie wants to cancel its order; there are still 40 hours to go until the delivery time. What percentage of the order value do we charge them? And what surcharge do we take for an express delivery the next day?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "cancellation_percent",
  "express_surcharge_gbp"
 ],
 "properties": {
  "cancellation_percent": {
   "type": [
    "integer",
    "null"
   ]
  },
  "express_surcharge_gbp": {
   "type": [
    "number",
    "null"
   ]
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "cancellation_percent": 50,
 "express_surcharge_gbp": null
}
```

Why, as the case file's `solution` part says it:

```text
cancellation_percent: 50 – section 4: 40 hours is later than 72 hours and not less than 24 hours before the delivery time.
express_surcharge_gbp: null – express delivery does not appear in the document (£25.00 is the second attempt, £14.90 the delivery charge).
```

### Medium: Lemon & Poppy Seed between the mini and the old recipe

Case file: [`cases_en/documents/mittel-datenblatt-zitrone-mohn.case`](../../ai_serve_benchmark/cases_en/documents/mittel-datenblatt-zitrone-mohn.case). What it tests, in the case's own words: Find the right row of the product data sheet, next to the mini size and the discontinued recipe of the same flavour.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/documents/mittel-datenblatt-zitrone-mohn/request.json).

**System message**

```text
You work at Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a document from our business and a question about it. Answer the question from what the document says.

Rules:
1. Only what the document says counts. That includes what can be calculated or derived unambiguously from what it says. Nothing is added from your own knowledge.
2. If a value asked for is not in the document, it is JSON null (no value – not the number 0, not false, not an empty list). Never guess.
3. Dates as YYYY-MM-DD. A period of days, weeks or months from a given day ends that many days, weeks or months after that day: two weeks from 3 March end on 17 March, three months from 3 March on 3 June.
4. Amounts of money are net (excluding VAT) in pounds, as a number with two decimal places.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- chilled_days (whole number or null): the chilled shelf life in days
- frozen_days (whole number or null): the frozen shelf life in days
- allergens (list or null): all allergens this cake contains according to the document
  - each entry (one of: cashew, hazelnut, almond, soya, gluten, lupin): one allergen
- kcal_per_100g (whole number or null): the energy in kilocalories per 100 g
```

**User message**

```text
DOCUMENT:
PRODUCT DATA SHEET – vegan cheesecake range
Whitecrumb Ltd · As at 12/04/2027

All flavours are vegan. Store chilled at 2–7 °C, frozen at −18 °C or colder. Chilled shelf life from delivery, frozen shelf life from production. Sizes 16, 20 and 26 cm unless stated otherwise; minis are 12 cm and have an almond base.

| Flavour | Size | chilled shelf life | frozen shelf life | Contains | Energy per 100 g |
|---|---|---|---|---|---|
| Classic | 16 / 20 / 26 cm | 8 days | 180 days | cashew nuts, gluten (oats) | 301 kcal |
| Classic Mini | 12 cm | 6 days | 90 days | cashew nuts, almonds | 309 kcal |
| Lemon & Poppy Seed Mini | 12 cm | 5 days | 90 days | cashew nuts, almonds | 334 kcal |
| Lemon & Poppy Seed, 2025 recipe (discontinued 31/12/2026, no longer available) | 16 / 20 / 26 cm | 9 days | 150 days | cashew nuts, gluten (oats), soya | 326 kcal |
| Lemon & Poppy Seed | 16 / 20 / 26 cm | 7 days | 120 days | cashew nuts, gluten (oats) | 318 kcal |
| Blueberry | 16 / 20 / 26 cm | 6 days | 150 days | cashew nuts, almonds, gluten (oats) | 287 kcal |
| Blueberry Mini | 12 cm | 4 days | 60 days | cashew nuts, almonds | 296 kcal |
| Chocolate Hazelnut | 16 / 20 / 26 cm | 9 days | 180 days | cashew nuts, hazelnuts, gluten (oats), soya | 352 kcal |
| Mango & Passion Fruit | 16 / 20 cm | 5 days | 60 days | cashew nuts | 279 kcal |

After thawing (12 hours in the fridge) all flavours keep for 3 days chilled and must not be refrozen.

Note: hazelnuts and almonds are also processed in our production.

QUESTION: A patisserie asks about the Lemon & Poppy Seed, 20 cm: for how many days does it keep chilled, how many days frozen, which allergens does it contain, and how many kilocalories does it have per 100 g?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "chilled_days",
  "frozen_days",
  "allergens",
  "kcal_per_100g"
 ],
 "properties": {
  "chilled_days": {
   "type": [
    "integer",
    "null"
   ]
  },
  "frozen_days": {
   "type": [
    "integer",
    "null"
   ]
  },
  "allergens": {
   "type": [
    "array",
    "null"
   ],
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "hazelnut",
     "almond",
     "soya",
     "gluten",
     "lupin"
    ]
   }
  },
  "kcal_per_100g": {
   "type": [
    "integer",
    "null"
   ]
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "chilled_days": 7,
 "frozen_days": 120,
 "allergens": [
  "cashew",
  "gluten"
 ],
 "kcal_per_100g": 318
}
```

Why, as the case file's `solution` part says it:

```text
The row that counts is "Lemon & Poppy Seed | 16 / 20 / 26 cm" (not the mini, not the 2025 recipe).
chilled_days: 7 – column "chilled shelf life".
frozen_days: 120 – column "frozen shelf life".
allergens: cashew, gluten – column "Contains" (the note on production is not a "contains").
kcal_per_100g: 318 – column Energy.
```

### Hard: Cashew call-off after the addendum

Case file: [`cases_en/documents/schwer-rahmenvertrag-nachtrag.case`](../../ai_serve_benchmark/cases_en/documents/schwer-rahmenvertrag-nachtrag.case). What it tests, in the case's own words: A framework agreement with an addendum: price and payment terms were changed later, the minimum purchase has to be calculated, there is no contractual penalty.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/documents/schwer-rahmenvertrag-nachtrag/request.json).

**System message**

```text
You work at Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a document from our business and a question about it. Answer the question from what the document says.

Rules:
1. Only what the document says counts. That includes what can be calculated or derived unambiguously from what it says. Nothing is added from your own knowledge.
2. If a value asked for is not in the document, it is JSON null (no value – not the number 0, not false, not an empty list). Never guess.
3. Dates as YYYY-MM-DD. A period of days, weeks or months from a given day ends that many days, weeks or months after that day: two weeks from 3 March end on 17 March, three months from 3 March on 3 June.
4. Amounts of money are net (excluding VAT) in pounds, as a number with two decimal places.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- call_off_gbp (number or null): the price of the whole call-off in pounds
- payment_terms_days (whole number or null): how many days after the invoice date the invoice is due
- minimum_purchase_kg (whole number or null): the quantity in kilograms we must purchase at least per contract year
- penalty_gbp_per_kg (number or null): what we must pay per kilogram not purchased, in pounds
```

<details><summary><b>User message</b> (3,017 characters)</summary>

```text
DOCUMENT:
FRAMEWORK SUPPLY AGREEMENT No. RV-2026-07

between
Whitecrumb Ltd – hereinafter "Buyer" –
and
North Cape Nuts Trading Ltd – hereinafter "Supplier" –

Clause 1 Subject
The Supplier supplies the Buyer with cashew kernels, natural, broken (LWP), in accordance with the Buyer's raw material specification RS-014 in its current version.

Clause 2 Term
The agreement runs from 01/10/2026 to 30/09/2028. It is extended by twelve months at a time unless terminated in writing with three months' notice to the end of the term. A contract year runs from 01/10 to 30/09.

Clause 3 Quantities and call-offs
(1) The annual quantity is 18,000 kg per contract year.
(2) The Buyer purchases at least 80 % of the annual quantity per contract year.
(3) The Buyer calls off in part quantities of at least 500 kg. There are at least ten working days between call-off and delivery date.

Clause 4 Prices
(1) The price is £7.40 per kg net, delivered free, and is fixed until 30/09/2027.
(2) For call-offs of 2,000 kg or more per delivery the price is £7.25 per kg.
(3) The parties will agree on the price for the second contract year by 30/06/2027.

Clause 5 Payment
Invoices are due in full 30 days after the invoice date. For payment within 10 days the Supplier grants a 2 % early payment discount.

Clause 6 Late delivery
If the Supplier delivers later than the confirmed delivery date, it pays the Buyer 0.5 % of the value of the call-off for each working day of delay, at most 5 %.

Clause 7 Quality
Each delivery comes with a certificate of analysis. Goods that do not meet the specification are taken back by the Supplier at its own cost and replaced within ten working days.

Clause 8 Final provisions
Changes and additions to this agreement must be made in writing. The place of jurisdiction is the Buyer's registered office.

Signed on 14/09/2026
for the Buyer: Carla Jensen · for the Supplier: Henrik Aalberg


ADDENDUM No. 1 to framework supply agreement RV-2026-07

Because of the increased prices of raw goods, the parties agree:

1. Clause 4 paragraphs 1 and 2 are replaced as follows: for call-offs with a delivery date on or after 01/05/2027 the price is £7.90 per kg net, delivered free, and for call-offs of 2,000 kg or more per delivery £7.75 per kg. The prices are fixed until 30/09/2027. For call-offs with an earlier delivery date the previous prices continue to apply.
2. Clause 5 is replaced as follows: invoices are due in full 21 days after the invoice date.
3. In clause 3 paragraph 3, 500 kg is replaced by 300 kg.
4. All other provisions of the agreement continue to apply unchanged.

Signed on 22/03/2027
for the Buyer: Carla Jensen · for the Supplier: Henrik Aalberg

QUESTION: Today we are calling off 1,200 kg of cashew kernels for delivery on 15/06/2027. What does this call-off cost? How many days after the invoice date do we have to pay? How many kilograms must we purchase at least in a contract year? And what do we have to pay per kilogram by which we fall short of this minimum quantity?
```

</details>

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "call_off_gbp",
  "payment_terms_days",
  "minimum_purchase_kg",
  "penalty_gbp_per_kg"
 ],
 "properties": {
  "call_off_gbp": {
   "type": [
    "number",
    "null"
   ]
  },
  "payment_terms_days": {
   "type": [
    "integer",
    "null"
   ]
  },
  "minimum_purchase_kg": {
   "type": [
    "integer",
    "null"
   ]
  },
  "penalty_gbp_per_kg": {
   "type": [
    "number",
    "null"
   ]
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "call_off_gbp": 9480.0,
 "payment_terms_days": 21,
 "minimum_purchase_kg": 14400,
 "penalty_gbp_per_kg": null
}
```

Why, as the case file's `solution` part says it:

```text
call_off_gbp: 9480.00 – addendum no. 1 point 1: delivery date 15/06/2027 is on or after 01/05/2027, 1,200 kg < 2,000 kg, so £7.90 per kg; 1,200 × 7.90.
payment_terms_days: 21 – addendum point 2 (replaces the 30 days of clause 5).
minimum_purchase_kg: 14400 – clause 3 paragraphs 1 and 2: 80 % of 18,000 kg (300 kg from the addendum is the minimum per call-off).
penalty_gbp_per_kg: null – the document does not provide for any payment when the minimum purchase is not reached (clause 6 concerns late delivery by the Supplier).
```
