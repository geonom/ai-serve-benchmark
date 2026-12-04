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
| Sorting the inbox | Posteingang | 12 | a mail → department, kind of sender, about an allergy?, order number |
| Reading data out | Vertrieb, Buchhaltung | 10 | an order mail or a supplier's invoice → the form's fields |
| Questions about a document | Qualitätssicherung | 8 | a product sheet, delivery terms, the hygiene certificate, a handbook → values; three tasks ask for something the document doesn't hold |
| Computing from tables | Produktion, Einkauf | 8 | a recipe, a week plan, tier prices, stock → numbers and dates |
| Using tools | Kundenservice | 10 | one customer message, the model works with a simulated order system; only the system's state afterwards is scored |
| Reading pictures | Wareneingang | 9 | a label, a delivery note, a chart, a temperature log, a stamped certificate → values |
| Code | IT | 9 | a small JavaScript function for the web shop, run against test calls |

The tasks are in German, the language the company works in; one mail is in English.

## How a run works

- Every task runs 12 times (`--quick`: 5) with different seeds. A task's score is the share of runs it solved; a
  dimension's score is the sum over its tasks. Tasks solved in some runs only are counted as "unstable".
- Sampling follows the model maker's recommendation for the model family, thinking mode and kind of task, where the
  maker's page gives one (`ai_serve_benchmark/sampling.py`, each entry with its source). Without an entry no sampling
  parameters are sent: the server's defaults apply, which with llama.cpp are the settings the model file carries.
  Temperature 0 is never used.
- Thinking is switched on or off explicitly (`chat_template_kwargs.enable_thinking`).
- Answers must follow the task's JSON schema (`response_format`). Comparison rules: strings ignore case, whitespace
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
outside the model's code. The rules and the attacks tried against them are in `tests/test_sandbox.py`. Known limit:
memory in typed arrays is not capped within the 3-second time limit.

## Status

Written on 2026-12-03/04. What has been run so far: one machine (RTX 3090 + RTX 4060 Ti, llama.cpp b12818
through ai-serve), six models, thinking off, 12 runs per task, world seed 1:

| Model | Inbox (12) | Data (10) | Documents (8) | Tables (8) | Tools (10) | Pictures (9) | Code (9) | Unstable tasks | Time |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3-0.6B-Q8_0 | 0.2 | 0.2 | 1.1 | 0.0 | 3.2 | – | 1.0 | 8 | 4 min |
| MiniCPM5-2B-Q8_0 | 6.2 | 3.8 | 4.0 | 1.3 | 8.9 | – | 3.0 | 28 | 4 min |
| gemma-4-E4B-it-qat-UD-Q4_K_XL | 11.0 | 8.0 | 6.4 | 3.4 | 9.7 | 7.0 | 7.2 | 15 | 6 min |
| Qwen3.5-4B-Q8_0 | 11.0 | 6.5 | 6.8 | 2.8 | 8.9 | 7.8 | 4.8 | 20 | 9 min |
| gemma-4-12b-it-qat-q4_0 | 12.0 | 8.0 | 6.4 | 7.0 | 10.0 | 9.0 | 8.0 | 5 | 13 min |
| gemma-4-26B-A4B-it-UD-Q4_K_M | 11.3 | 8.5 | 6.0 | 7.0 | 10.0 | – | 9.0 | 5 | 11 min |

"–": the model (as loaded here) takes no pictures. "Unstable": tasks solved in some of the 12 runs only.

How the tasks were checked:

- Two independent audits by a second agent that got the tasks without the solutions: it solved all 66 tasks from the
  prompts alone (65 passed the scoring; the one miss was a scoring rule that was too strict and has been changed),
  then reviewed the code and attacked the sandbox. Findings fixed since: server errors were counted as wrong
  answers; test data that contradicted itself (delivered orders dated in the future, deliveries on Sundays); a tax
  amount a cent off in some seeds; Chromium was running without its own sandbox; an out-of-memory answer could hang
  a whole run; tests too weak to catch some wrong code.
- For every task that no model or only the largest solved, the answers were read: the failures seen were the
  models' (a forgotten freight line, 3 instead of 4 boxes for 13 cakes, `0` where the document holds no value, a
  date in the wrong format), not the expected values.

What is not known or not good yet:

- **One machine, one world seed, one run of the whole thing.** How much the numbers move between machines, llama.cpp
  builds and seeds has not been measured. A difference of half a point between two models means little.
- **The top is crowded in two dimensions.** The two largest models solve every tool task and almost every inbox task;
  those dimensions separate small models from mid-sized ones, not mid-sized from large ones. `tables/oven` and
  `extraction/invoice_discount` were solved by no model -- that may be right for these models without thinking, but
  it is not shown that a stronger model solves them.
- **Thinking has not been run.**
- The second audit covered pictures and code for world seeds 1-3 and 7 by eye, more by script; pictures for other
  seeds may still have layout problems.
- Texts written for people (marketing, replies to customers) are not part of this: they would need a blind
  comparison by a person, which is not built.
- Sampling recommendations are in the table only for Qwen3 and Qwen3.5; Gemma 4 and MiniCPM5 ran on the settings
  their model files carry.

## License

AGPL-3.0-or-later. The pictures are drawn with the DejaVu fonts (`ai_serve_benchmark/assets/`, their licence is
next to them).
