# ai-serve-benchmark

Short everyday tasks for local language models, all set in one invented company. The model answers with structured
data, and each field is compared exactly with the expected value; no free text is judged, and no model judges
another. A run records how often each task was solved, how fast, and on which machine.

Early alpha. Part of [ai-serve](https://github.com/geonom/ai-serve), but it talks only to the OpenAI-compatible API
(`/v1/chat/completions`), so it also runs against Ollama, LM Studio or any other such server. Python 3.9+ on Linux,
macOS and Windows. No dependencies for five of the seven dimensions; pictures need Pillow, code needs Playwright.

## Run it

```bash
git clone https://github.com/geonom/ai-serve-benchmark && cd ai-serve-benchmark
python3 -m ai_serve_benchmark run --model gemma-4-12b-it-qat-q4_0.gguf           # 12 runs per task
python3 -m ai_serve_benchmark run --quick --model <a> --model <b>                # 5 runs per task
python3 -m ai_serve_benchmark report results                                     # results/report.html
python3 -m ai_serve_benchmark show results/<file>.json --answers extraction/order_phone
```

- `--base-url` points at another server (default: ai-serve on this machine, `http://127.0.0.1:8030`); a key comes
  from `AI_SERVE_API_KEY` or `OPENAI_API_KEY`.
- `--thinking on|off|both` (default off), `--only <dimension>`, `--parallel <n>`.
- `--prompt-style describe|examples|both` (default describe), see below.
- Pictures: `pip install pillow`. Code: `pip install playwright && playwright install chromium`. A dimension that
  can't run on a machine is skipped and named in the result, as is the picture dimension for a model that takes no
  pictures.

## The company

Kernweiß is an invented factory for vegan cheesecakes. It supplies pastry shops, which finish the cakes for their
own customers. Every task comes from one of its departments. The concrete values (who orders what, numbers, dates,
prices) are drawn from a seed (`--world-seed`, default 1), so the public tasks are not an answer key with fixed
numbers. Results are only comparable for the same seed.

| Dimension | Department | Tasks | What a task looks like |
|---|---|---|---|
| Sorting the inbox | Posteingang | 12 | a mail (also forwarded, in English, with a corrected number) → department, kind of sender, about an allergy?, order number |
| Reading data out | Vertrieb, Buchhaltung | 10 | an order mail or a supplier's invoice → the form's fields |
| Questions about a document | Qualitätssicherung | 8 | a product sheet, delivery terms, the hygiene certificate, a handbook → values; three tasks ask for something the document doesn't hold |
| Computing from tables | Produktion, Einkauf | 8 | a recipe, a week plan, tier prices, stock → numbers and dates |
| Using tools | Kundenservice | 11 | one customer message, the model works with a simulated order system (up to 14 requests); only the system's state afterwards is scored |
| Reading pictures | Wareneingang | 10 | a label, a delivery note, a chart, a temperature curve, a stamped certificate → values; five tasks need a comparison (which of three labels is past its date, what is missing against the order, which invoice line does not add up) |
| Code | IT | 10 | a small JavaScript function for the web shop, answered as source text in one code block and run against test calls |

The tasks are in German, the language the company works in; one mail is in English.

## How a run works

- Every task runs 12 times (`--quick`: 5) with different seeds. A task's score is the share of runs it solved; a
  dimension's score is the sum over its tasks. Tasks solved in some runs only are counted as "unstable".
- Sampling follows the model maker's recommendation for the model family, thinking mode and kind of task, where the
  maker's page gives one (`ai_serve_benchmark/sampling.py`, each entry with its source). Without an entry no sampling
  parameters are sent: the server's defaults apply, which with llama.cpp are the settings the model file carries.
  Temperature 0 is never used.
- Thinking is switched on or off explicitly (`chat_template_kwargs.enable_thinking`).
- Every field of an answer is explained in the prompt: its name, type or allowed values, and a few words on
  what it holds (`ai_serve_benchmark/fields.py`). A server uses the JSON schema only to restrict the output --
  llama.cpp does not show it to the model -- so nothing the model needs stands in the schema alone.
  `--prompt-style examples` adds one example answer with invented values; an answer that holds one of those
  values where another was expected is counted ("copied example").
- Answers must follow the task's JSON schema (`response_format`); code is answered as plain source text. Comparison rules: strings ignore case, whitespace
  and quotation marks around the whole text; numbers allow half a cent; `null`, `true`, `false` exactly; lists
  without order.
- Speed: the first run of each task goes out alone and is timed; the others are sent four at a time. The first
  answered request (model loading included) is reported apart.
- Counted on the side: answers that are not JSON, answers cut off at the token limit, tool calls that name no tool
  or break its schema, code that throws or runs into the time limit. Requests the server did not answer are left
  out of the scores, and the result is marked incomplete.
- Each result file records this machine (OS, CPU, RAM, GPUs) and, if the server is ai-serve, the server's machine
  and how the model was loaded.

When the server is ai-serve, the gateway's own behaviour is part of what is measured: it validates structured
answers and retries some failed ones.

## Code written by a model

The code dimension runs JavaScript that a model wrote. It runs only inside a Web Worker of a headless Chromium
(Playwright) with Chromium's own sandbox switched on, offline, with a time limit, and the verdict is computed
outside the model's code. Before the code starts, every global that is not plain JavaScript is removed from the
worker (no nested workers, Blob, WebAssembly, fetch ...), and memory in typed arrays has a budget of 256 MB per run.
That budget is a rule inside the JavaScript engine, not a limit of the operating system: it holds against the
routes tried in `tests/test_sandbox.py`, which also holds the other rules and the attacks tried against them.

## Texts and pictures: checked by a person

Two things are not scored by comparing fields, and no model's opinion is used as a score:

**Texts for people** (a newsletter, a reply to a complaint, a card for the café, a reminder). Models write them,
a person compares two at a time without knowing who wrote which:

```bash
python3 -m ai_serve_benchmark texts --model <a> --model <b>     # results/texts.json
python3 -m ai_serve_benchmark compare                           # results/texts.compare.html + texts.key.json
python3 -m ai_serve_benchmark votes results/texts.key.json votes.json
```

Every task names a length (80 to 120 words); only texts inside it are paired, and a pair's texts differ by at most
10 % in length. Every model stands left as often as right (one apart at most), the order is shuffled, formatting
marks are removed. The count also shows how often the rater chose left and right.

**Pictures made by a model.** A picture model gets a description; each picture has a fixed list of yes/no
questions ("Does a horse stand on the letter e?"). A person ticks the list on a blind page, a vision model answers
the same list as structured data, and the count shows both and how often they agree:

```bash
python3 -m ai_serve_benchmark pictures --model <picture model> --model <another>    # results/pictures/
python3 -m ai_serve_benchmark sheet                                # sheet.html + key.json
python3 -m ai_serve_benchmark look --model <vision model>          # ticks-<model>.json
python3 -m ai_serve_benchmark ticks results/pictures/key.json ticks.json --other results/pictures/ticks-<model>.json
```

## Status

Written on 2026-12-03/04, on one machine (RTX 3090 + RTX 4060 Ti, llama.cpp b12818 through ai-serve).

**The only full run so far is of an earlier task set.** Six models, thinking off, 12 runs per task, world seed 1:

| Model | Inbox (12) | Data (10) | Documents (8) | Tables (8) | Tools (10) | Pictures (9) | Code (9) | Unstable tasks | Time |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3-0.6B-Q8_0 | 0.2 | 0.2 | 1.1 | 0.0 | 3.2 | – | 1.0 | 8 | 4 min |
| MiniCPM5-2B-Q8_0 | 6.2 | 3.8 | 4.0 | 1.3 | 8.9 | – | 3.0 | 28 | 4 min |
| gemma-4-E4B-it-qat-UD-Q4_K_XL | 11.0 | 8.0 | 6.4 | 3.4 | 9.7 | 7.0 | 7.2 | 15 | 6 min |
| Qwen3.5-4B-Q8_0 | 11.0 | 6.5 | 6.8 | 2.8 | 8.9 | 7.8 | 4.8 | 20 | 9 min |
| gemma-4-12b-it-qat-q4_0 | 12.0 | 8.0 | 6.4 | 7.0 | 10.0 | 9.0 | 8.0 | 5 | 13 min |
| gemma-4-26B-A4B-it-UD-Q4_K_M | 11.3 | 8.5 | 6.0 | 7.0 | 10.0 | – | 9.0 | 5 | 11 min |

"–": the model (as loaded here) takes no pictures. "Unstable": tasks solved in some of the 12 runs only.

`results/report.html` (made by `report`) opens every task to the prompt as it was sent, every single answer, its
verdict and what was expected; result files written before 2026-12-04 hold the answers but not the prompts.

After that run the tasks were changed twice. First, because the large models solved every tool task and almost every inbox
task: five tool tasks and six inbox mails were replaced by harder ones, three picture tasks and two code tasks were
added (two easy picture tasks and one easy code task removed). **For today's tasks these numbers no longer hold in
those four dimensions**; data, documents and tables are unchanged. What has been run on today's tasks: the two 4B
models, 5 runs, inbox and tools only -- tools 7.2 and 7.4 of 10 (before: 9.7 and 8.9), inbox 9.6 and 8.6 of 12
(before: 11.0 and 11.0; measured before the last rewording of the sender rule). The 12B model then solved
these harder tasks almost completely too (5 runs: tools 10 of 10, pictures 10 of 10, inbox 11.4 of 12, code 7.4 of
10), so two more tool tasks and two more picture tasks were added.

Second, after an audit of every failed answer (does the prompt contradict itself?) and every easy success (does
the prompt give the answer away?). It found no wrong expected value, but: "null" in a German prompt was read as
the number 0 by the large models; most failed code answers of the larger models were not wrong code but a closing
brace lost in the JSON string the code had to be wrapped in, or a cut at 1024 tokens; a refusal of the order
system named the date that was asked for; some inbox rules spelled out the trap; "which ingredients are bold"
could be answered without seeing; two inbox mails were solved by always taking the first allowed value; and a
document question by reading the first row. All of that is changed (see the commit of 2026-12-04 "Fixes from an
audit ..."). **Nothing has been run on the tasks as they are now**, so every number above is history, not a
result of this version.

How the tasks were checked:

- Three independent audits by a second agent that got the tasks without the solutions. In the first two it solved
  all 66 tasks of the earlier set from the prompts alone (65 passed the scoring; the one miss was a scoring rule
  that was too strict and has been changed), then reviewed the code and attacked the sandbox. In the third it
  solved today's 22 inbox and tool tasks blind for world seeds 1-3 (all passed). Findings fixed: server errors
  were counted as wrong answers; test data that contradicted itself (delivered orders dated in the future,
  deliveries on Sundays); a tax amount a cent off in some seeds; Chromium was running without its own sandbox; an
  out-of-memory answer could hang a whole run; tests too weak to catch some wrong code; 8 requests per tool episode
  were too few for a model that looks every order up first (now 14); two inbox rules that could be read two ways.
- The new picture and code tasks have not been audited by a second agent.
- For every task of the earlier set that no model or only the largest solved, the answers were read: the failures
  seen were the models' (a forgotten freight line, 3 instead of 4 boxes for 13 cakes, `0` where the document holds
  no value, a date in the wrong format), not the expected values. The same was done for the 4B models' failures on
  the new inbox and tool tasks (invented order numbers, another shop's order cancelled unchecked, a private buyer
  sent to sales).

What is not known or not good yet:

- **One machine, one world seed.** How much the numbers move between machines, llama.cpp builds and seeds has not
  been measured. A difference of half a point between two models means little.
- **Whether the harder tasks leave room at the top is not shown** until the large models have run them.
  `tables/oven` and `extraction/invoice_discount` were solved by no model in the earlier run -- it is not shown
  that a stronger model solves them.
- **Thinking** was run once: the 12B model, 5 runs, on the earlier task set. It then solved the two tasks no model
  had solved without thinking, and tables 8 of 8 -- but lost points on plain order mails, where 9 answers were cut
  at the limit of 4096 tokens. Whether it thinks without end there or the limit is too low has not been looked at.
- The example of the prompt style "examples" is one example answer, not pairs of example input and output.
- The text comparison is built and tested with stand-in servers; no model has written a text for it and no person
  has rated any. For the picture lists, seven installed picture models have drawn the two tasks; no person and no
  vision model has ticked them yet.
- Sampling recommendations are in the table only for Qwen3 and Qwen3.5; Gemma 4 and MiniCPM5 ran on the settings
  their model files carry.
- Speed: ai-serve passed on only tokens per whole request in the full run, not llama.cpp's own timings.

## License

AGPL-3.0-or-later. The pictures are drawn with the DejaVu fonts (`ai_serve_benchmark/assets/`, their licence is
next to them).
