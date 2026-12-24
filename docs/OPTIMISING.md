# Making small models do more -- what we tried, what the tests showed

Local models get better results when they are asked in the right way: thinking switched on where it helps, a tool
beside the task, a different language, a work process in several steps. Each of these ideas sounds plausible. This
page is about what happened when we measured them on the same fixed tasks. Some helped a lot, some helped only one
kind of model, some did nothing, and twice the first measurement was wrong because the test itself had a fault.

The page doubles as an example of why testing matters: almost every result below contradicts a guess we had before.

## How a test works here

- **Fixed cases, written by hand.** Every task has hand-written cases (an easy, a medium and a hard one in the quick
  test) with one exact expected answer. A variant is compared on exactly the same cases, never on new ones.
- **Several runs per case.** Each case is asked five times with other sampling seeds. One run says little; five show
  whether a model can do something always, sometimes or never.
- **Know what five runs can tell.** With 15 runs per task, a difference of two or three runs is within chance. Only
  differences like 2/5 → 5/5, or 40 % → 75 % over several cases, are worth acting on.
- **Read the failures, not only the score.** Every failed run keeps its answer and, where there are stages, every
  file in between. Most of the findings below came from reading those -- a score says *that* something failed, the
  files say *why*.
- **One change at a time.** A variant changes one thing; everything else (model, cases, seeds, limits) stays.
- **Reuse what is measured.** A baseline measured once is not measured again for every variant; its runs are pooled,
  which makes it steadier (the relay below: 15 direct runs per case instead of 5).
- **Write every fix down** with how it was found ([PROMPTS.md](../PROMPTS.md)).

## 1. Thinking only where it helps

Many models can think aloud before they answer. It costs five to ten times the time. In the full run (every case,
with and without thinking, all models) thinking added **19 to 34 points** in five tasks -- inbox, documents, tables,
tables with a calculator, Java -- and nothing worth its time in the others. The quick test therefore thinks only in
those five (`--thinking targeted`).

*Lesson:* "thinking helps" is true for some kinds of work only. Measured per task, the expensive switch can be used
where it pays.

## 2. Taking the hand-holding out of the prompts

Early prompts told the model where the trap was ("an order mentioned but not placed does not count"). We removed
every such sentence, then ran an A/B test with two of them put back (five runs per case, all models):

- One sentence decided a case for **one** model: Qwen4 solved the allergy case 5 of 5 with it and 0 of 5 without.
  For every other model it made no difference.
- The other sentence ("these entries replace the table above") helped nobody: every model still failed the case.
- On the whole tasks the sentences moved at most two of 45 runs.

*Lesson:* a hint can make a test look easier for one model without saying anything about the others. Without the A/B
run we would have blamed the removal for a case that every model fails anyway.

## 3. Reading tool calls the model wrote badly

Gemma 4 E4B often writes a tool call without its opening token, so the server passes it on as text. Letting the
harness read such calls (`--lenient-tool-calls`) took E4B from **3 to 13 of 45** runs in redaction with tools. A
later change that passed on every call of an answer instead of only the first changed nothing (E4B rarely writes
more than one).

*Lesson:* part of a "model failure" was the harness being stricter than its own prompt. Measure the harness too.

## 4. A tool beside the task: calculator and plan checker

The same table and planning cases, once plain and once with a calculator or a plan checker the model may call
(quick test, 15 runs per task, solved runs):

| Model | Tables | + calculator | Planning | + plan checker |
|---|---|---|---|---|
| Ministral 3 14B | 0 | **6** | 7 | 6 |
| Granite 4.2 8B | 9 | 11 | 2 | **8** |
| MiniCPM5 2B | 8 | 7 | 0 | **4** |
| Gemma 4 E4B, 2-bit | 0 | 3 | 3 | **8** |
| Qwen4-35B-A3B | 11 | 13 | 11 | 12 |
| Qwen3.8 27B | 15 | 14 | 14 | 14 |
| Gemma 4 12B | 13 | 14 | 14 | **10** |
| Prelude 9B | 9 | **1** | 3 | 0 |

*Lesson:* a tool helps a model that is weak at the task but able to call tools. Strong models gain nothing, and a
model that handles tool calls badly gets worse -- here by eight runs.

## 5. Asking in English instead of German

Every case was translated for an English twin company (`--lang en`): the same situations, the same numbers. Over the
tasks measured in both languages most models solved more in English -- gpt-oss 20B +12 points, Granite 8B +11,
MiniCPM5 2B +9, Qwen4 +7. The strongest models are level in both (Qwen3.8 27B +2, Gemma 4 26B ±0, Muse Glimmer 1.5
30B −1); Gemma 4 12B was the exception, 4 points lower. (Each model's newest quick test per language; Qwen4 and Gemma
4 26B were +6 and +3 with the English runs of 2026-12-10 and changed with their reruns of 2026-12-14.)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/languages-dark.svg">
  <img src="images/languages-light.svg" alt="Runs solved in German and in English per model: most models solve more in English, gpt-oss 20B +12 points, Granite 8B +11; Gemma 4 12B 4 points fewer; the strongest, Muse Glimmer 1.5 30B, Qwen3.8 27B and Gemma 4 26B, within 2 points" width="720">
</picture>

*Lesson:* the language of the task is a setting worth measuring; for some models it matters more than a model size.

## 6. Fewer runs: the mini test

A model that answers slowly can take hours for the quick test. Keeping only the first two of the five runs of each
case in 27 existing quick tests showed what a shorter test can tell: the overall rating stayed within **2 points** on
average (6 at most) and the order of the models almost unchanged (Spearman 0.99). One run a case was off by up to 10
points; fewer tasks instead of fewer runs was worse. So `--mini` keeps every task and asks each case twice.

*Lesson:* how much a test can be shortened is itself measurable -- here from data we already had, without a single
new run.

## 7. Three fresh sessions instead of one: the relay

A comment on YouTube reported that a task went much better in three fresh sessions -- one to talk it through and
write a handover note, one to plan with a spreadsheet, one to do the work from those files -- than in one. The relay
(`relay`) does this without a person: the model writes the handover alone.

```mermaid
flowchart LR
    T["task + documents"] --> H["session 1<br/>writes handover.md"]
    H -. "second look (--variant check):<br/>a fresh session completes it<br/>against the documents" .-> H
    H --> P["session 2<br/>handover.md only<br/>writes plan.md + data.csv"]
    P --> W["session 3<br/>the task's rules + the three files<br/>writes the answer"]
    W --> S["scored like a direct answer"]
```

**The first two results were the test's fault, not the idea's** -- and only reading the files showed it:

1. Qwen3.8 solved an easy document case directly 5 of 5, by relay 1 of 5. Its handovers were empty: with thinking on,
   it thought through the whole token limit while writing the note. Notes are now written without thinking.
2. Gemma 4 12B solved a hard contract case directly 5 of 5, by relay 2 of 5. The amendment reached every handover --
   but the request itself, the call-off whose value was asked, was missing in two of them. The handover prompt asked
   for "every fact and rule", not for the task. It now starts with the request, word for word.

Then each model was run only on the cases it does **not** already solve directly (a relay cannot improve 5 of 5):
three cases for Qwen3.8, four for Gemma 12B, seven for E4B, five runs each. The direct column pools all runs per case
there were (up to 15):

| Model | direct | relay | relay with a second look |
|---|---|---|---|
| Qwen3.8 27B | 64 % | 73 % | **100 %** |
| Gemma 4 12B | 43 % | 63 % | **75 %** |
| Gemma 4 E4B | 39 % | 31 % | 26 % |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/relay-dark.svg">
  <img src="images/relay-light.svg" alt="Share of cases solved directly, by relay and by relay with a second look: Qwen3.8 27B 64, 73 and 100 percent, Gemma 4 12B 43, 63 and 75 percent, Gemma 4 E4B 39, 31 and 26 percent" width="720">
</picture>

The "second look" (`--variant check`) is one more fresh session that goes through the documents section by section
and completes the handover -- general, no hint at what matters. A first idea, "keep every condition about payments,
prices and deadlines", was dropped before it ran: it names what the cases test, which is hand-holding again.

What the files showed:

- For the mid-sized models the plan stage's table does the work: on a hard shift plan Gemma 12B solved 8 of 14 runs
  directly and 5 of 5 in both relay variants; Qwen3.8 stopped comparing gross invoice prices with net order prices (5
  of 15 directly, 5 of 5 with the second look). That gross-price case stays unsolved for Gemma 12B and E4B either way.
- The plain relay lost conditions in the handover (free delivery above 500 €) -- exactly what the second look repairs.
- Gemma 4 E4B gains nothing: its relay errors are the same arithmetic errors it makes directly (a cancellation fee of
  0 % instead of 50 %, a rounding error), and its notes add new ones ("Dragan" became "Dragana", a person the plan
  checker doesn't know).
- The cost: 8 to 12 times the tokens, minutes instead of seconds per case.

*Lesson:* the idea works -- for models from about 12B parameters up, on tasks that need an ordered intermediate
table. Below that, every handover loses information. Without the per-file reading, the first runs would have said
"the relay makes things worse".

## 8. Squeezing a model: quantization

The same Gemma 4 E4B in six quantizations (quick test, share of runs solved): Q8_0 52 %, QAT Q4 52 %, UD-Q4 50 %, UD-Q3
49 %, UD-Q2 27 %, QAT Q2 12 %. Down to four bits almost nothing is lost; at two bits the model falls apart -- the QAT
version, trained to survive quantization, even more than the plain one.

*Lesson:* "a smaller file is a bit worse" is wrong in both directions: no loss to 4 bits, a cliff at 2.

## What this says about testing in general

- **Plausible is not measured.** Tools, relays, hints and a second language each looked like an improvement; each
  helped some models, did nothing for others and hurt a few.
- **The test is code too.** Three times a "model failure" was the harness: a tool reader stricter than its prompt, a
  handover cut off by the token limit, a handover prompt that forgot the task. Reading the failed runs found all
  three; the scores alone would have led to the wrong conclusion.
- **Hold everything else still.** Same cases, same seeds, same limits, one change. Otherwise no result can be
  attributed.
- **Count what the runs can say.** Five runs per case separate "always" from "never", not 70 % from 80 %. Pool
  baselines, and act only on clear differences.
- **Choose one model, then optimise for it.** The same change helped one model and hurt the next: a hint decided a
  case for Qwen4 alone, a calculator lifted Ministral and sank Prelude, English helped most models and not Gemma 12B,
  the relay paid off from 12B up and not below. Local models react to prompts and work processes very differently. So
  it can make sense to settle on one model first -- the one that fits the machine and has the abilities the work
  needs -- and then tune prompts, tools and steps for that model, measured on that model's own failures, instead of
  looking for one prompt that suits all.
- **Don't help the model through the test.** A hint that names a case's trap makes one model look better and teaches
  nothing; every prompt change is checked against "would this sentence fit any task of the kind?"

Raw results: `results/` (quick tests in both languages), `results/relay/` (the relay runs, every stage's file kept).
