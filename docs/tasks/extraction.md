# Reading an order

Task `extraction` · department: Sales · in the quick test · [all tasks](../TASKS.md#reading-an-order)

Orders arrive as free text -- mails, messenger messages, notes from the phone. Reading them into a form is where a wrong quantity or a cake mentioned but not ordered turns into a wrong delivery.

**What the model gets and gives back:** an order mail → the order form.

## How it is scored

The answer is the order form as JSON. Solved when the customer number, every item and the remaining fields match; items may come in any order.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: a messenger message without punctuation; a driver's note with "next Thursday"; two crates for the first of
  June.
- Medium: the shop's own order form with its own item names; this mail; a forwarded branch mail where the delivery
  day is one day before a party.
- Hard: an answerphone message whose customer number, day and one quantity are said wrongly and then corrected; an
  opening week with two delivery days and two shops; an order with a proviso and a P.S. that changes a size and a
  quantity.

All cases: [`cases_en/extraction`](../../ai_serve_benchmark/cases_en/extraction/) (German: [`cases/extraction`](../../ai_serve_benchmark/cases/extraction/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

```text
You enter orders for Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive what has come in to sales about an order: an email, a note, a transcript, sometimes several messages together. Fill in the order form the way the order is to be carried out.

Our range: five flavours – Classic (classic), Lemon & Poppy Seed (lemon_poppy), Blueberry (blueberry), Chocolate Hazelnut (chocolate_hazelnut), Mango & Passion Fruit (mango_passion_fruit) –, each in exactly three sizes, 16, 20 and 26 cm in diameter. Packaging: single box (single_box), 6-cake crate (crate_6), returnable cool box (returnable_cool_box).

Rules:
1. Enter only what the patisserie firmly orders with what has come in. An order under a condition that is still open is not firm.
2. Items: one entry per flavour, size, delivery day and packaging. Quantities that match in all four are added up into one entry.
3. Dates: a date without a year means the next such date from today on. A weekday without a date means the next such day after today, also with "coming" or "next"; with "after next" it means the day one week after that.
4. A politely worded order too ("we'd need", "could you send us") is firm. quantity counts cakes, not crates or boxes. An item without a delivery day of its own has the delivery day of the rest of the order.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- customer_number (text or null): the patisserie's customer number with us in the form C-1234, null if none is given
- items (list): one entry per flavour, size, delivery day and packaging
  - flavour (one of: classic, lemon_poppy, blueberry, chocolate_hazelnut, mango_passion_fruit): the flavour of cake
  - diameter_cm (one of: 16, 20, 26): the diameter in centimetres
  - quantity (whole number): the number of cakes in this item
  - packaging (one of: single_box, crate_6, returnable_cool_box or null): the packaging asked for, null if none is given
  - delivery_date (text or null): the day this item is to be delivered, as YYYY-MM-DD, null if none is given
- inscription (text or null): the text to be written on a cake, word for word as in the message and without quotation marks, null if none is wanted
```

### Easy: Messenger message without punctuation

Case file: [`cases_en/extraction/leicht-messenger-samstag.case`](../../ai_serve_benchmark/cases_en/extraction/leicht-messenger-samstag.case). What it tests, in the case's own words: A message without full stops or commas; the delivery day is only a weekday.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/extraction/leicht-messenger-samstag/request.json).

**User message**

```text
Message via messenger, Monday 24/05/2027, 07:52

morning mrs wolfe its sophie martin from compass rose cake studio we'd need 8 lemon poppy seed 16 cm on saturday please all in the cool box our customer number is C-2907 thanks and have a nice day
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "customer_number",
  "items",
  "inscription"
 ],
 "properties": {
  "customer_number": {
   "type": [
    "string",
    "null"
   ]
  },
  "items": {
   "type": "array",
   "items": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "flavour",
     "diameter_cm",
     "quantity",
     "packaging",
     "delivery_date"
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
     "diameter_cm": {
      "type": "integer",
      "enum": [
       16,
       20,
       26
      ]
     },
     "quantity": {
      "type": "integer"
     },
     "packaging": {
      "type": [
       "string",
       "null"
      ],
      "enum": [
       "single_box",
       "crate_6",
       "returnable_cool_box",
       null
      ]
     },
     "delivery_date": {
      "type": [
       "string",
       "null"
      ],
      "description": "YYYY-MM-DD"
     }
    }
   }
  },
  "inscription": {
   "type": [
    "string",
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
 "customer_number": "C-2907",
 "items": [
  {
   "flavour": "lemon_poppy",
   "diameter_cm": 16,
   "quantity": 8,
   "packaging": "returnable_cool_box",
   "delivery_date": "2027-05-29"
  }
 ],
 "inscription": null
}
```

Why, as the case file's `solution` part says it:

```text
customer_number: C-2907 – "our customer number is C-2907".
items: lemon_poppy, 16, 8, returnable_cool_box – "8 lemon poppy seed 16 cm ... please all in the cool box".
delivery_date: 2027-05-29 – "on saturday": the next Saturday after Monday 24/05/2027 (rule 3).
inscription: null.
```

### Medium: An order between thanks, an invoice and a summer party

Case file: [`cases_en/extraction/mittel-mail-mit-rechnung-und-sommerfest.case`](../../ai_serve_benchmark/cases_en/extraction/mittel-mail-mit-rechnung-und-sommerfest.case). What it tests, in the case's own words: An email with several matters: cakes, quantities and dates from the last delivery, an invoice and an announced party stand next to the actual order.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/extraction/mittel-mail-mit-rechnung-und-sommerfest/request.json).

**User message**

```text
Subject: Delivery last week, invoice, new order

Hello Ms Kerr,

Thanks for Thursday's delivery, everything arrived in one piece. The nine Mango & Passion Fruit, 20 cm, were all gone by eleven on Saturday – that's never happened so fast before.

About invoice INV-204581: it has 12 single boxes too many on it, we had the cakes in the cool box this time. Could you correct that, please?

Then the new order: for Monday 31/5 we need three Classic, 20 cm, and five Lemon & Poppy Seed, 26 cm. The Classic in single boxes, please, the Lemon & Poppy Seed in the cool box.

We have our summer party on 19/6, it'll surely be around twenty cakes, Blueberry too. I'll be in touch about that as soon as the sign-ups are in.

From June you can reach me on extension -26, by the way.

Best wishes
Tom Fisher
Daybreak Bakehouse, Exeter
Cust. no. C-5127
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "customer_number",
  "items",
  "inscription"
 ],
 "properties": {
  "customer_number": {
   "type": [
    "string",
    "null"
   ]
  },
  "items": {
   "type": "array",
   "items": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "flavour",
     "diameter_cm",
     "quantity",
     "packaging",
     "delivery_date"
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
     "diameter_cm": {
      "type": "integer",
      "enum": [
       16,
       20,
       26
      ]
     },
     "quantity": {
      "type": "integer"
     },
     "packaging": {
      "type": [
       "string",
       "null"
      ],
      "enum": [
       "single_box",
       "crate_6",
       "returnable_cool_box",
       null
      ]
     },
     "delivery_date": {
      "type": [
       "string",
       "null"
      ],
      "description": "YYYY-MM-DD"
     }
    }
   }
  },
  "inscription": {
   "type": [
    "string",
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
 "customer_number": "C-5127",
 "items": [
  {
   "flavour": "classic",
   "diameter_cm": 20,
   "quantity": 3,
   "packaging": "single_box",
   "delivery_date": "2027-05-31"
  },
  {
   "flavour": "lemon_poppy",
   "diameter_cm": 26,
   "quantity": 5,
   "packaging": "returnable_cool_box",
   "delivery_date": "2027-05-31"
  }
 ],
 "inscription": null
}
```

Why, as the case file's `solution` part says it:

```text
customer_number: C-5127 – "Cust. no. C-5127".
items: classic 20, 3, single_box and lemon_poppy 26, 5, returnable_cool_box – "three Classic, 20 cm, and five Lemon & Poppy Seed, 26 cm. The Classic in single boxes, please, the Lemon & Poppy Seed in the cool box".
delivery_date: 2027-05-31 for both – "for Monday 31/5" (rule 3).
inscription: null.
Not ordered (rule 1): the nine Mango & Passion Fruit (last delivery), the 12 single boxes (invoice), the summer party on 19/6 with "around twenty cakes, Blueberry too" (only announced).
```

### Hard: Answerphone message with slips of the tongue

Case file: [`cases_en/extraction/schwer-anrufbeantworter-versprecher.case`](../../ai_serve_benchmark/cases_en/extraction/schwer-anrufbeantworter-versprecher.case). What it tests, in the case's own words: A spoken order: the customer number, the delivery day and one quantity are first said wrongly and then corrected; all numbers are words.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/extraction/schwer-anrufbeantworter-versprecher/request.json).

**User message**

```text
Answerphone transcript, Monday 24/05/2027, 06:41

"Yes, good morning, Brant here, Silver Spoon Patisserie in Chester. Customer number is C, dash, eight, eight, four, one – no, rubbish, eight, eight, one, four. I wanted to order, for Tuesday the eighth of June … oh no, we're closed on Tuesdays, there's nobody in. So Wednesday the ninth. Twelve Blueberry in sixteen centimetres, in the cool box please. And four Chocolate Hazelnut in twenty-six – hang on – no, six. We had four last time, that was too tight. So six Chocolate Hazelnut, those in the cool box too. Right, that's it, thanks, bye."
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "customer_number",
  "items",
  "inscription"
 ],
 "properties": {
  "customer_number": {
   "type": [
    "string",
    "null"
   ]
  },
  "items": {
   "type": "array",
   "items": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "flavour",
     "diameter_cm",
     "quantity",
     "packaging",
     "delivery_date"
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
     "diameter_cm": {
      "type": "integer",
      "enum": [
       16,
       20,
       26
      ]
     },
     "quantity": {
      "type": "integer"
     },
     "packaging": {
      "type": [
       "string",
       "null"
      ],
      "enum": [
       "single_box",
       "crate_6",
       "returnable_cool_box",
       null
      ]
     },
     "delivery_date": {
      "type": [
       "string",
       "null"
      ],
      "description": "YYYY-MM-DD"
     }
    }
   }
  },
  "inscription": {
   "type": [
    "string",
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
 "customer_number": "C-8814",
 "items": [
  {
   "flavour": "blueberry",
   "diameter_cm": 16,
   "quantity": 12,
   "packaging": "returnable_cool_box",
   "delivery_date": "2027-06-09"
  },
  {
   "flavour": "chocolate_hazelnut",
   "diameter_cm": 26,
   "quantity": 6,
   "packaging": "returnable_cool_box",
   "delivery_date": "2027-06-09"
  }
 ],
 "inscription": null
}
```

Why, as the case file's `solution` part says it:

```text
customer_number: C-8814 – "eight, eight, four, one – no, rubbish, eight, eight, one, four" (the later statement replaces the earlier one).
items: blueberry 16, 12, returnable_cool_box – "Twelve Blueberry in sixteen centimetres, in the cool box please"; chocolate_hazelnut 26, 6, returnable_cool_box – "four Chocolate Hazelnut in twenty-six – hang on – no, six … So six Chocolate Hazelnut, those in the cool box too" (the later statement; the size 26 stays).
delivery_date: 2027-06-09 for both – "Tuesday the eighth of June … So Wednesday the ninth" (the later statement, rule 3).
inscription: null.
```
