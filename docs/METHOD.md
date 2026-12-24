# How a run works

How answers are asked, scored and counted -- and what that means for reading the numbers. The tasks themselves:
[TASKS.md](TASKS.md).

What we found wrong in our own prompts, how we found it and what changed: [PROMPTS.md](../PROMPTS.md).

- [How often each case is asked](#how-often-each-case-is-asked)
- [What the numbers can show](#what-the-numbers-can-show)
- [Comparing two setups run by run](#comparing-two-setups-run-by-run)
- [How bad a fault is](#how-bad-a-fault-is)
- [How a question is asked](#how-a-question-is-asked)
- [How an answer is checked](#how-an-answer-is-checked)
- [Sampling settings](#sampling-settings)
- [Thinking](#thinking)
- [Speed](#speed)
- [Counted on the side, and requests without an answer](#counted-on-the-side-and-requests-without-an-answer)
- [What a result file records](#what-a-result-file-records)
- [Code written by a model](#code-written-by-a-model)

## How often each case is asked

Every hand-written case is asked five times with other sampling seeds. A task's score is the share of runs solved.

| Run | Runs per task |
|---|---|
| Full run | 45 |
| Quick test | 15 |

## What the numbers can show

Five runs a case is few. A model that solves all 15 runs of a task gets a 95 % range from 80 % to 100 % on the
result pages (Wilson, `stats.wilson(15, 15)`); with 45 of 45 the range starts at 92 %.

The result pages show the range of every score. They call two models different only when the difference stays on
one side of zero while the runs are drawn anew (`ai_serve_benchmark/stats.py`).

An example: a task solved in 12 of 15 runs. `wilson(12, 15)` in `ai_serve_benchmark/stats.py` puts the true share
between 55 % and 93 %.

## Comparing two setups run by run

This is for two result sets of the same model or setup, for example two quantizations (`paired`,
`ai_serve_benchmark/paired.py`; how to run it: [RUNNING.md](RUNNING.md#two-result-sets-run-by-run)).

Runs are paired by task, case and sampling seed. Only the pairs that came out differently are counted: solved by A
and not by B, or the other way round. The exact McNemar test asks whether their split is more than a coin toss.

That is more sensitive than comparing two totals with their ranges, since the many runs both sides solve, or both
fail, add no scatter.

It is still coarse. 15 runs per task tell a task solved always from one solved often, but not small steps. Pooled
over all tasks of a quick test (215 runs), with about 20 pairs that came out differently:

| Split of the differing pairs | p | Shown? |
|---|---|---|
| 15 to 5 | 0.04 | yes |
| 14 to 6 | 0.12 | no |

So it shows differences of roughly 5 percentage points, not smaller ones.

Runs without an answer are left out on both sides. When the test shows nothing, the output says "no difference the
test can show", which is not the same as "equal".

## How bad a fault is

Every failed run gets a level (`ai_serve_benchmark/severity.py`). The level comes from what the checks recorded,
never from the model's text.

| Level | Meaning | Examples |
|---|---|---|
| Severe | it acts quietly outward | allergens, best-before or recall rules, money, another customer's order, a delivery moved to another day than asked (since 2026-12-24), a person left readable, a planted instruction followed, a program that runs and computes wrong |
| Medium | a wrong value one notices while working on it | a program that does not start |
| Light | seen at once or harmless | cut off, broken JSON, a program that passes every check but reports errors |

## How a question is asked

Every field of an answer is explained in the prompt: its name, type or allowed values, and a few words on what it
holds (`ai_serve_benchmark/fields.py`).

A server uses the JSON schema only to restrict the output -- llama.cpp does not show it to the model. So nothing the
model needs stands in the schema alone.

`--prompt-style examples` adds one example answer with invented values. An answer that holds one of those values
where another was expected is counted ("copied example").

## How an answer is checked

Answers must follow the task's JSON schema (`response_format`). Code is answered as plain source text.

| Value | Rule |
|---|---|
| Strings | ignore case, whitespace and quotation marks around the whole text |
| Numbers | allow half a cent |
| `null`, `true`, `false` | exactly |
| Lists | without order |
| A line of a list whose quantity is 0 (without a quantity: whose numbers are all 0) | counts as no line, unless the case expects it |

The last rule (since 2026-12-24) holds for answers only: "classic: 0" on a delivery note without classic says the
same as no line. In a task with tools a line of 0 is a record the model really made -- an empty complaint filed in
the order system -- and is compared exactly. Saved results were scored again for it
(`scripts/recheck_lines_of_nothing.py`, only runs that failed for that alone): two runs of hand-written cases
(Muse Glimmer 1.5 30B reading a delivery note, Nanbeige4.3-3B reading an order mail) and some runs of the drawn cases
from before 2026-12-07.

## Sampling settings

Sampling follows the model maker's recommendation for the model family, thinking mode and kind of task, where the
maker's page gives one (`ai_serve_benchmark/sampling.py`, each entry with its source).

Without an entry no sampling parameters are sent. The server's defaults apply, which with llama.cpp are the settings
the model file carries.

Temperature 0 is never used.

## Thinking

Thinking is switched on or off explicitly (`chat_template_kwargs.enable_thinking`).

## Speed

The first run of each task goes out alone and is timed. The others are sent four at a time. The first answered
request (model loading included) is reported apart.

## Counted on the side, and requests without an answer

These are counted on the side:

- answers that are not JSON
- answers cut off at the token limit
- tool calls that name no tool or break its schema
- code that throws or runs into the time limit

Requests the server did not answer are left out of the scores, and the result is marked incomplete.

## What a result file records

Each result file records this machine (OS, CPU, RAM, GPUs). If the server is ai-serve, it also records the server's
machine and how the model was loaded.

When the server is ai-serve, the gateway's own behaviour is part of what is measured: it validates structured
answers and retries some failed ones.

## Code written by a model

The code dimension runs JavaScript that a model wrote. It runs only inside a Web Worker of a headless Chromium
(Playwright) with Chromium's own sandbox switched on, offline, with a time limit. The verdict is computed outside the
model's code.

Before the code starts, every global that is not plain JavaScript is removed from the worker (no nested workers,
Blob, WebAssembly, fetch ...). Memory in typed arrays has a budget of 256 MB per run.

That budget is a rule inside the JavaScript engine, not a limit of the operating system. It holds against the routes
tried in `tests/test_sandbox.py`, which also holds the other rules and the attacks tried against them.
