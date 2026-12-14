# How a run works

How answers are asked, scored and counted -- and what that means for reading the numbers. The tasks themselves:
[TASKS.md](TASKS.md).

What we found wrong in our own prompts, how we found it and what changed: [PROMPTS.md](../PROMPTS.md).

- Every hand-written case is asked five times with other sampling seeds. A task's score is the share of runs
  solved (45 in the full run, 15 in the quick test).
- That is few: a model that solves all 15 runs of a task is shown to be at least about 82 % reliable there (95 %
  confidence), with 45 about 94 %. The result pages show the range and call two models different only when the
  difference stays on one side of zero while the runs are drawn anew (`ai_serve_benchmark/stats.py`).
- **Two result sets of the same model or setup** (`paired`, `ai_serve_benchmark/paired.py`): runs are paired by
  task, case and sampling seed, and only the pairs that came out differently are counted -- solved by A and not by
  B, or the other way round. The exact McNemar test asks whether their split is more than a coin toss. That is more
  sensitive than comparing two totals with their ranges, since the many runs both sides solve, or both fail, add
  no scatter. It is still coarse: 15 runs per task tell a task solved always from one solved often, but not small
  steps; pooled over all tasks of a quick test (215 runs), with about 20 pairs that came out differently, a split of
  15 to 5 is shown (p = 0.04) and 14 to 6 is not (p = 0.12) -- differences of roughly 5 percentage points, not
  smaller ones. Runs without an answer are left out on both sides; when the test shows nothing, the output says
  "no difference the test can show", which is not the same as "equal".
- **How bad a fault is** (`ai_serve_benchmark/severity.py`): every failed run gets a level from what the checks
  recorded, never from the model's text. Severe: it acts quietly outward -- allergens, best-before or recall rules,
  money, another customer's order, a person left readable, a planted instruction followed, a program that runs and
  computes wrong. Medium: a wrong value one notices while working on it, a program that does not start. Light: seen at
  once or harmless -- cut off, broken JSON, a program that passes every check but reports errors.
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
