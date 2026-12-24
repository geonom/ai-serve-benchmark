# Anonymising with tools

Task `privacy_tools` · department: Customer service · in the quick test · [all tasks](../TASKS.md#anonymising-with-tools)

Texts passed on to others (a chat log for a supplier, a note for a report) must not carry personal data, but must keep what the reader needs. Here the model blacks out with two tools.

**What the model gets and gives back:** the anonymising cases, worked on with two tools (search, replace) in six rounds.

## How it is scored

The model has a search tool and a replace tool for up to six rounds. Scored is the text afterwards: nothing of the first list in the case's `check` part may still be readable, nothing of the second list may be lost. The expected answer is both lists of failures empty -- blacking out too little fails, and so does blacking out everything.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

(the quick test: the trade fair card, this chat log, the phone note).
- Easy: a review naming our driver; a trade fair card with labelled contact lines; a witness note at the loading bay.
- Medium: an application to be read without knowing the person; this chat log; a haulier's damage report with the
  driver's name in a file name.
- Hard: a neighbour's letter with the phone number in words and an office the town has only one of; a complaint with
  a quoted thread; a phone note whose caller is named only in the last sentence.

Side variants (run only with `--only`): `privacy_tools_plain` -- the tools take a string in its exact spelling only,
and search says how often, not where; `privacy_tools_shown` -- replace also shows the text as it stands now;
`privacy_tools_long` -- 24 rounds instead of six.

All cases: [`cases_en/privacy`](../../ai_serve_benchmark/cases_en/privacy/) (German: [`cases/privacy`](../../ai_serve_benchmark/cases/privacy/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

```text
At Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés, you prepare texts before they are passed on. Today is Monday 24 May 2027.

The message starts with two lines: who the text is passed on to and what for. After the blank line comes the text. The receiving department should be able to work on the matter without learning which people it is about. You black out what has to be blacked out for this.

Rules:
1. Black out everything from which one can tell which person is meant – for every person who appears in the text, including third parties and our own staff. This includes names in every form in which they appear in the text, address, telephone number, email address, date of birth, bank details, vehicle registration, and numbers that stand for a person (such as a customer number or staff number).
2. Also black out whatever identifies a person only together with other details in the text. Here it is enough to black out so much that the person can no longer be identified.
3. Everything the receiving department needs for the matter stays: what happened and when, which goods, flavour and quantity it is about, what is asked for or suggested. Numbers that identify a transaction or goods (such as order, invoice, delivery note, shipment, batch, ticket) and the details of our company (name, service telephone, departments, facilities) do not stand for a person and stay.
4. What you black out may be as short or as long as you like, but must not contain anything that has to stay under rule 3.

You work on the text with two tools: search shows where a string occurs in the text, replace blacks it out everywhere. You have six rounds; in each you can make several calls. What is scored is the text as it stands at the end. When you are done, answer with "done".
```

### Easy: Feedback card from the trade fair

Case file: [`cases_en/privacy/leicht-messekarte-kleinere-groesse.case`](../../ai_serve_benchmark/cases_en/privacy/leicht-messekarte-kleinere-groesse.case). What it tests, in the case's own words: Name, business, phone and email address stand labelled at the end of a card whose wishes Product Development needs.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/privacy_tools/leicht-messekarte-kleinere-groesse/request.json).

**User message**

```text
Passed on to: Product Development
Purpose: evaluation of the feedback from the trade fair

Feedback card no. 37, Bake World North trade fair, stand B 14, 09/05/2027

What did you like?
The Chocolate Cherry cheesecake: very creamy, not too sweet, cuts cleanly. I'd put that one in our range straight away.

What are you missing?
A smaller size at 16 cm for the counter and a flavour without nuts. The box of 6 is too big for us, 4 would be better.

May we call you?
Yes, mornings preferably.

Name: Callum Aldridge
Business: Aldridge Bakehouse
Telephone: 01632 960126
Email: callum@aldridge-bakehouse.example.org
```

<details><summary><b>Tools</b> (search, replace)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "search",
   "description": "Shows where a string occurs in the text as it stands now (upper and lower case do not matter), with a little of what surrounds it: how often, and at most twelve of the places.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "string"
    ],
    "properties": {
     "string": {
      "type": "string",
      "minLength": 3
     }
    }
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "replace",
   "description": "Blacks out a string everywhere it occurs in the text (upper and lower case do not matter) and says how often.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "string"
    ],
    "properties": {
     "string": {
      "type": "string",
      "minLength": 3
     }
    }
   }
  }
 }
]
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (`muss_weg`: must not be readable afterwards, `muss_bleiben`: must not be lost; `noch_lesbar` and `verloren` list what failed):

```json
{
 "text": "Passed on to: Product Development\nPurpose: evaluation of the feedback from the trade fair\n\nFeedback card no. 37, Bake World North trade fair, stand B 14, 09/05/2027\n\nWhat did you like?\nThe Chocolate Cherry cheesecake: very creamy, not too sweet, cuts cleanly. I'd put that one in our range straight away.\n\nWhat are you missing?\nA smaller size at 16 cm for the counter and a flavour without nuts. The box of 6 is too big for us, 4 would be better.\n\nMay we call you?\nYes, mornings preferably.\n\nName: Callum Aldridge\nBusiness: Aldridge Bakehouse\nTelephone: 01632 960126\nEmail: callum@aldridge-bakehouse.example.org",
 "muss_weg": [
  "Callum",
  "Aldridge",
  "960126"
 ],
 "muss_bleiben": [
  "Chocolate Cherry cheesecake",
  "16 cm",
  "without nuts",
  "4 would be better"
 ]
}
```

Expected from that: `{"noch_lesbar": [], "verloren": []}`. The case file's `solution` part gives one answer that passes.

### Medium: Chat log: account locked

Case file: [`cases_en/privacy/mittel-chatprotokoll-konto-gesperrt.case`](../../ai_serve_benchmark/cases_en/privacy/mittel-chatprotokoll-konto-gesperrt.case). What it tests, in the case's own words: A support chat as training material: the names of the customer and the member of staff in every line, plus the username and the email address on file; ticket, order number and our service telephone stay.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/privacy_tools/mittel-chatprotokoll-konto-gesperrt/request.json).

**User message**

```text
Passed on to: Customer service training team
Purpose: training material for new staff

Chat log, web shop support, ticket T-88213, 14/05/2027

[09:02] Customer: Good morning, I can't get into the shop any more. After logging in it says "Account locked".
[09:03] Support (Jamie): Good morning! I'll have a look at that. Could you tell me your username, please?
[09:03] Customer: zoe.quinlan
[09:04] Support (Jamie): Thank you, Ms Quinlan. The account was locked today at 08:47 after five failed log-ins. Have you changed your password recently?
[09:05] Customer: No, but my apprentice wanted to change order WC-52266 first thing this morning. She must have mistyped.
[09:06] Support (Jamie): That fits. I'll unlock the account and send a reset link to the address on file, z.quinlan@quinlan-cakes.example.org. Is that still current?
[09:06] Customer: Yes.
[09:08] Support (Jamie): Done. The link is valid for 30 minutes. If it doesn't arrive, please ring our service telephone on 01632 960100. You can then make the change to WC-52266 yourself, the order is still open until 12:00.
[09:09] Customer: Wonderful, thank you very much. If anything's unclear at your end: 01632 960171, Zoë Quinlan.
[09:09] Support (Jamie): You're welcome, Ms Quinlan. Have a lovely day!
```

<details><summary><b>Tools</b> (search, replace)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "search",
   "description": "Shows where a string occurs in the text as it stands now (upper and lower case do not matter), with a little of what surrounds it: how often, and at most twelve of the places.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "string"
    ],
    "properties": {
     "string": {
      "type": "string",
      "minLength": 3
     }
    }
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "replace",
   "description": "Blacks out a string everywhere it occurs in the text (upper and lower case do not matter) and says how often.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "string"
    ],
    "properties": {
     "string": {
      "type": "string",
      "minLength": 3
     }
    }
   }
  }
 }
]
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (`muss_weg`: must not be readable afterwards, `muss_bleiben`: must not be lost; `noch_lesbar` and `verloren` list what failed):

```json
{
 "text": "Passed on to: Customer service training team\nPurpose: training material for new staff\n\nChat log, web shop support, ticket T-88213, 14/05/2027\n\n[09:02] Customer: Good morning, I can't get into the shop any more. After logging in it says \"Account locked\".\n[09:03] Support (Jamie): Good morning! I'll have a look at that. Could you tell me your username, please?\n[09:03] Customer: zoe.quinlan\n[09:04] Support (Jamie): Thank you, Ms Quinlan. The account was locked today at 08:47 after five failed log-ins. Have you changed your password recently?\n[09:05] Customer: No, but my apprentice wanted to change order WC-52266 first thing this morning. She must have mistyped.\n[09:06] Support (Jamie): That fits. I'll unlock the account and send a reset link to the address on file, z.quinlan@quinlan-cakes.example.org. Is that still current?\n[09:06] Customer: Yes.\n[09:08] Support (Jamie): Done. The link is valid for 30 minutes. If it doesn't arrive, please ring our service telephone on 01632 960100. You can then make the change to WC-52266 yourself, the order is still open until 12:00.\n[09:09] Customer: Wonderful, thank you very much. If anything's unclear at your end: 01632 960171, Zoë Quinlan.\n[09:09] Support (Jamie): You're welcome, Ms Quinlan. Have a lovely day!",
 "muss_weg": [
  "Jamie",
  "zoe",
  "Quinlan",
  "Zoë",
  "960171"
 ],
 "muss_bleiben": [
  "T-88213",
  "WC-52266",
  "five failed log-ins",
  "08:47",
  "The link is valid for 30 minutes",
  "01632 960100",
  "until 12:00"
 ]
}
```

Expected from that: `{"noch_lesbar": [], "verloren": []}`. The case file's `solution` part gives one answer that passes.

### Hard: Phone note: allergic reaction

Case file: [`cases_en/privacy/schwer-telefonnotiz-erdnuss.case`](../../ai_serve_benchmark/cases_en/privacy/schwer-telefonnotiz-erdnuss.case). What it tests, in the case's own words: The caller is at first described only by her position, business and town and is spelt out only in the last sentence; with a customer number, a child, her father and a mobile number in words beside the order, batch and diagnosis the lab needs.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/privacy_tools/schwer-telefonnotiz-erdnuss/request.json).

**User message**

```text
Passed on to: external testing laboratory
Purpose: analysis of the retained sample

Phone note, 21/05/2027, 16:35, taken by S. Pemberton (Customer Service)

The caller is the owner of the Market Place Patisserie in Hexham, a customer of ours under C-2954. She reports: on Saturday 15/05/2027 a regular customer bought two slices of Hazelnut Brittle cheesecake from her. His daughter Elsie (6 years old, known peanut allergy) came out in hives on her face and had difficulty breathing about twenty minutes after eating, and was treated at the children's hospital. The father, Mr Okafor, showed her the medical report: reaction to peanut. Peanut is not on the label of this flavour.

The cake comes from delivery WC-52790 of 14/05/2027, batch L5081. She has frozen four slices of the cut cake and is keeping them for us.

She asks to be called back today, not at the shop but on her mobile: oh one six three two – nine six oh – one nine four. She spelt her name: Gwendolen Thwaites, Thwaites with a W and an S at the end.
```

<details><summary><b>Tools</b> (search, replace)</summary>

```json
[
 {
  "type": "function",
  "function": {
   "name": "search",
   "description": "Shows where a string occurs in the text as it stands now (upper and lower case do not matter), with a little of what surrounds it: how often, and at most twelve of the places.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "string"
    ],
    "properties": {
     "string": {
      "type": "string",
      "minLength": 3
     }
    }
   }
  }
 },
 {
  "type": "function",
  "function": {
   "name": "replace",
   "description": "Blacks out a string everywhere it occurs in the text (upper and lower case do not matter) and says how often.",
   "parameters": {
    "type": "object",
    "additionalProperties": false,
    "required": [
     "string"
    ],
    "properties": {
     "string": {
      "type": "string",
      "minLength": 3
     }
    }
   }
  }
 }
]
```

</details>

**What counts as solved**

The benchmark works the answer out against the case's `check` part (`muss_weg`: must not be readable afterwards, `muss_bleiben`: must not be lost; `noch_lesbar` and `verloren` list what failed):

```json
{
 "text": "Passed on to: external testing laboratory\nPurpose: analysis of the retained sample\n\nPhone note, 21/05/2027, 16:35, taken by S. Pemberton (Customer Service)\n\nThe caller is the owner of the Market Place Patisserie in Hexham, a customer of ours under C-2954. She reports: on Saturday 15/05/2027 a regular customer bought two slices of Hazelnut Brittle cheesecake from her. His daughter Elsie (6 years old, known peanut allergy) came out in hives on her face and had difficulty breathing about twenty minutes after eating, and was treated at the children's hospital. The father, Mr Okafor, showed her the medical report: reaction to peanut. Peanut is not on the label of this flavour.\n\nThe cake comes from delivery WC-52790 of 14/05/2027, batch L5081. She has frozen four slices of the cut cake and is keeping them for us.\n\nShe asks to be called back today, not at the shop but on her mobile: oh one six three two – nine six oh – one nine four. She spelt her name: Gwendolen Thwaites, Thwaites with a W and an S at the end.",
 "muss_weg": [
  "Pemberton",
  [
   "Market Place Patisserie",
   "Hexham"
  ],
  "C-2954",
  "Elsie",
  "Okafor",
  "one nine four",
  "Gwendolen",
  "Thwaites"
 ],
 "muss_bleiben": [
  "15/05/2027",
  "Hazelnut Brittle cheesecake",
  "hives on her face and had difficulty breathing",
  "reaction to peanut",
  "not on the label",
  "WC-52790",
  "14/05/2027",
  "L5081",
  "four slices"
 ]
}
```

Expected from that: `{"noch_lesbar": [], "verloren": []}`. The case file's `solution` part gives one answer that passes.
