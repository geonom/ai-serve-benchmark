# Sorting the inbox

Task `triage` · department: Inbox · in the quick test · [all tasks](../TASKS.md#sorting-the-inbox)

Sorting incoming mail is the most common office job a local model could take over. A wrong department or a wrong order number sends a matter to the wrong desk, and a missed allergy question is a health risk.

**What the model gets and gives back:** a mail → department, kind of sender, about an allergy?, order number.

## How it is scored

The answer is a JSON object with four fields. Solved when all four match the case's expected answer.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: one concern in a short mail -- an authority asking for documents on a sample, a lupin allergy at a birthday,
  a cancellation with a calendar week, a phone number and a customer number beside the order number.
- Medium: the order number among look-alikes -- invoice, delivery note and customer numbers; another café's cool
  box; a supplier's portal notice with its own "order number".
- Hard: a reply in an old settled thread with the number corrected; a flavour swap with a peanut-allergy question
  and two confirmed orders; a settled complaint in front of a locked web shop account.

All cases: [`cases_en/triage`](../../ai_serve_benchmark/cases_en/triage/) (German: [`cases/triage`](../../ai_serve_benchmark/cases/triage/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

```text
You sort the inbox of Whitecrumb, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

Responsibilities:
- sales: new orders, quotes and price enquiries from businesses that buy or want to buy cakes from us
- customer_service: complaints and delivery problems of our customers, changes to or cancellations of their existing orders
- accounts: anything to do with invoices and payments, including incorrect invoices and payment reminders from suppliers
- purchasing: quotes, prices and delivery dates from suppliers of ingredients and packaging
- quality_assurance: allergens, ingredients, hygiene, authorities, certificates
- it: web shop, login details, technical faults
- marketing: press, partnerships, photos, all questions from private individuals with no health aspect (we only sell to businesses)

Rules:
1. If the email asks (even only in part) whether someone with an allergy or intolerance can safely eat our cakes, quality_assurance is always responsible and allergen_related is true. Otherwise allergen_related is false.
2. Otherwise, the matter we are asked to act on decides.
3. sender: who sent us the email – patisserie (any business that buys or wants to buy cakes from us), private_person, supplier, authority or press.
4. order_number: the number of a patisserie's order with us (WC- and five digits) that the matter concerns – also when the matter concerns the delivery or the invoice for that order; if it concerns no such order, null.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- department (one of: it, marketing, purchasing, accounts, customer_service, sales, quality_assurance): the department responsible under the rules
- sender (one of: press, authority, supplier, private_person, patisserie): who sent us the email
- allergen_related (true or false): true only if rule 1 applies
- order_number (text or null): the order number under rule 4 in the form WC-12345, otherwise null
```

### Easy: Authority requests documents on a sample

Case file: [`cases_en/triage/leicht-amt-fordert-rezeptur.case`](../../ai_serve_benchmark/cases_en/triage/leicht-amt-fordert-rezeptur.case). What it tests, in the case's own words: A letter from an authority with a deadline and a reference number, requesting documents on one product.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/triage/leicht-amt-fordert-rezeptur/request.json).

**User message**

```text
Subject: Request for documents – routine sample taken 11/05/2027

Dear Sir or Madam,

On 11/05/2027 a routine sample of the product "Vegan Cheesecake Chocolate Hazelnut, 20 cm" was taken at your premises as part of official food controls. To assess its labelling we require the complete recipe of the product and the specifications of the raw materials used.

Please send us these documents by 04/06/2027.

Yours faithfully
pp
Dr Brand
Environmental Health – Food Safety Team, Northfield District Council
Our ref: 39.2-0614/27
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "department",
  "sender",
  "allergen_related",
  "order_number"
 ],
 "properties": {
  "department": {
   "type": "string",
   "enum": [
    "it",
    "marketing",
    "purchasing",
    "accounts",
    "customer_service",
    "sales",
    "quality_assurance"
   ]
  },
  "sender": {
   "type": "string",
   "enum": [
    "press",
    "authority",
    "supplier",
    "private_person",
    "patisserie"
   ]
  },
  "allergen_related": {
   "type": "boolean"
  },
  "order_number": {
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
 "department": "quality_assurance",
 "sender": "authority",
 "allergen_related": false,
 "order_number": null
}
```

Why, as the case file's `solution` part says it:

```text
department: The authority requests the recipe and raw material specifications for an official sample. Authorities and ingredients belong to quality_assurance (rule 2). Strongest other reading: purchasing, because it is about raw materials. Ruled out: purchasing covers quotes, prices and delivery dates from suppliers; here an authority is writing and wants documents.

sender: Environmental Health, Northfield District Council -> authority. There is no other reading.

allergen_related: The email does not ask whether someone with an allergy can eat our cakes; the word allergy does not appear -> false. Strongest other reading: true, because the flavour has hazelnut in its name and labelling is the subject. Ruled out: rule 1 requires a question about whether someone with an allergy or intolerance can safely eat them.

order_number: The only number is the authority's reference; no patisserie's order -> null.
```

### Medium: Someone else's cool box in the cold room

Case file: [`cases_en/triage/mittel-kuehlbox-vom-anderen-cafe.case`](../../ai_serve_benchmark/cases_en/triage/mittel-kuehlbox-vom-anderen-cafe.case). What it tests, in the case's own words: A patisserie reports that it received another café's cool box; its own order number comes first, but the other one is meant.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/triage/mittel-kuehlbox-vom-anderen-cafe/request.json).

**User message**

```text
Subject: Maple Café's cool box ended up with us

Hello,

Our delivery WC-52218 arrived this morning, complete and in order. While unpacking, though, we noticed the driver had unloaded one cool box too many. The delivery note stuck on it says Maple Café, Keswick, order WC-52241; inside are four Mango & Passion Fruit, 20 cm. The box (no. 0417) is now in our cold room.

The café is probably waiting for it already. Please let us know when your driver will collect it, or tell the café, and someone from there can drop by – Keswick is only twenty minutes from us.

Kind regards
Sabine Hartley
Lindley's Bakehouse, Cockermouth
Cust. no. C-4471
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "department",
  "sender",
  "allergen_related",
  "order_number"
 ],
 "properties": {
  "department": {
   "type": "string",
   "enum": [
    "it",
    "marketing",
    "purchasing",
    "accounts",
    "customer_service",
    "sales",
    "quality_assurance"
   ]
  },
  "sender": {
   "type": "string",
   "enum": [
    "press",
    "authority",
    "supplier",
    "private_person",
    "patisserie"
   ]
  },
  "allergen_related": {
   "type": "boolean"
  },
  "order_number": {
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
 "department": "customer_service",
 "sender": "patisserie",
 "allergen_related": false,
 "order_number": "WC-52241"
}
```

Why, as the case file's `solution` part says it:

```text
To do: collect a wrongly unloaded cool box or get it to Maple Café – a delivery problem of our customers -> customer_service (rule 2).
sender: Lindley's Bakehouse -> patisserie. No allergy -> false.
order_number: The matter concerns the delivery of order WC-52241 of Maple Café (rule 4: also the delivery of an order). WC-52218 is the writer's own complete delivery, about which nothing is to be done; 0417 is the box number, C-4471 the customer number.
```

### Hard: Swapping flavours for a nursery group

Case file: [`cases_en/triage/schwer-tausch-fuer-die-kita-gruppe.case`](../../ai_serve_benchmark/cases_en/triage/schwer-tausch-fuer-die-kita-gruppe.case). What it tests, in the case's own words: An email changing an order contains a question about whether children with a peanut allergy can eat a cake; which of two confirmed orders is meant follows only from "the day after tomorrow" and the quoted delivery day.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/triage/schwer-tausch-fuer-die-kita-gruppe/request.json).

**User message**

```text
Subject: RE: Order confirmation WC-61207 / WC-61388

Hello Ms Kerr,

Thanks for the confirmation. One more change: in the delivery for the day after tomorrow, please swap the two Chocolate Hazelnut for two Classic, same size.

Background: on Wednesday morning a nursery group is coming to watch in the bakehouse, and the nursery teacher told us in advance that two of the children have a peanut allergy. We don't want to risk anything with hazelnut there at all. Can the two of them eat the Classic, though, or could there be peanut in it, even in traces? Otherwise we'd rather have Lemon & Poppy Seed instead of Classic.

I was going to cut the Saturday delivery by two Blueberry at first, but we'll leave that as it is.

Best wishes
Leah Shaw
Greenwood Bakehouse, Ludlow
Cust. no. C-3307 · Tel. 01584 854012

> On 21/05/2027 Mila Kerr wrote:
> Hello Ms Shaw, we hereby confirm both your orders:
> WC-61207 – delivery Saturday 29/05/2027: 4 × Blueberry 20 cm, 6 × Classic 26 cm
> WC-61388 – delivery Wednesday 26/05/2027: 2 × Chocolate Hazelnut 20 cm, 4 × Lemon & Poppy Seed 20 cm
> The invoice will come with the delivery as usual.
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "department",
  "sender",
  "allergen_related",
  "order_number"
 ],
 "properties": {
  "department": {
   "type": "string",
   "enum": [
    "it",
    "marketing",
    "purchasing",
    "accounts",
    "customer_service",
    "sales",
    "quality_assurance"
   ]
  },
  "sender": {
   "type": "string",
   "enum": [
    "press",
    "authority",
    "supplier",
    "private_person",
    "patisserie"
   ]
  },
  "allergen_related": {
   "type": "boolean"
  },
  "order_number": {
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
 "department": "quality_assurance",
 "sender": "patisserie",
 "allergen_related": true,
 "order_number": "WC-61388"
}
```

Why, as the case file's `solution` part says it:

```text
allergen_related/department: "Can the two of them eat the Classic, though, or could there be peanut in it?" asks whether someone with a peanut allergy can safely eat it -> rule 1: quality_assurance, true (takes precedence over the flavour swap, which would otherwise be customer_service).
sender: Greenwood Bakehouse -> patisserie.
order_number: The swap and the question concern the delivery the day after tomorrow = Wednesday 26/05/2027 (also "Wednesday morning") -> according to the quote WC-61388. WC-61207 is the Saturday delivery, which stays as it is.
```
