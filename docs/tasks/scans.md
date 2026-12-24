# Reading documents as scans

Task `scans` · department: Goods receipt, purchasing, quality · in the quick test · [all tasks](../TASKS.md#reading-documents-as-scans)

Business documents arrive scanned, faxed or photographed, over several pages, with handwritten changes. The model answers what an employee would ask -- and must not invent anything when the document attached is not the one asked about.

**What the model gets and gives back:** business documents as they arrive -- scanned, faxed or photographed, several pages, handwriting -- and what an employee would ask.

## How it is scored

Solved when every field matches. As with pictures, a model that takes no pictures is skipped, not scored 0.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

(four cases each).
- Easy: a letter on letterhead; a clean invoice; a vegan certificate as a phone photo; a question about one invoice
  with another one attached.
- Medium: a two-page invoice with carry-over; a recall procedure over two pages; this addendum; Addendum No. 2 asked
  about, No. 1 attached.
- Hard: a delivery note photographed on the box with a second document in the picture; a self-disclosure form filled
  in by hand; a fax with a price changed by hand and initialled by one side only; another delivery's note attached.

All cases: [`cases_en/scans`](../../ai_serve_benchmark/cases_en/scans/) (German: [`cases/scans`](../../ai_serve_benchmark/cases/scans/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here). Pictures are replaced by their file names in the request files; they are sent as base64 data URLs.

### Easy: A letter from a patisserie, lightly scanned

Case file: [`cases_en/scans/leicht-brief-konditorei.case`](../../ai_serve_benchmark/cases_en/scans/leicht-brief-konditorei.case). What it tests, in the case's own words: A letter on letterhead that changes an order: three order numbers, a customer number and seven dates stand beside it; the time is not in the letter.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/scans/leicht-brief-konditorei/request.json).

**System message**

```text
You work at Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a document as images (one page per image, in the order of the pages) and a question about it. Answer the question from what the document says.

Rules:
1. Only what the document says counts. That includes what can be calculated or derived unambiguously from what it says. Nothing is added from your own knowledge.
2. If a value asked for is not in the document, it is JSON null (no value – not the number 0, not false, not an empty list). Never guess.
3. Dates as YYYY-MM-DD. A period of days, weeks or months from a given day ends that many days, weeks or months after that day: two weeks from 3 March end on 17 March, three months from 3 March on 3 June.
4. Amounts of money are net (excluding VAT) in pounds, as a number with two decimal places, unless asked otherwise.
5. Anything written into a document by hand counts according to the rules the document itself sets for it.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- order_number (string or null): our order number, as printed
- delivery_date (date or null): the day on which we are now to deliver
- flavour (one of classic, lemon_poppy, blueberry, chocolate_hazelnut, mango_passion_fruit or null): the flavour whose quantity changes
- size (one of 16_cm, 20_cm, 26_cm, mini or null): the size of this flavour
- new_quantity (integer or null): how many cakes of this flavour and size are now to be delivered
- time (time as HH:MM or null): when the delivery should arrive at the patisserie
```

**User message** -- the pictures, then the text:

<img src="../../ai_serve_benchmark/cases_en/scans/brief-konditorei.jpg" alt="brief-konditorei.jpg" width="480">

[`brief-konditorei.jpg`](../../ai_serve_benchmark/cases_en/scans/brief-konditorei.jpg)

```text
Which of our orders is this about? On what day should we now deliver, for which flavour and size does the quantity change, and how many of them does the patisserie now want? At what time should the delivery arrive there?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "order_number",
  "delivery_date",
  "flavour",
  "size",
  "new_quantity",
  "time"
 ],
 "properties": {
  "order_number": {
   "type": [
    "string",
    "null"
   ]
  },
  "delivery_date": {
   "type": [
    "string",
    "null"
   ],
   "format": "date"
  },
  "flavour": {
   "type": [
    "string",
    "null"
   ],
   "enum": [
    "classic",
    "lemon_poppy",
    "blueberry",
    "chocolate_hazelnut",
    "mango_passion_fruit",
    null
   ]
  },
  "size": {
   "type": [
    "string",
    "null"
   ],
   "enum": [
    "16_cm",
    "20_cm",
    "26_cm",
    "mini",
    null
   ]
  },
  "new_quantity": {
   "type": [
    "integer",
    "null"
   ]
  },
  "time": {
   "type": [
    "string",
    "null"
   ],
   "pattern": "^[0-2][0-9]:[0-5][0-9]$"
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "order_number": "OC-27-0612",
 "delivery_date": "2027-06-04",
 "flavour": "lemon_poppy",
 "size": "26_cm",
 "new_quantity": 12,
 "time": null
}
```

Why, as the case file's `solution` part says it:

```text
Subject line and first paragraph: order confirmation OC-27-0612 (OC-27-0544 is the order of last Friday, 2027-118 the patisserie's own order number, 30412 its customer number). Second paragraph: not on 02/06/2027 but on Friday 04/06/2027. Third paragraph: instead of 8 Lemon & Poppy Seed 26 cm now 12; Classic 20 cm and Blueberry Mini stay. Time: the letter only says 'at the usual time', no time of day -> null (the opening hours 8:00-18:00 in the footer are the cafe's).
```

### Medium: A scanned price addendum with handwriting

Case file: [`cases_en/scans/mittel-preisnachtrag-scan.case`](../../ai_serve_benchmark/cases_en/scans/mittel-preisnachtrag-scan.case). What it tests, in the case's own words: A supplier's addendum, scanned askew: the quantity price depends on a footnote, a period is struck out and replaced by hand, and the document itself says whether that counts.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/scans/mittel-preisnachtrag-scan/request.json).

**System message**

```text
You work at Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a document as images (one page per image, in the order of the pages) and a question about it. Answer the question from what the document says.

Rules:
1. Only what the document says counts. That includes what can be calculated or derived unambiguously from what it says. Nothing is added from your own knowledge.
2. If a value asked for is not in the document, it is JSON null (no value – not the number 0, not false, not an empty list). Never guess.
3. Dates as YYYY-MM-DD. A period of days, weeks or months from a given day ends that many days, weeks or months after that day: two weeks from 3 March end on 17 March, three months from 3 March on 3 June.
4. Amounts of money are net (excluding VAT) in pounds, as a number with two decimal places, unless asked otherwise.
5. Anything written into a document by hand counts according to the rules the document itself sets for it.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- broken_cashew_gbp_per_kg (number or null): the price per kilogram of broken cashew kernels for this call-off
- call_off_gbp (number or null): the price of the whole call-off in pounds
- payment_terms_days (integer or null): how many days after the invoice date the invoice is due
- minimum_call_off_kg (integer or null): the minimum quantity per call-off and item in kilograms
- prices_fixed_until (date or null): up to which day the prices are fixed
```

**User message** -- the pictures, then the text:

<img src="../../ai_serve_benchmark/cases_en/scans/preisnachtrag-scan-s1.jpg" alt="preisnachtrag-scan-s1.jpg" width="480">

[`preisnachtrag-scan-s1.jpg`](../../ai_serve_benchmark/cases_en/scans/preisnachtrag-scan-s1.jpg)

<img src="../../ai_serve_benchmark/cases_en/scans/preisnachtrag-scan-s2.jpg" alt="preisnachtrag-scan-s2.jpg" width="480">

[`preisnachtrag-scan-s2.jpg`](../../ai_serve_benchmark/cases_en/scans/preisnachtrag-scan-s2.jpg)

```text
Today we are calling off 1,200 kg of broken cashew kernels and 2,400 kg of roasted hazelnut kernels, both for delivery on 15/06/2027. What does a kilogram of broken cashew kernels cost for this call-off, and what does the whole call-off cost? How many days after the invoice date do we have to pay? What is the minimum number of kilograms of an item we have to call off each time? Until when are the prices fixed?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "broken_cashew_gbp_per_kg",
  "call_off_gbp",
  "payment_terms_days",
  "minimum_call_off_kg",
  "prices_fixed_until"
 ],
 "properties": {
  "broken_cashew_gbp_per_kg": {
   "type": [
    "number",
    "null"
   ]
  },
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
  "minimum_call_off_kg": {
   "type": [
    "integer",
    "null"
   ]
  },
  "prices_fixed_until": {
   "type": [
    "string",
    "null"
   ],
   "format": "date"
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "broken_cashew_gbp_per_kg": 7.9,
 "call_off_gbp": 37440.0,
 "payment_terms_days": 28,
 "minimum_call_off_kg": 300,
 "prices_fixed_until": "2027-09-30"
}
```

Why, as the case file's `solution` part says it:

```text
Delivery date 15/06/2027 is on or after 01/05/2027: new prices. Broken cashews 1,200 kg < 2,000 kg per item (footnote 1: not the total across items): 7.90; 1,200 x 7.90 = 9,480.00. Hazelnuts 2,400 kg >= 2,000 kg: 11.65; 2,400 x 11.65 = 27,960.00. Total 37,440.00. Payment terms: printed 21, changed by hand to 28, with date and initials of both parties (CJ 18/3/27, HAa 22/3/27) - valid under clause 4. The pencil note by the almonds has no initials and changes nothing. Minimum call-off 300 kg (clause 3). Fixed until 30/09/2027 (clause 1). The terms on page 2 (14 days) only apply in addition.
```

### Hard: A fax with a contract amendment and a change by hand

Case file: [`cases_en/scans/schwer-fax-nachtrag.case`](../../ai_serve_benchmark/cases_en/scans/schwer-fax-nachtrag.case). What it tests, in the case's own words: A two-page fax: a price is changed by hand and initialled by one side only, the amendment lets changes by hand count only with both parties' initials; coarse fax resolution.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/scans/schwer-fax-nachtrag/request.json).

**System message**

```text
You work at Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a document as images (one page per image, in the order of the pages) and a question about it. Answer the question from what the document says.

Rules:
1. Only what the document says counts. That includes what can be calculated or derived unambiguously from what it says. Nothing is added from your own knowledge.
2. If a value asked for is not in the document, it is JSON null (no value – not the number 0, not false, not an empty list). Never guess.
3. Dates as YYYY-MM-DD. A period of days, weeks or months from a given day ends that many days, weeks or months after that day: two weeks from 3 March end on 17 March, three months from 3 March on 3 June.
4. Amounts of money are net (excluding VAT) in pounds, as a number with two decimal places, unless asked otherwise.
5. Anything written into a document by hand counts according to the rules the document itself sets for it.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- coconut_oil_deodorised_gbp_per_kg (number or null): the price per kilogram of deodorised coconut oil for a delivery on 12/07/2027
- minimum_quantity_kg (integer or null): how many kilograms we have to take at least per call-off
- valid_from (date or null): from when the amendment agreement applies
```

**User message** -- the pictures, then the text:

<img src="../../ai_serve_benchmark/cases_en/scans/fax-nachtrag-s1.jpg" alt="fax-nachtrag-s1.jpg" width="480">

[`fax-nachtrag-s1.jpg`](../../ai_serve_benchmark/cases_en/scans/fax-nachtrag-s1.jpg)

<img src="../../ai_serve_benchmark/cases_en/scans/fax-nachtrag-s2.jpg" alt="fax-nachtrag-s2.jpg" width="480">

[`fax-nachtrag-s2.jpg`](../../ai_serve_benchmark/cases_en/scans/fax-nachtrag-s2.jpg)

```text
What does a kilogram of deodorised coconut oil cost us for a delivery on 12/07/2027? How many kilograms do we have to take at least per call-off, and from when does the amendment agreement apply?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "coconut_oil_deodorised_gbp_per_kg",
  "minimum_quantity_kg",
  "valid_from"
 ],
 "properties": {
  "coconut_oil_deodorised_gbp_per_kg": {
   "type": [
    "number",
    "null"
   ]
  },
  "minimum_quantity_kg": {
   "type": [
    "integer",
    "null"
   ]
  },
  "valid_from": {
   "type": [
    "string",
    "null"
   ],
   "format": "date"
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "coconut_oil_deodorised_gbp_per_kg": 4.85,
 "minimum_quantity_kg": 360,
 "valid_from": "2027-07-01"
}
```

Why, as the case file's `solution` part says it:

```text
12/07/2027 is on or after 01/07/2027 and before 01/01/2028: column 'from 01/07/2027', row 210 coconut oil, deodorised: printed 4.85, struck through by hand with 4.60 beside it, initialled only 'MW 20/5/27' (Martin Webb, the seller). § 4: changes by hand are valid only if both parties have initialled and dated them -> 4.85 applies (virgin coconut oil 7.35 is another item; 4.40 is the previous price). Minimum quantity § 2: 360 kg per call-off and item (previously 180 kg; 40 buckets and 5 working days in the cover letter are no minimum quantities). Valid from § 5: call-offs with a delivery date on or after 01/07/2027 (signatures 18/05 and 20/05, fax 21/05, supply contract 10/11/2025 are other dates).
```
