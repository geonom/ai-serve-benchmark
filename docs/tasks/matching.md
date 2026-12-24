# Checking an invoice

Task `matching` · department: Accounts · in the quick test · [all tasks](../TASKS.md#checking-an-invoice)

Checking a supplier's invoice against our order and what arrived is routine work in accounts, with money at stake when a line is billed twice or at the wrong price.

**What the model gets and gives back:** a supplier's invoice, our order and what arrived → articles billed in too large a quantity, at too high a price or never ordered, and what we pay.

## How it is scored

The answer lists the articles billed in too large a quantity, at too high a price or never ordered, and the amounts. Solved when the lists (in any order) and the amounts match.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: cocoa nobody ordered; cartons where the invoice is right; a discount from the order's terms missing.
- Medium: flat-rate freight below the threshold and a backorder (the invoice is right); billing by the kilogram and an
  open credit note; this case.
- Hard: gross prices at two VAT rates; an order changed by email (the invoice is right); rejected sacks, a credit
  note and pallet deposit.

All cases: [`cases_en/matching`](../../ai_serve_benchmark/cases_en/matching/) (German: [`cases/matching`](../../ai_serve_benchmark/cases/matching/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

```text
You work in accounts at Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

For a supplier's invoice you receive our purchase order, the documents showing what arrived, and the invoice, sometimes further papers. Check the invoice: what is wrong with it, and what amount do we pay for it?

Rules:
1. Ordered is what is in our purchase order, at the prices and terms of the order and of the agreement it refers to (quotation, price list, framework agreement). A later change applies if both sides have agreed to it in writing; it then replaces the earlier figure. What only one side announces does not change the order.
2. Received is what our warehouse accepted according to the goods received note. If there is no goods received note, the delivery note applies. Several deliveries against one order count together.
3. Per article we pay at most the quantity that was both ordered and received, and at most the agreed price. Several invoice lines for the same article count together. If the invoice charges a smaller quantity or a lower price, we pay what it charges. Articles we did not order we do not pay for, even if they were delivered.
4. Additional charges (freight, carriage, deposit) we pay only if they arise for this order under the order or the agreement, and at most in the amount stated there. If they do not arise under them, they count as not ordered.
5. An open credit note from the supplier and the deposit for pallets we have returned are deducted from the amount we pay, as far as the invoice does not already deduct them itself – even if they come from an earlier delivery by the same supplier.
6. All amounts in the answer are net, i.e. without VAT, in pounds with two decimal places. If a document gives prices including VAT, we convert them back to net at the VAT rate stated there. A line amount is quantity times price; a percentage discount is deducted from the line amount, and an agreed discount that the invoice does not deduct is a price that is too high; each line is rounded to the nearest penny (half a penny rounds up). We do not deduct early payment discount.

Identifiers of the articles and additional charges: cashew = cashew nuts, coconut_oil = coconut oil, oats = oats, dates = dates, lemon_juice = lemon juice, agave_syrup = agave syrup, blueberries = blueberries, cocoa = cocoa powder, poppy_seed = blue poppy seed, hazelnuts = hazelnuts, single_box = single cake box, crate = 6-cake crate, cake_board = cake board, labels = labels, baking_paper = baking paper, freight = freight and carriage charges, pallet_deposit = deposit for pallets.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- working (text): your check in brief notes, before you give the result (not scored)
- wrong_quantity (list): ordered articles and agreed additional charges for which the invoice charges more in total than was ordered and received
  - each entry (one of: cashew, coconut_oil, oats, dates, lemon_juice, agave_syrup, blueberries, cocoa, poppy_seed, hazelnuts, single_box, crate, cake_board, labels, baking_paper, freight, pallet_deposit): an identifier
- wrong_price (list): ordered articles and agreed additional charges that the invoice charges at a higher price than agreed
  - each entry (one of: cashew, coconut_oil, oats, dates, lemon_juice, agave_syrup, blueberries, cocoa, poppy_seed, hazelnuts, single_box, crate, cake_board, labels, baking_paper, freight, pallet_deposit): an identifier
- not_ordered (list): articles and additional charges on the invoice that are not ordered under rules 3 and 4
  - each entry (one of: cashew, coconut_oil, oats, dates, lemon_juice, agave_syrup, blueberries, cocoa, poppy_seed, hazelnuts, single_box, crate, cake_board, labels, baking_paper, freight, pallet_deposit): an identifier
- open_deduction_gbp (number): the sum of credit notes and pallet returns under rule 5 that the invoice does not already deduct itself, net in pounds; 0 if there are none
- amount_due_gbp (number): what we pay for this invoice, after the deductions of rule 5, net in pounds
```

### Easy: Cocoa nobody ordered

Case file: [`cases_en/matching/leicht-kakao-nie-bestellt.case`](../../ai_serve_benchmark/cases_en/matching/leicht-kakao-nie-bestellt.case). What it tests, in the case's own words: An article was delivered, accepted by the warehouse and invoiced, but is not in the purchase order.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/matching/leicht-kakao-nie-bestellt/request.json).

**User message**

```text
PURCHASE ORDER PO-27455 of 07/05/2027
Whitecrumb to Sunnyfield Mill Ltd

| Article | Quantity | Price per unit (net) |
|---|---|---|
| Oats, gluten-free, 25 kg sack | 6 sacks | £47.50 |
| Blue poppy seed, 5 kg sack | 4 sacks | £39.00 |
| Hazelnuts, roasted, 10 kg carton | 3 cartons | £126.00 |

Terms: delivered free. Payment 14 days net.

GOODS RECEIVED NOTE of 13/05/2027
Supplier: Sunnyfield Mill, delivery note 40771, for PO-27455
Accepted:
- 6 sacks oats, gluten-free, 25 kg
- 2 bags cocoa powder 5 kg
- 4 sacks blue poppy seed 5 kg
- 3 cartons hazelnuts, roasted, 10 kg
Condition: all undamaged, best-before checked.
signed H. Wolfe, warehouse

INVOICE 27-11840 of 14/05/2027
Sunnyfield Mill Ltd to Whitecrumb, re your order PO-27455, delivery note 40771

| Item | Article | Quantity | Unit price | Amount |
|---|---|---|---|---|
| 1 | Oats, gluten-free, 25 kg sack | 6 | £47.50 | £285.00 |
| 2 | Cocoa powder, low fat, 5 kg bag | 2 | £49.00 | £98.00 |
| 3 | Blue poppy seed, 5 kg sack | 4 | £39.00 | £156.00 |
| 4 | Hazelnuts, roasted, 10 kg carton | 3 | £126.00 | £378.00 |

Total net: £917.00
plus 7 % VAT: £64.19
Invoice total: £981.19

Check the invoice.
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "working",
  "wrong_quantity",
  "wrong_price",
  "not_ordered",
  "open_deduction_gbp",
  "amount_due_gbp"
 ],
 "properties": {
  "working": {
   "type": "string"
  },
  "wrong_quantity": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "wrong_price": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "not_ordered": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "open_deduction_gbp": {
   "type": "number"
  },
  "amount_due_gbp": {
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
 "wrong_quantity": [],
 "wrong_price": [],
 "not_ordered": [
  "cocoa"
 ],
 "open_deduction_gbp": 0.0,
 "amount_due_gbp": 819.0
}
```

Why, as the case file's `solution` part says it:

```text
wrong_quantity: none – oats 6, blue poppy seed 4, hazelnuts 3 in order, goods received note and invoice.
wrong_price: none – prices of the three ordered articles as ordered.
not_ordered: cocoa – invoice item 2; the order lists no cocoa powder (rule 3: not paid even though delivered).
open_deduction_gbp: 0.
amount_due_gbp: 285.00 + 156.00 + 378.00 = 819.00.
```

### Medium: Two part deliveries, one line twice, freight

Case file: [`cases_en/matching/mittel-zwei-lieferungen-zeile-doppelt.case`](../../ai_serve_benchmark/cases_en/matching/mittel-zwei-lieferungen-zeile-doppelt.case). What it tests, in the case's own words: Two goods received notes and one invoice arranged by delivery note: one article appears under both delivery notes although it came only once, and freight is charged despite delivery free.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/matching/mittel-zwei-lieferungen-zeile-doppelt/request.json).

**User message**

```text
PURCHASE ORDER PO-27426 of 03/05/2027
Whitecrumb to Severnside Organic Wholesale Ltd

| Article | Quantity | Price per unit (net) |
|---|---|---|
| Cashew pieces, organic, 10 kg sack | 20 sacks | £82.00 |
| Oats, gluten-free, 25 kg sack | 10 sacks | £46.00 |
| Coconut oil, virgin, 10 kg bucket | 8 buckets | £56.50 |
| Blue poppy seed, 5 kg sack | 6 sacks | £38.00 |

Terms: delivered free, part deliveries allowed. Payment 14 days net.

GOODS RECEIVED NOTE GRN-0511-03 of 11/05/2027
Supplier: Severnside, delivery note 771204, for PO-27426
Accepted:
- 12 sacks cashew pieces 10 kg
- 10 sacks oats, gluten-free, 25 kg
- 8 buckets coconut oil, virgin, 10 kg
Remark: driver says the rest comes next week.
signed T. Brand, warehouse

GOODS RECEIVED NOTE GRN-0519-01 of 19/05/2027
Supplier: Severnside, delivery note 771388, for PO-27426
Accepted:
- 6 sacks blue poppy seed 5 kg
- 8 sacks cashew pieces 10 kg
Remark: no complaints.
signed T. Brand, warehouse

INVOICE INV-118903 of 20/05/2027
Severnside Organic Wholesale Ltd to Whitecrumb, re order PO-27426

| Item | Article | Quantity | Unit price | Amount |
|---|---|---|---|---|
| | Delivery note 771204 of 11/05/2027 | | | |
| 1 | Cashew pieces, organic, 10 kg sack | 12 | £82.00 | £984.00 |
| 2 | Oats, gluten-free, 25 kg sack | 10 | £46.00 | £460.00 |
| 3 | Coconut oil, virgin, 10 kg bucket | 8 | £56.50 | £452.00 |
| | Delivery note 771388 of 19/05/2027 | | | |
| 4 | Cashew pieces, organic, 10 kg sack | 8 | £82.00 | £656.00 |
| 5 | Oats, gluten-free, 25 kg sack | 10 | £46.00 | £460.00 |
| 6 | Blue poppy seed, 5 kg sack | 6 | £38.00 | £228.00 |
| 7 | Share of freight costs | 1 | £39.00 | £39.00 |

Total net: £3,279.00
plus 7 % VAT: £229.53
Invoice total: £3,508.53

Payable by 03/06/2027 without deduction.

Check the invoice.
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "working",
  "wrong_quantity",
  "wrong_price",
  "not_ordered",
  "open_deduction_gbp",
  "amount_due_gbp"
 ],
 "properties": {
  "working": {
   "type": "string"
  },
  "wrong_quantity": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "wrong_price": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "not_ordered": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "open_deduction_gbp": {
   "type": "number"
  },
  "amount_due_gbp": {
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
 "wrong_quantity": [
  "oats"
 ],
 "wrong_price": [],
 "not_ordered": [
  "freight"
 ],
 "open_deduction_gbp": 0.0,
 "amount_due_gbp": 2780.0
}
```

Why, as the case file's `solution` part says it:

```text
wrong_quantity: oats – ordered 10 sacks, accepted 10 (only GRN-0511-03), invoiced 10 + 10 = 20 (items 2 and 5). Cashew 12 + 8 = 20 is right.
wrong_price: none.
not_ordered: freight – terms of the order: delivered free; item 7 does not arise (rule 4).
open_deduction_gbp: 0.
amount_due_gbp: 20 × 82.00 + 10 × 46.00 + 8 × 56.50 + 6 × 38.00 = 1,640.00 + 460.00 + 452.00 + 228.00 = 2,780.00.
```

### Hard: Web shop invoice with gross prices

Case file: [`cases_en/matching/schwer-bruttopreise-zwei-steuersaetze.case`](../../ai_serve_benchmark/cases_en/matching/schwer-bruttopreise-zwei-steuersaetze.case). What it tests, in the case's own words: The invoice gives prices including VAT at two rates, the order net: prices must be converted back, plus carriage above the free-delivery threshold and a part quantity invoiced correctly.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/matching/schwer-bruttopreise-zwei-steuersaetze/request.json).

**User message**

```text
PURCHASE ORDER PO-27448 of 06/05/2027
Whitecrumb to Lindsay Bakery Supplies Ltd (ordered in the trade shop, customer account 18844)

| Article | Quantity | Price per unit (net, trade price list May 2027) |
|---|---|---|
| Cocoa powder, low fat, 5 kg bag | 6 bags | £46.00 |
| Blue poppy seed, 5 kg sack | 4 sacks | £38.00 |
| Agave syrup, 5 kg canister | 5 canisters | £27.00 |
| Baking paper sheets 40 × 60 cm, carton of 500 sheets | 10 cartons | £20.00 |
| Blank labels 60 × 40 mm, roll of 1,000 | 8 rolls | £12.00 |

Terms as per trade price list: free delivery from £500.00 net order value, below that £9.90 net per shipment. Payment 14 days.

GOODS RECEIVED NOTE of 12/05/2027
Supplier: Lindsay Bakery Supplies, 4 parcels by parcel service, for PO-27448
Accepted:
- 10 cartons baking paper sheets
- 6 bags cocoa powder 5 kg
- 6 rolls blank labels
- 5 canisters agave syrup 5 kg
- 4 sacks blue poppy seed 5 kg
Remark: according to the packing slip, 2 rolls of labels to follow.
signed T. Brand, warehouse

Lindsay Bakery Supplies Ltd – online shop for professionals
INVOICE No. 4000317752 of 12/05/2027
Customer account 18844 Whitecrumb, your order PO-27448
All prices in pounds including VAT. VAT codes: A = 19 %, B = 7 %.

| Item | Article | Quantity | Unit price | Total | VAT |
|---|---|---|---|---|---|
| 1 | Cocoa powder, low fat, 5 kg bag | 6 | 49.22 | 295.32 | B |
| 2 | Blue poppy seed, 5 kg sack | 4 | 42.80 | 171.20 | B |
| 3 | Agave syrup, 5 kg canister | 5 | 28.89 | 144.45 | B |
| 4 | Baking paper sheets 40 × 60 cm, carton of 500 sheets | 10 | 23.80 | 238.00 | A |
| 5 | Blank labels 60 × 40 mm, roll of 1,000 | 6 | 14.28 | 85.68 | A |
| 6 | Shipping | 1 | 11.78 | 11.78 | A |

Invoice total: £946.43

| VAT | Gross | Net | VAT amount |
|---|---|---|---|
| A 19 % | 335.46 | 281.90 | 53.56 |
| B 7 % | 610.97 | 571.00 | 39.97 |

Still outstanding from your order: 2 rolls blank labels, to be shipped.

Check the invoice.
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "working",
  "wrong_quantity",
  "wrong_price",
  "not_ordered",
  "open_deduction_gbp",
  "amount_due_gbp"
 ],
 "properties": {
  "working": {
   "type": "string"
  },
  "wrong_quantity": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "wrong_price": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "not_ordered": {
   "type": "array",
   "items": {
    "type": "string",
    "enum": [
     "cashew",
     "coconut_oil",
     "oats",
     "dates",
     "lemon_juice",
     "agave_syrup",
     "blueberries",
     "cocoa",
     "poppy_seed",
     "hazelnuts",
     "single_box",
     "crate",
     "cake_board",
     "labels",
     "baking_paper",
     "freight",
     "pallet_deposit"
    ]
   }
  },
  "open_deduction_gbp": {
   "type": "number"
  },
  "amount_due_gbp": {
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
 "wrong_quantity": [],
 "wrong_price": [
  "poppy_seed"
 ],
 "not_ordered": [
  "freight"
 ],
 "open_deduction_gbp": 0.0,
 "amount_due_gbp": 835.0
}
```

Why, as the case file's `solution` part says it:

```text
wrong_quantity: none – labels 6 rolls accepted and 6 invoiced (2 to follow); all other quantities as ordered.
wrong_price: poppy_seed – invoice £42.80 gross ÷ 1.07 = £40.00 net, ordered at £38.00. (Cocoa 49.22 ÷ 1.07 = 46.00; agave syrup 28.89 ÷ 1.07 = 27.00; baking paper 23.80 ÷ 1.19 = 20.00; labels 14.28 ÷ 1.19 = 12.00 are right.)
not_ordered: freight – order value net 276.00 + 152.00 + 135.00 + 200.00 + 96.00 = £859.00 ≥ £500.00, delivery free (rule 4).
open_deduction_gbp: 0.
amount_due_gbp: 6 × 46.00 + 4 × 38.00 + 5 × 27.00 + 10 × 20.00 + 6 × 12.00 = 276.00 + 152.00 + 135.00 + 200.00 + 72.00 = 835.00.
```
