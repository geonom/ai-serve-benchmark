# Reading pictures

Task `vision` · department: Goods receipt · in the quick test · [all tasks](../TASKS.md#reading-pictures)

Goods receipt reads labels, delivery notes and charts as photos. A misread quantity or best-before date goes straight into the stock.

**What the model gets and gives back:** a picture → the values asked for.

## How it is scored

Solved when every field matches. A model that takes no pictures (the server refuses the first picture) is noted as such, not scored 0.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: a date under a stamp; a label as a skewed phone photo; a delivery note as a phone photo.
- Medium: three labels of which one is past its date; this chart; a dense delivery note with a quantity corrected by
  hand.
- Hard: a stamped delivery note on a poor photo with a second note at the edge; an invoice with one miscalculated
  line; two weeks of sales compared.

All cases: [`cases_en/vision`](../../ai_serve_benchmark/cases_en/vision/) (German: [`cases/vision`](../../ai_serve_benchmark/cases/vision/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here). Pictures are replaced by their file names in the request files; they are sent as base64 data URLs.

**System message** (the same for every case of this task)

```text
You work in goods-in and quality assurance at Whitecrumb, a bakery making vegan cheesecakes. Today is Monday 24 May 2027.

Read the details asked for from the picture. Dates as YYYY-MM-DD, cake flavours as one of: classic, lemon_poppy, blueberry, chocolate_hazelnut, mango_passion_fruit.

Answer only with the JSON object.
```

### Easy: A date under a stamp

Case file: [`cases_en/vision/leicht-datum-unter-stempel.case`](../../ai_serve_benchmark/cases_en/vision/leicht-datum-unter-stempel.case). What it tests, in the case's own words: A date with a stamp lying over it.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/vision/leicht-datum-unter-stempel/request.json).

**User message** -- the pictures, then the text:

<img src="../../ai_serve_benchmark/cases_en/vision/leicht-datum-unter-stempel.jpg" alt="leicht-datum-unter-stempel.jpg" width="480">

[`leicht-datum-unter-stempel.jpg`](../../ai_serve_benchmark/cases_en/vision/leicht-datum-unter-stempel.jpg)

```text
Until when is the certificate valid, and what is the registration number?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "valid_until",
  "registration_number"
 ],
 "properties": {
  "valid_until": {
   "type": "string",
   "description": "YYYY-MM-DD"
  },
  "registration_number": {
   "type": "string"
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "valid_until": "2027-09-25",
 "registration_number": "GB-30168"
}
```

Why, as the case file's `solution` part says it:

```text
Read off the picture (see expected); the picture was drawn once and is fixed.
```

### Medium: A bar chart without numbers: read off the grid

Case file: [`cases_en/vision/mittel-diagramm-ohne-zahlen.case`](../../ai_serve_benchmark/cases_en/vision/mittel-diagramm-ohne-zahlen.case). What it tests, in the case's own words: Bars without numbers, to be read off the grid.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/vision/mittel-diagramm-ohne-zahlen/request.json).

**User message** -- the pictures, then the text:

<img src="../../ai_serve_benchmark/cases_en/vision/mittel-diagramm-ohne-zahlen.png" alt="mittel-diagramm-ohne-zahlen.png" width="480">

[`mittel-diagramm-ohne-zahlen.png`](../../ai_serve_benchmark/cases_en/vision/mittel-diagramm-ohne-zahlen.png)

```text
How many Blueberry cakes were sold, and which flavour sold the least?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "quantity",
  "least_sold"
 ],
 "properties": {
  "quantity": {
   "type": "integer"
  },
  "least_sold": {
   "type": "string",
   "enum": [
    "classic",
    "lemon_poppy",
    "blueberry",
    "chocolate_hazelnut",
    "mango_passion_fruit"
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
 "quantity": 90,
 "least_sold": "mango_passion_fruit"
}
```

Why, as the case file's `solution` part says it:

```text
Read off the picture (see expected); the picture was drawn once and is fixed.
```

### Hard: A stamped delivery note on a poor photo

Case file: [`cases_en/vision/schwer-lieferschein-gestempelt.case`](../../ai_serve_benchmark/cases_en/vision/schwer-lieferschein-gestempelt.case). What it tests, in the case's own words: A stamp over the table, a poorer photo, a second delivery note sticking into the picture, one number corrected.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/vision/schwer-lieferschein-gestempelt/request.json).

**User message** -- the pictures, then the text:

<img src="../../ai_serve_benchmark/cases_en/vision/schwer-lieferschein-gestempelt.jpg" alt="schwer-lieferschein-gestempelt.jpg" width="480">

[`schwer-lieferschein-gestempelt.jpg`](../../ai_serve_benchmark/cases_en/vision/schwer-lieferschein-gestempelt.jpg)

```text
What is the number of the delivery note, what delivery date does it bear, and how many cakes of each flavour were delivered?
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "delivery_note",
  "delivery_date",
  "items"
 ],
 "properties": {
  "delivery_note": {
   "type": "string"
  },
  "delivery_date": {
   "type": "string",
   "description": "YYYY-MM-DD"
  },
  "items": {
   "type": "array",
   "items": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "flavour",
     "quantity"
    ],
    "properties": {
     "flavour": {
      "type": "string",
      "enum": [
       "classic",
       "lemon_poppy",
       "blueberry",
       "chocolate_hazelnut",
       "mango_passion_fruit"
      ]
     },
     "quantity": {
      "type": "integer"
     }
    }
   }
  }
 }
}
```

</details>

**What counts as solved**

The expected answer:

```json
{
 "delivery_note": "LS-91822",
 "delivery_date": "2027-05-24",
 "items": [
  {
   "flavour": "mango_passion_fruit",
   "quantity": 5
  },
  {
   "flavour": "blueberry",
   "quantity": 11
  },
  {
   "flavour": "lemon_poppy",
   "quantity": 4
  },
  {
   "flavour": "chocolate_hazelnut",
   "quantity": 3
  }
 ]
}
```

Why, as the case file's `solution` part says it:

```text
Read off the picture (see expected); the picture was drawn once and is fixed.
```
