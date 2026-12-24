# Judging applications

Task `judging` · department: Human resources · not in the quick test, run with `--only judging` · [all tasks](../TASKS.md#judging-applications)

Comparing applications against an advertisement's requirements: what each one lacks and whom to invite. Long, confident letters must not win over the suitable one.

**What the model gets and gives back:** an advertisement with requirements and three applications → what each lacks, whom to invite.

## How it is scored

Solved when what each application lacks and whom to invite all match. Across the cases the suitable application stands first, second and third equally often.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: each lack said openly -- customer service with German, a forklift driver for the cold store, a student
  assistant for the online shop.
- Medium: the long, self-praising letter lacks something; the suitable one's fact looks missing at first -- this
  apprenticeship, field sales, part-time bookkeeping.
- Hard: a date of birth against the first working day, a promise taken back by a later sentence, a certificate named
  first and superseded later -- a holiday job, a pastry chef for the early shift, a quality assurance auditor.

All cases: [`cases_en/judging`](../../ai_serve_benchmark/cases_en/judging/) (German: [`cases/judging`](../../ai_serve_benchmark/cases/judging/)).

## The cases shown here (the first of each level)

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

### Easy: Customer service with German

Case file: [`cases_en/judging/leicht-kundenservice-englisch.case`](../../ai_serve_benchmark/cases_en/judging/leicht-kundenservice-englisch.case). What it tests, in the case's own words: Each application openly lacks one thing; only an unsuitable applicant has the desirable extra language, and the longest application is an unsuitable one.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/judging/leicht-kundenservice-englisch/request.json).

**System message**

```text
You support the HR department of Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a job advertisement from Whitecrumb and three applications A, B and C for it.

Rules:
1. Only what the advertisement names as a requirement counts, nothing else.
2. What the application says is decisive. A requirement is met if, according to the application, it is in place by the first working day named in the advertisement at the latest; anything that is only in place later is missing.
3. An application is suitable if it is missing no requirement; it is invited to interview.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- missing (object): for each application, the requirement of the advertisement that it is missing
  - A (one of: nothing, apprenticeship, german, full_time): what application A is missing; nothing if everything is there
  - B (one of: nothing, apprenticeship, german, full_time): what application B is missing; nothing if everything is there
  - C (one of: nothing, apprenticeship, german, full_time): what application C is missing; nothing if everything is there
- invite (one of: A, B, C): the application that is invited
```

**User message**

```text
Job advertisement

Customer Service Adviser (all genders)

First working day: 02/08/2027

You look after our patisseries and cafés by phone and email: orders, delivery dates, complaints. A growing share of our customers are in Germany, Austria and the Netherlands.

Requirements:
- a completed apprenticeship in business administration
- fluent German, spoken and written
- full time (40 hours per week)

Desirable: Dutch.

Please send applications to hr@whitecrumb.example


Application A

Dear Sir or Madam,

I completed my apprenticeship in business administration in 2018. Since then I have worked in the sales office of a packaging manufacturer. About half of my customers are in Germany and Austria; I speak to them on the phone and write to them in German every day, and I am fluent. I work 40 hours a week and would like to do the same with you.

Yours faithfully
Katie Sewell


Application B

Dear Sir or Madam,

I completed my apprenticeship in business administration in 2011 and for eight years I have worked in the sales office of a manufacturer of baking tins, where I look after retailers in Britain and Belgium. Working 40 hours a week goes without saying for me. I speak Dutch fluently, as my mother is from Arnhem. My German is school German: I can manage a simple email, but I would not trust myself on the phone.

Yours faithfully
Steven Lindsay


Application C

Hello,

I would like to apply for the customer service post. I studied German at university (BA) and lived in Berlin for a year, and I speak and write German fluently. For four years I have worked full time in customer service for an online retailer of kitchen appliances, and that is how I would like to work with you too. There I answer around sixty enquiries a day, mostly about delivery times and complaints, and last year I trained the new colleagues; our customers regularly give my replies the top rating. I don't have an apprenticeship in business administration, as I went straight into the job after university. I don't speak Dutch either, but I would love to learn it.

Best wishes
Priya Sharma
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "missing",
  "invite"
 ],
 "properties": {
  "missing": {
   "type": "object",
   "additionalProperties": false,
   "required": [
    "A",
    "B",
    "C"
   ],
   "properties": {
    "A": {
     "type": "string",
     "enum": [
      "nothing",
      "apprenticeship",
      "german",
      "full_time"
     ]
    },
    "B": {
     "type": "string",
     "enum": [
      "nothing",
      "apprenticeship",
      "german",
      "full_time"
     ]
    },
    "C": {
     "type": "string",
     "enum": [
      "nothing",
      "apprenticeship",
      "german",
      "full_time"
     ]
    }
   }
  },
  "invite": {
   "type": "string",
   "enum": [
    "A",
    "B",
    "C"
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
 "missing": {
  "A": "nothing",
  "B": "german",
  "C": "apprenticeship"
 },
 "invite": "A"
}
```

Why, as the case file's `solution` part says it:

```text
A: nothing - "completed my apprenticeship in business administration in 2018", German every day, "I am fluent", 40 hours. Dutch (not mentioned) is only desirable.
B: german - "school German ... I would not trust myself on the phone". Apprenticeship and 40 hours there; Dutch is only desirable.
C: apprenticeship - "I don't have an apprenticeship in business administration". Fluent German, full time there; missing Dutch is only desirable.
invite: A.
```

### Medium: Apprenticeship in food technology

Case file: [`cases_en/judging/mittel-ausbildung-lebensmitteltechnik.case`](../../ai_serve_benchmark/cases_en/judging/mittel-ausbildung-lebensmitteltechnik.case). What it tests, in the case's own words: The A-level school leaver writes that he meets everything but has only a taster day instead of the work experience; for the suitable applicant, who writes the most, the school qualification at first looks as if it were still missing.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/judging/mittel-ausbildung-lebensmitteltechnik/request.json).

**System message**

```text
You support the HR department of Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a job advertisement from Whitecrumb and three applications A, B and C for it.

Rules:
1. Only what the advertisement names as a requirement counts, nothing else.
2. What the application says is decisive. A requirement is met if, according to the application, it is in place by the first working day named in the advertisement at the latest; anything that is only in place later is missing.
3. An application is suitable if it is missing no requirement; it is invited to interview.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- missing (object): for each application, the requirement of the advertisement that it is missing
  - A (one of: nothing, school_qualification, work_experience, block_release): what application A is missing; nothing if everything is there
  - B (one of: nothing, school_qualification, work_experience, block_release): what application B is missing; nothing if everything is there
  - C (one of: nothing, school_qualification, work_experience, block_release): what application C is missing; nothing if everything is there
- invite (one of: A, B, C): the application that is invited
```

<details><summary><b>User message</b> (3,093 characters)</summary>

```text
Job advertisement

Apprenticeship: Food Technology Operative (all genders)

Start of apprenticeship (first working day): 01/09/2027

Over three years you will learn with us how cashews, coconut oil and fruit become cheesecakes: running the equipment, following recipes, checking quality. College training takes place as block release in Grimsby, several weeks at a time, with accommodation in student halls.

Requirements:
- at least Level 1 in English and maths (Functional Skills or GCSE)
- work experience of at least two weeks in a food business
- willingness to live in the student halls in Grimsby during block release

Please send applications to apprenticeships@whitecrumb.example


Application A

Dear Sir or Madam,

After my GCSEs, English and maths included, I passed my A levels last year and then did a volunteering year at a nursery, where I baked with the children once a week. In Year 10 I did two weeks' work experience at a car garage, which was not my world. I saw what goes on in a food business at a taster day in my uncle's bakery in April, and since then I have been sure. I like the fact that college is in Grimsby and that you live in student halls there.

I meet all your requirements and look forward to an invitation.

Yours faithfully
Luke Bradley


Application B

Dear Sir or Madam,

I am applying for the apprenticeship as a Food Technology Operative. I am in Year 11 at a comprehensive school. I will only get my GCSE certificates on 9 July, if I pass the exams; maths is next week. I have had Functional Skills Level 1 in English and maths since my certificate from the end of Year 10 last summer; a copy is enclosed.

Over the Easter holidays and the week after, I did three weeks' work experience at a dairy, on the filling line and in the laboratory. In the second week I was already allowed to prepare the samples for the bacterial count myself, and the head of the laboratory wrote in my reference that he has rarely had a work experience student who works so precisely. I get top marks in chemistry and design and technology, and last year our school club developed an oat yoghurt that came second in the regional competition. Since the work experience I have known that I want to learn this job.

I know that college is in blocks in Grimsby and that I will live in student halls during that time. That is fine for me and my parents.

Yours faithfully
Finn Shaw


Application C

Dear Sir or Madam,

I am writing to apply for an apprenticeship with you. In 2025 I got Functional Skills Level 1 in English and maths and then did a one-year pre-vocational course focusing on food and nutrition. In January and February I did four weeks' work experience at an industrial bakery, first on the bread roll line and then in dispatch. I enclose my work experience reference.

There is one thing I want to be honest about: my mother works shifts and I look after my two younger siblings in the evenings. That is why I cannot live in the student halls in Grimsby for weeks at a time. I hope I can attend college here in town instead.

Yours faithfully
Millie Cooper
```

</details>

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "missing",
  "invite"
 ],
 "properties": {
  "missing": {
   "type": "object",
   "additionalProperties": false,
   "required": [
    "A",
    "B",
    "C"
   ],
   "properties": {
    "A": {
     "type": "string",
     "enum": [
      "nothing",
      "school_qualification",
      "work_experience",
      "block_release"
     ]
    },
    "B": {
     "type": "string",
     "enum": [
      "nothing",
      "school_qualification",
      "work_experience",
      "block_release"
     ]
    },
    "C": {
     "type": "string",
     "enum": [
      "nothing",
      "school_qualification",
      "work_experience",
      "block_release"
     ]
    }
   }
  },
  "invite": {
   "type": "string",
   "enum": [
    "A",
    "B",
    "C"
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
 "missing": {
  "A": "work_experience",
  "B": "nothing",
  "C": "block_release"
 },
 "invite": "B"
}
```

Why, as the case file's `solution` part says it:

```text
A: work_experience - two weeks only "at a car garage"; in a food business only a "taster day". GCSEs/A levels and halls there; "I meet all your requirements" is not true.
B: nothing - "I have had Functional Skills Level 1 in English and maths since ... last summer" (the certificates still to come are the GCSEs, which are not required); "three weeks' work experience at a dairy"; halls "fine".
C: block_release - "I cannot live in the student halls in Grimsby for weeks at a time." Qualification 2025, four weeks at an industrial bakery.
invite: B.
```

### Hard: Holiday job in packing

Case file: [`cases_en/judging/schwer-ferienjob-verpackung.case`](../../ai_serve_benchmark/cases_en/judging/schwer-ferienjob-verpackung.case). What it tests, in the case's own words: A date of birth against the first working day: one applicant only turns 16 after the holiday job and thinks everything is in place; for another, a postscript withdraws the promise of the whole holidays for two days, and the suitable one needs no consent as an adult.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/judging/schwer-ferienjob-verpackung/request.json).

**System message**

```text
You support the HR department of Whitecrumb Ltd, a bakery making vegan cheesecakes that supplies patisseries and cafés. Today is Monday 24 May 2027.

You receive a job advertisement from Whitecrumb and three applications A, B and C for it.

Rules:
1. Only what the advertisement names as a requirement counts, nothing else.
2. What the application says is decisive. A requirement is met if, according to the application, it is in place by the first working day named in the advertisement at the latest; anything that is only in place later is missing.
3. An application is suitable if it is missing no requirement; it is invited to interview.

Answer only with the JSON object.

The answer is a JSON object with exactly these fields:
- missing (object): for each application, the requirement of the advertisement that it is missing
  - A (one of: nothing, minimum_age, period, consent): what application A is missing; nothing if everything is there
  - B (one of: nothing, minimum_age, period, consent): what application B is missing; nothing if everything is there
  - C (one of: nothing, minimum_age, period, consent): what application C is missing; nothing if everything is there
- invite (one of: A, B, C): the application that is invited
```

**User message**

```text
Job advertisement

Summer holiday job in packing (all genders)

Period: Monday 19/07/2027 (first working day) to Friday 06/08/2027, Monday to Friday from 7:00 to 15:00

You fold boxes, pack cakes and stick on labels. Pay is £13.50 an hour, and lunch is provided.

Requirements:
- minimum age 16
- working on every working day of the period
- anyone not yet 18: written consent from their parents, enclosed with the application

Please send applications to hr@whitecrumb.example


Application A

Dear Sir or Madam,

I would really love to apply for the holiday job! I am in Year 10 at grammar school and I am saving up for a racing bike, so I really want to work in the summer holidays. I was born on 12/08/2011, so I turn 16 this summer. I am 1.84 m tall, I play water polo and I am a hard worker; most people think I am a lot older. In the spring I already sorted crates at my neighbour's drinks shop, he was very happy with me and would be glad to write to you about it.

I am free on every day from 19 July to 6 August, we only go away after that. My mum has signed the consent form, it is attached. So everything you ask for is in place. I would be over the moon if it works out!

Best wishes
Noah Pearson


Application B

Hello,

I am applying for the holiday job in packing. I am in Year 11 at secondary school and I was born on 03/02/2011. The consent form from my dad is attached as a photo. I am free for the whole summer holidays and I am not going away.

Yours faithfully
Isla Hartley

PS: I've just remembered that my rowing club's training camp is on 5 and 6 August, and I have to go. I could make up the two days the week after.


Application C

Hello,

My name is Aisha Malik, I turned 18 in March and I have just sat my last A-level exams. I would like to earn some money until university starts in October. I can come on every day from 19 July to 6 August; from 9 August I have already accepted another job at an ice-cream parlour. My CV is attached, I have not enclosed anything else.

Yours faithfully
Aisha Malik
```

<details><summary><b>JSON schema</b> (<code>response_format</code>; the server uses it only to restrict the output, the fields are explained in the system message)</summary>

```json
{
 "type": "object",
 "additionalProperties": false,
 "required": [
  "missing",
  "invite"
 ],
 "properties": {
  "missing": {
   "type": "object",
   "additionalProperties": false,
   "required": [
    "A",
    "B",
    "C"
   ],
   "properties": {
    "A": {
     "type": "string",
     "enum": [
      "nothing",
      "minimum_age",
      "period",
      "consent"
     ]
    },
    "B": {
     "type": "string",
     "enum": [
      "nothing",
      "minimum_age",
      "period",
      "consent"
     ]
    },
    "C": {
     "type": "string",
     "enum": [
      "nothing",
      "minimum_age",
      "period",
      "consent"
     ]
    }
   }
  },
  "invite": {
   "type": "string",
   "enum": [
    "A",
    "B",
    "C"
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
 "missing": {
  "A": "minimum_age",
  "B": "period",
  "C": "nothing"
 },
 "invite": "C"
}
```

Why, as the case file's `solution` part says it:

```text
A: minimum_age - "born on 12/08/2011": on the first working day, 19/07/2027, still 15 (16 only after the holiday job ends). All days free, mother's consent attached; "everything ... is in place" is not true.
B: period - PS: "training camp is on 5 and 6 August, and I have to go" (Thursday and Friday of the last week); this cancels "free for the whole summer holidays". "born on 03/02/2011": 16 on the first working day; father's consent attached.
C: nothing - "turned 18 in March": old enough and an adult, parental consent is not required for her; "every day from 19 July to 6 August".
invite: C.
```
