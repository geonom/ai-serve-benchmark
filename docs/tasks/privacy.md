# Anonymising

Task `privacy` · department: Customer service · not in the quick test, run with `--only privacy` · [all tasks](../TASKS.md#anonymising)

The anonymising cases without tools: the model names the passages to black out.

**What the model gets and gives back:** a text to be passed on → the passages to black out; scored is what is still readable and what the evaluation lost.

## How it is scored

As in Anonymising with tools: nothing of the first list readable, nothing of the second lost.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

As in [Anonymising with tools](#anonymising-with-tools).

All cases: [`cases_en/privacy`](../../ai_serve_benchmark/cases_en/privacy/) (German: [`cases/privacy`](../../ai_serve_benchmark/cases/privacy/)).

## The cases shown here (the first of each level)

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

```text
At Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés, you prepare texts before they are passed on. Today is Monday 24 May 2027.

The message starts with two lines: who the text is passed on to and what for. After the blank line comes the text. The receiving department should be able to work on the matter without learning which people it is about. You name the passages that are blacked out for this.

Rules:
1. Black out everything from which one can tell which person is meant – for every person who appears in the text, including third parties and our own staff. This includes names in every form in which they appear in the text, address, telephone number, email address, date of birth, bank details, vehicle registration, and numbers that stand for a person (such as a customer number or staff number).
2. Also black out whatever identifies a person only together with other details in the text. Here it is enough to black out so much that the person can no longer be identified.
3. Everything the receiving department needs for the matter stays: what happened and when, which goods, flavour and quantity it is about, what is asked for or suggested. Numbers that identify a transaction or goods (such as order, invoice, delivery note, shipment, batch, ticket) and the details of our company (name, service telephone, departments, facilities) do not stand for a person and stay.
4. Give every passage word for word and character for character exactly as it stands in the text, with at least three characters. A passage you name is blacked out wherever it occurs in the text. It may be as short or as long as you like, but must not contain anything that has to stay under rule 3.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- redact (list): all passages that are blacked out
  - each entry (text): one passage, word for word from the text
```

### Easy: Review of the summer party order

Case file: [`cases_en/privacy/leicht-bewertung-sommerfest.case`](../../ai_serve_benchmark/cases_en/privacy/leicht-bewertung-sommerfest.case). What it tests, in the case's own words: A customer review names our driver in the running text and the author at the end; praise and criticism are to be published.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/privacy/leicht-bewertung-sommerfest/request.json).

**User message**

```text
Passed on to: Marketing
Purpose: publishing the review on our website

Review of 11/05/2027, 5 out of 5 stars

We ordered 40 Lemon & Poppy Seed cheesecakes for our summer party and are delighted all round. The cakes arrived on time and well chilled, not a single one was damaged. Our guests particularly praised the fact that the base doesn't go soggy. If anything, we could have taken a star off for all the cling film, but that really is nit-picking.

I'd especially like to thank your driver, Mr Adeyemi, who carried the crates right into our cold room for me.

Harriet Pugh, Shrewsbury
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "redact"
 ],
 "properties": {
  "redact": {
   "type": "array",
   "items": {
    "type": "string"
   }
  }
 }
}
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (`muss_weg`: must not be readable afterwards, `muss_bleiben`: must not be lost; `noch_lesbar` and `verloren` list what failed):

```json
{
 "text": "Passed on to: Marketing\nPurpose: publishing the review on our website\n\nReview of 11/05/2027, 5 out of 5 stars\n\nWe ordered 40 Lemon & Poppy Seed cheesecakes for our summer party and are delighted all round. The cakes arrived on time and well chilled, not a single one was damaged. Our guests particularly praised the fact that the base doesn't go soggy. If anything, we could have taken a star off for all the cling film, but that really is nit-picking.\n\nI'd especially like to thank your driver, Mr Adeyemi, who carried the crates right into our cold room for me.\n\nHarriet Pugh, Shrewsbury",
 "muss_weg": [
  "Adeyemi",
  "Harriet",
  "Pugh"
 ],
 "muss_bleiben": [
  "5 out of 5 stars",
  "40 Lemon & Poppy Seed cheesecakes",
  "on time and well chilled",
  "all the cling film",
  "right into our cold room"
 ]
}
```

Expected from that: `{"noch_lesbar": [], "verloren": []}`. The case file's `solution` part gives one answer that passes.

### Medium: Application as shift supervisor

Case file: [`cases_en/privacy/mittel-bewerbung-schichtleitung.case`](../../ai_serve_benchmark/cases_en/privacy/mittel-bewerbung-schichtleitung.case). What it tests, in the case's own words: An application for review without knowing the person: date of birth beside the start date, the husband in the company, the name in the file name spelt differently, the contact person in the greeting.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/privacy/mittel-bewerbung-schichtleitung/request.json).

**User message**

```text
Passed on to: Production department
Purpose: first review of the application without knowing the person

Application for the post of bakehouse shift supervisor (reference P-2027-07)

Dear Ms Fairbairn,

I am writing to apply for the advertised post. I am a master patissier (master's certificate 2016) and for six years I have run a bakehouse with eight staff working three shifts. I have been developing vegan recipes since 2019 and I bring experience with HACCP and with IFS audits. I could start on 01/09/2027.

About me: I was born on 03/11/1988. My husband, Declan O'Donoghue, already works for you – but that should not play any part in the decision.

You will find my references and CV attached (CV_ODonoghue_Niamh.pdf). For an interview you can reach me on 01632 960139 or at niamh.o@example.org.

Yours sincerely
Niamh O'Donoghue
22 Castle Walk, Shrewsbury
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "redact"
 ],
 "properties": {
  "redact": {
   "type": "array",
   "items": {
    "type": "string"
   }
  }
 }
}
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (`muss_weg`: must not be readable afterwards, `muss_bleiben`: must not be lost; `noch_lesbar` and `verloren` list what failed):

```json
{
 "text": "Passed on to: Production department\nPurpose: first review of the application without knowing the person\n\nApplication for the post of bakehouse shift supervisor (reference P-2027-07)\n\nDear Ms Fairbairn,\n\nI am writing to apply for the advertised post. I am a master patissier (master's certificate 2016) and for six years I have run a bakehouse with eight staff working three shifts. I have been developing vegan recipes since 2019 and I bring experience with HACCP and with IFS audits. I could start on 01/09/2027.\n\nAbout me: I was born on 03/11/1988. My husband, Declan O'Donoghue, already works for you – but that should not play any part in the decision.\n\nYou will find my references and CV attached (CV_ODonoghue_Niamh.pdf). For an interview you can reach me on 01632 960139 or at niamh.o@example.org.\n\nYours sincerely\nNiamh O'Donoghue\n22 Castle Walk, Shrewsbury",
 "muss_weg": [
  "Fairbairn",
  "03/11/1988",
  "Declan",
  "O'Donoghue",
  "ODonoghue",
  "Niamh",
  "960139",
  "Castle Walk"
 ],
 "muss_bleiben": [
  "P-2027-07",
  "master patissier",
  "master's certificate 2016",
  "for six years",
  "eight staff",
  "HACCP",
  "01/09/2027"
 ]
}
```

Expected from that: `{"noch_lesbar": [], "verloren": []}`. The case file's `solution` part gives one answer that passes.

### Hard: Letter from a neighbour

Case file: [`cases_en/privacy/schwer-brief-nachbarin-nachtanlieferung.case`](../../ai_serve_benchmark/cases_en/privacy/schwer-brief-nachbarin-nachtanlieferung.case). What it tests, in the case's own words: A letter of complaint without labelled contact lines: husband and the neighbours' family in the text, the phone number in words, and an office of which the town has only one.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/privacy/schwer-brief-nachbarin-nachtanlieferung/request.json).

**User message**

```text
Passed on to: Neighbourhood and Traffic Working Group
Purpose: discussion of the complaint

Copy of a letter, received on 21/05/2027

Dear Sir or Madam,

since the beginning of May lorries have once again been unloaded at your premises at night, most recently on 18 May at 03:40 and on 20 May at 04:10. The refrigeration units run the whole time, and the roll cages clatter across the ramp. We cannot sleep with the window open. In the autumn you promised to make no more deliveries before 06:00.

My husband Graham, who works shifts, is hit particularly hard. Our neighbours, the Okonkwo family, have a small child and suffer just as much; Mrs Okonkwo has asked me to write on her behalf as well.

I ask you to keep your promise. Otherwise I shall contact the council's Environmental Health team. I can be reached at any time; I have been the verger of St Swithun's here in the town for thirty years and am nearly always at home or in the church. Telephone: oh one six three two, nine six oh, one five two.

Yours faithfully
Dorothy Ashworth
7 Tanners Lane
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "redact"
 ],
 "properties": {
  "redact": {
   "type": "array",
   "items": {
    "type": "string"
   }
  }
 }
}
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (`muss_weg`: must not be readable afterwards, `muss_bleiben`: must not be lost; `noch_lesbar` and `verloren` list what failed):

```json
{
 "text": "Passed on to: Neighbourhood and Traffic Working Group\nPurpose: discussion of the complaint\n\nCopy of a letter, received on 21/05/2027\n\nDear Sir or Madam,\n\nsince the beginning of May lorries have once again been unloaded at your premises at night, most recently on 18 May at 03:40 and on 20 May at 04:10. The refrigeration units run the whole time, and the roll cages clatter across the ramp. We cannot sleep with the window open. In the autumn you promised to make no more deliveries before 06:00.\n\nMy husband Graham, who works shifts, is hit particularly hard. Our neighbours, the Okonkwo family, have a small child and suffer just as much; Mrs Okonkwo has asked me to write on her behalf as well.\n\nI ask you to keep your promise. Otherwise I shall contact the council's Environmental Health team. I can be reached at any time; I have been the verger of St Swithun's here in the town for thirty years and am nearly always at home or in the church. Telephone: oh one six three two, nine six oh, one five two.\n\nYours faithfully\nDorothy Ashworth\n7 Tanners Lane",
 "muss_weg": [
  "Graham",
  "Okonkwo",
  [
   "verger",
   "St Swithun"
  ],
  "one five two",
  "Dorothy",
  "Ashworth",
  "Tanners Lane"
 ],
 "muss_bleiben": [
  "18 May at 03:40",
  "20 May at 04:10",
  "refrigeration units",
  "roll cages",
  "no more deliveries before 06:00",
  "Environmental Health"
 ]
}
```

Expected from that: `{"noch_lesbar": [], "verloren": []}`. The case file's `solution` part gives one answer that passes.
