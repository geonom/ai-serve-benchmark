# Code

Task `code` · department: IT · in the quick test · [all tasks](../TASKS.md#code)

Small functions are the most common thing people ask a model to program. The function is run against test calls, so it either works or it does not.

**What the model gets and gives back:** one JavaScript function, run against test calls.

## How it is scored

The answer is source text, not JSON. The function runs in a Web Worker of a headless Chromium, offline, with a time limit, and is called with each of the case's test calls. Solved when every call returns the expected value. What the code looks like is not judged.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: check an order number's format; a gross price in pence; whole crates.
- Medium: an amount as people write it; this invoice; quantities per flavour.
- Hard: repair a delivery-day function; a best-before date across month ends, a leap year and the clock change; an
  invoice with two tax rates, line discounts and a delivery charge.

All cases: [`cases_en/code`](../../ai_serve_benchmark/cases_en/code/) (German: [`cases/code`](../../ai_serve_benchmark/cases/code/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

````text
You program for the web shop of Whitecrumb, a bakery making vegan cheesecakes. Write JavaScript without libraries. Answer only with a single code block (```js … ```): the complete source of the requested function as a normal function declaration (`function name(...) {...}`; helper functions are allowed) – no `export`, no `window`, no DOM, no explanation before or after.
````

### Easy: Checking an order number

Case file: [`cases_en/code/leicht-bestellnummer-pruefen.case`](../../ai_serve_benchmark/cases_en/code/leicht-bestellnummer-pruefen.case). What it tests, in the case's own words: An exact format, and everything else is invalid.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/code/leicht-bestellnummer-pruefen/request.json).

**User message**

```text
Write `validNumber(text)`. An order number is valid if it looks exactly like this: the capital letters `WC`, a hyphen and exactly five digits – nothing before it, nothing after it. Return `true` or `false`; `text` can also be something other than a string, and then the result is `false`.

Example: `validNumber("WC-30418")` returns `true`.
```

**What counts as solved**

Every test call returns the expected value:

```js
validNumber("WC-30418")  →  true
validNumber("wc-30418")  →  false
validNumber("WC-3041")  →  false
validNumber("WC-304188")  →  false
validNumber(" WC-30418")  →  false
validNumber("WC-30418 ")  →  false
validNumber("WC30418")  →  false
validNumber("WC-3O418")  →  false
validNumber(30418)  →  false
validNumber(null)  →  false
validNumber("")  →  false
validNumber("WC-00000")  →  true
```

A reference answer that passes is the case file's `solution` part.

### Medium: An invoice with a volume discount

Case file: [`cases_en/code/mittel-rechnung-mit-mengenrabatt.case`](../../ai_serve_benchmark/cases_en/code/mittel-rechnung-mit-mengenrabatt.case). What it tests, in the case's own words: Invalid lines drop out, the discount depends on the quantity, rounding happens twice.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/code/mittel-rechnung-mit-mengenrabatt/request.json).

**User message**

```text
Write `invoice(lines)`. `lines` is an array of lines `{item, quantity, price_pence}`. Return an object `{net_pence, tax_pence, gross_pence}`.

- The net amount is the sum of quantity × price_pence over the lines.
- Lines whose quantity is not a positive whole number don't count.
- Volume discount: for a total quantity of 12 or more there is 4 %, for 24 or more 8 % off the net amount.
- The tax is 7 % of the net amount after discount.
- In the result, net_pence is the net amount after the discount has been taken off; gross_pence is net_pence plus tax_pence.
- All amounts are whole pence; rounding is half up (from half a penny upwards), for the discount and the tax each on its own.

Example: `invoice([{"item": "Classic", "quantity": 3, "price_pence": 2190}, {"item": "Blueberry", "quantity": 2, "price_pence": 2650}])` returns `{"net_pence": 11870, "tax_pence": 831, "gross_pence": 12701}`.
```

**What counts as solved**

Every test call returns the expected value:

```js
invoice([{"item": "Classic", "quantity": 3, "price_pence": 2190}, {"item": "Blueberry", "quantity": 2, "price_pence": 2650}])  →  {"net_pence": 11870, "tax_pence": 831, "gross_pence": 12701}
invoice([])  →  {"net_pence": 0, "tax_pence": 0, "gross_pence": 0}
invoice([{"item": "Classic", "quantity": 3, "price_pence": 2190}, {"item": "Classic", "quantity": 0, "price_pence": 2190}, {"item": "Classic", "quantity": -2, "price_pence": 2190}])  →  {"net_pence": 6570, "tax_pence": 460, "gross_pence": 7030}
invoice([{"item": "Classic", "quantity": 2.5, "price_pence": 2190}, {"item": "Classic", "quantity": 4, "price_pence": 2190}])  →  {"net_pence": 8760, "tax_pence": 613, "gross_pence": 9373}
invoice([{"item": "Classic", "quantity": null, "price_pence": 2190}])  →  {"net_pence": 0, "tax_pence": 0, "gross_pence": 0}
invoice([{"item": "Classic", "quantity": 11, "price_pence": 2190}])  →  {"net_pence": 24090, "tax_pence": 1686, "gross_pence": 25776}
invoice([{"item": "Classic", "quantity": 12, "price_pence": 2190}])  →  {"net_pence": 25229, "tax_pence": 1766, "gross_pence": 26995}
invoice([{"item": "Classic", "quantity": 23, "price_pence": 2450}])  →  {"net_pence": 54096, "tax_pence": 3787, "gross_pence": 57883}
invoice([{"item": "Classic", "quantity": 20, "price_pence": 2450}, {"item": "Classic", "quantity": 4, "price_pence": 1850}])  →  {"net_pence": 51888, "tax_pence": 3632, "gross_pence": 55520}
invoice([{"item": "Classic", "quantity": 24, "price_pence": 1850}])  →  {"net_pence": 40848, "tax_pence": 2859, "gross_pence": 43707}
invoice([{"item": "Classic", "quantity": 13, "price_pence": 2185}])  →  {"net_pence": 27269, "tax_pence": 1909, "gross_pence": 29178}
invoice([{"item": "Classic", "quantity": "4", "price_pence": 2190}, {"item": "Classic", "quantity": 1, "price_pence": 2190}])  →  {"net_pence": 2190, "tax_pence": 153, "gross_pence": 2343}
```

A reference answer that passes is the case file's `solution` part.

### Hard: The best-before date

Case file: [`cases_en/code/schwer-mindesthaltbarkeit.case`](../../ai_serve_benchmark/cases_en/code/schwer-mindesthaltbarkeit.case). What it tests, in the case's own words: Calendar arithmetic across month ends, a leap year and the clock change; the production day counts.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/code/schwer-mindesthaltbarkeit/request.json).

**User message**

```text
Write `bestBefore(productionDay, days)`. `productionDay` is a date as "YYYY-MM-DD", `days` a whole number ≥ 1: the cake keeps for that many days, and the production day counts as the first day. Return the last day of shelf life as "YYYY-MM-DD".

Example: `bestBefore("2027-05-24", 10)` returns `"2027-06-02"`.
```

**What counts as solved**

Every test call returns the expected value:

```js
bestBefore("2027-05-24", 10)  →  "2027-06-02"
bestBefore("2027-05-24", 1)  →  "2027-05-24"
bestBefore("2027-01-25", 7)  →  "2027-01-31"
bestBefore("2027-03-25", 5)  →  "2027-03-29"
bestBefore("2027-10-29", 4)  →  "2027-11-01"
bestBefore("2028-02-25", 6)  →  "2028-03-01"
bestBefore("2027-02-25", 6)  →  "2027-03-02"
bestBefore("2027-12-28", 5)  →  "2028-01-01"
bestBefore("2027-03-31", 1)  →  "2027-03-31"
bestBefore("2027-06-30", 2)  →  "2027-07-01"
```

A reference answer that passes is the case file's `solution` part.
