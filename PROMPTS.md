# Prompts: what was wrong with them, and how we found it

Clearing up a prompt is part of the harness. A model that fails a case may fail the task, or it may fail a prompt
that contradicts itself, gives the answer away, or can be read two ways. This page keeps what we found in our own
prompts, how we found it, and what changed. Where a change was measured, the number is given; where it was not,
nothing is claimed. Commit hashes refer to this repository.

## How we look for faults

- **Blind reader.** A second model (Claude, without the expected answers) solves every hand-written case. A case is
  used only when its answer comes out as expected; where the reader hesitated, we looked at the wording
  (488c530, e4dcec9, a15972a, 0c34f09, 4e498f6, 947358d).
- **Audit of every failure and every easy success** (f9905f4): a failure may be a contradictory prompt, a success
  across all models may be a prompt that gives the answer away.
- **Prompt review** (2026-12-06): five reviewers (Sonnet) read every prompt of every task as sent, looking for
  contradictions, wrong expected answers, ambiguity, distracting content and hand-holding. No expected answer was
  found wrong; the findings below marked *review* come from it.
- **First-turn probe** (2026-12-06): only the first answer of a tool episode, to see whether the model starts working
  or answers at once.

## Kinds of faults

### 1. The prompt contradicts itself

- *Tables and planning with tools:* the working prompt ended with "Antworte nur mit dem JSON-Objekt" and also said
  the model could use tools first. Gemma 4 E4B answered at once, without a tool, in 13 of 18 first turns. The form of
  the answer now comes only with the closing question (2a9598e). In a probe of the first turns afterwards, no answer
  came as JSON at once; tables went from 2 to 5 of 9 first turns with a tool call, planning from 3 to 4 of 9 (the
  rest reasoned in prose first).
- *Needle with search* (review): the same sentence stood in the needle test's working prompt; it now comes at the
  end (f310412).
- *Plain search tool* (review): the prompt said the search shows the passages, the plain variant only counts. Each
  variant now says what it does (f310412).

### 2. A word can be read two ways

- A tool parameter called `text` was taken for the whole document instead of the string to look for; renamed
  `zeichenfolge` (a1e0e5e). Before that, a result "tools hurt" was a fault of ours.
- "Jede Nachricht steht für sich" could be read as forbidding carrying a customer number over between entries of one
  message; removed, the form says what to do without a number (d6d2bb7).
- The allergen rule was read as being about nuts as goods; it is about whether a person tolerates the cakes
  (e55c2c4).
- *Review:* "the discount rounded per line" now says the discount amount is rounded; whether freight counts before or
  after the discounts is now said; "voll" now says what it means (bdcbaaf).
- *Review:* a supplier's article named "KOKOSFETT NATIV BIO" where "Kokosöl nativ" was ordered: a careful reader
  could take it for a different article, which would make two answers defensible. "BIO" removed; differing article
  names stay, they are normal on delivery notes and invoices.
- *Review:* tables, "haselnussfrei ab einer Grundreinigung, bis auf ihr wieder ein Produkt läuft" read badly; now "bis
  wieder ein Produkt mit Haselnuss auf ihr läuft".

### 3. The prompt gives the answer away (hand-holding)

A rule defines what is not self-evident (what we pay, what counts as ordered). It does not say that footnotes and
amendments count, that later statements replace earlier ones, or name the trap a case is built around.

- Removed: footnotes, amendments and later statements count; reserved stock is not free (7e445a6); what is taken
  back or replaced later does not count (2d2ae03).
- Removed 2026-12-06 (review):
  - Inbox, rule 1: "Dass eine Allergie erwähnt wird, ohne dass danach gefragt wird, genügt nicht." -- the trap of a
    case where a guest's allergy is mentioned in passing. "Sonst ist allergen_bezug false" already says it.
  - Order form, rule 1: "Was sie nur erwähnt, anfragt, ankündigt oder von etwas abhängig macht, das noch offen ist,
    gehört nicht ins Formular." listed the traps of the cases. Mentioned, asked or announced follows from
    "verbindlich bestellt"; what does not follow is kept as a definition: "Eine Bestellung unter einer Bedingung, die
    noch offen ist, ist nicht verbindlich."
  - Documents, shift plan: "Diese Einträge ersetzen die Tabelle oben; alles andere bleibt, wie es dort steht." under
    the plan's amendments.
  - Planning, two easy cases: "Zwei Termine am selben Tag sind in Ordnung, wo oben nichts dagegen steht" and "es können
    also mehrere Besprechungen zur selben Zeit laufen" repeated rule 1 ("Auf einem Platz dürfen mehrere Posten
    liegen"). "Räume haben wir an dem Tag genug" stays: it is a fact of the case.

### What removing the hand-holding showed (2026-12-06)

Runs after the removal, five per case, compared with the runs before:

- *Order form, "Bestellformular mit eigenen Artikelnummern":* Gemma 4 E4B went from 3 to 0 of 5. In all five runs it
  now puts the form's heading "Bestellung Nr. B-2027-0193" into `aufschrift` (the text to write on a cake); before, it
  never did. Gemma 12B, 26B, Qwen4 and the small models leave it empty, as expected. The removed list ("was sie nur
  erwähnt, anfragt, ankündigt ...") had held E4B back in general, not only in the cases it was written for.
- *Inbox, "Fehlende Kuchen im alten Faden":* Qwen4 went from 5 to 0 of 5. It now always sets `allergen_bezug: true`
  because a bride with a nut allergy is mentioned; the mail only asks for the missing cakes. The removed sentence had
  named exactly this trap.
- *Documents, "Schichtplan mit Änderungen":* no model solves it, Gemma 26B and Qwen4 included. All read an amendment
  "X Frühschicht statt Spätschicht" as an extra shift instead of a replacement (Qwen4: 5 in the late shift, Lea Novak
  still in it; 5 shifts for Emre Demir, Thursday counted twice). The removed line "Diese Einträge ersetzen die Tabelle
  oben" was in the document itself -- but the A/B run below shows it did not help either.

To tell a hard case from an unclear one, a Claude agent (Sonnet) solved both cases blind, as the models get them and
without the removed sentences: both right. On the shift plan it read "statt" as a swap without help. On the inbox case
it named its own hesitation: rule 1 says "Fragt die Mail (auch nur in einem Teil) danach ...", and a reader who takes
the mention of the allergy for a question "in one part" could defend `true`. That words a limit, not a fault: "(auch
nur in einem Teil)" is there for mails with several matters, one of which asks about tolerance. The rule stays, and
the case tests exactly this limit.

**A/B run** (2026-12-06): the two sentences put back for one more run of inbox and documents, every model, five runs
per case; solved runs without → with the sentence:

| Model | Fehlende Kuchen (allergy sentence) | Schichtplan (amendment line) | Inbox, all 45 | Documents, all 45 |
|---|---|---|---|---|
| Qwen3-0.6B | 0 → 0 | 0 → 0 | 1 → 1 | 1 → 1 |
| MiniCPM5-2B | 1 → 0 | 0 → 0 | 23 → 21 | 18 → 19 |
| Gemma 4 E4B | 0 → 0 | 0 → 0 | 31 → 31 | 21 → 21 |
| Qwen3.5-4B | 3 → 2 | 0 → 0 | 27 → 26 | 33 → 33 |
| Gemma 4 12B | 0 → 0 | 0 → 0 | 25 → 25 | 30 → 30 |
| Gemma 4 26B | 0 → 0 | 0 → 0 | 28 → 30 | 35 → 35 |
| Qwen4-35B-A3B | **0 → 5** | 0 → 0 | 37 → 39 | 31 → 31 |

- The allergy sentence decides the case for one model: Qwen4 solves it in every run with the sentence and in none
  without. For every other model it makes no difference -- they fail or pass the case either way.
- The amendment line makes no difference at all: every model fails the shift plan with it too (Qwen4 with it: still
  5 in the early shift, 5 shifts for Demir). The failure above is not the removal's doing; reading an amendment list
  as replacing table entries is hard for all of them. A blind second reader got it right.
- On the whole dimensions the sentences move at most two of 45 runs, within what five runs per case can tell apart.

### 4. Distracting or wrong details in the material

- *Review:* one invoice number appeared in two cases' documents of the same story; one changed (bdcbaaf). A grammar
  slip in a contract amendment fixed.

### 5. Deliberately left as it is

- *Inbox, rule 4* asks for the order number "um die es im Anliegen geht"; "Anliegen" is defined in rule 2 as the one
  "zu dem wir etwas tun sollen". In one case the subject names an order whose complaint the customer declares done,
  and the matter to act on is a locked web-shop account. A loose reading gives the subject's number. Kept: telling
  what is done from what is still to do, and looking past a subject line, is part of the task.
- Tool messages mixing English and German stay: real systems do that.

## Cases too much alike

Not a fault of wording, but of choice: six of nine planning cases put deliveries or orders on days. Two were swapped
for spares that had been solved blind (the order of sorts on a line around a cleaning day; shifts after a sick note,
with rest after a late shift and an amendment), so the nine cases cover meetings, dates, cold rooms, oven, line,
audits, shifts, ramp and one delivery week.

## What the harness reads, not the prompt

Not a prompt fault, but found the same way: Gemma 4 E4B often writes a tool call without its opening token, so the
server passes it on as text. With the switch `--lenient-tool-calls` (e2b412c) the harness reads such calls: in long
redaction with tools, E4B went from 3 to 13 of 45 runs solved (strict reading vs. lenient, same prompts).

The first version of that reader passed on only the first call of an answer, while the prompt says "beliebig vielen
Aufrufen je Runde" and llama.cpp itself passes on several (Qwen3.5-4B 2.2, Qwen4 2.9 calls per request without
`parallel_tool_calls`). The harness was stricter than its own prompt for exactly the model the reader is for; it now
passes on all of them (2026-12-06).

Measured afterwards (2026-12-06): passing on every call changed nothing for E4B. In the redaction variants it solved
4 / 4 / 3 / 11 of 45 runs (first call only: 4 / 4 / 3 / 12; strict reading: 1 / 1 / 0 / 6), and in planning with the
plan checker the reader found no call in any of 45 runs -- E4B rarely leaves more than one call in its text.

## Synthetic test material: check the generator first (2026-12-06)

Not a prompt, but the same lesson. To compare speech-to-text models for German, eight sentences were spoken by two
text-to-speech engines and transcribed by each model. The first round said Whisper `medium` dropped most of a
sentence and misheard words that `large-v3-turbo` got right -- and stt-serve's default was switched on that basis.
Then the owner listened: Chatterbox had been given an English reference voice (`voice: alloy`) and spoke German
with an English accent. With a German synthetic voice the same comparison came out close for every model
(`medium` 23.7 %, `large-v3-turbo` 21.2 %, `large-v3` 22.9 % of words wrong, part of it only digits vs. number
words), and `medium` no longer dropped anything. The words every model still got wrong ("Cashewkerne", "Charge")
were the ones the speech engine mispronounced: a loanword from English and one said the French way.

For anyone building such a test: listen to the generated material before measuring with it; give a cloning engine a
reference voice in the target language; leave out or flag words the generator is likely to get wrong; count "7" and
"sieben" alike; and confirm a surprising result with real recordings before acting on it.

The repeat with real speech (ten sentences, one person, nine with background noise; recordings kept local) pointed
the same way as the first round, for a better reason: `large-v3-turbo` misheard no word, `large-v3` one (a batch
number), MOSS-Transcribe with a glossary three, Canary-1b-flash four (among them "19 Uhr 30" as "9 Uhr"), `medium`
five ("Mohnkuchen" as "Mondkuchen" in a sentence about an allergy, a wrong batch number ...), `small` eleven.

**Compare content, not spelling.** Counted character by character the same answers looked very different, and the
model that heard best could come out worst. What made them comparable:

- numbers by value: "7" = "sieben", "18." = "achtzehnten", "1298" = "eintausendzweihundertachtundneunzig";
- times regardless of form: "6:40", "6.40 Uhr" and "sechs Uhr vierzig" alike;
- codes joined: "RE 2 0 4 5 8 1" = "RE204581", "K 417" = "K417";
- names that sound alike are not a hearing error ("Dobrinsky" / "Dobrinski"), nor ß against s ("Kernweis" /
  "Kernweiß"): only outside knowledge such as a glossary can spell them right;
- abbreviations ("kg") and compounds written apart or together are conventions.

What is left after that is what a model can actually have misheard -- and that is what a reader of the transcript
pays for.

## The relay's handover asked for everything but the request (2026-12-10)

The relay (`relay.py`) has its first session write `handover.md` for a fresh one. The first version asked for "what
the task is, every fact, figure, date, name, rule and condition ... and every later change". On the first run Gemma 4
12B solved the hard framework-contract case directly 5 of 5, by relay 2 of 5. Reading the files of the failed runs: the
amendment reached every handover (new price, new payment term), but in two of three failures the request itself -- the
call-off of 1,200 kg for 15 June whose value was asked -- was in neither the handover nor the plan, so the last
session answered null. The note summarised the contract thoroughly and left out the question. A handover of any task
starts with the request, so the prompt now asks for it first, word for word and complete; nothing in it names a case.
The results of the first version are kept apart (`results/relay/prompt-v1/`). Found by reading the stage files, not by
scoring text.
