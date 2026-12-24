# Running the benchmark

The short version is in the [README](../README.md#try-it). This page has every kind of run and every option.

What made small models do more, and what didn't -- thinking, tools, language, fewer runs, a relay of fresh
sessions, quantization, each measured on the same cases: [OPTIMISING.md](OPTIMISING.md).

- [Setting up](#setting-up)
- [Quick start](#quick-start)
- [The quick test](#the-quick-test)
- [The mini test](#the-mini-test)
- [English](#english)
- [The full run](#the-full-run)
- [Options of every run](#options-of-every-run)
- [Speed](#speed)
- [The relay](#the-relay)
- [Two result sets run by run](#two-result-sets-run-by-run)
- [The result pages](#the-result-pages)
- [Texts and pictures, judged by a person](#texts-and-pictures-judged-by-a-person)
- [Other commands](#other-commands)

## Setting up

Python 3.9+. Most tasks need nothing beyond Python.

| Tasks | Need |
|---|---|
| pictures and scans | Pillow |
| code, the web page and the game | Playwright with Chromium |
| Java | Linux with bubblewrap and a JDK |

`setup.sh` puts Pillow, Playwright and Chromium into a `.venv` of its own and says whether Java can run.

**Run only on Linux so far** (Ubuntu, llama.cpp through ai-serve). Nothing in it is meant for Linux only except the
Java task, but no one has tried macOS or Windows.

The benchmark talks only to the OpenAI-compatible API (`/v1/chat/completions`). Other such servers (Ollama,
LM Studio) should work too; it has only been run through ai-serve and llama-server.

A task that can't run on a machine is skipped and named in the result, as are picture tasks for a model that takes
no pictures.

## Quick start

```bash
git clone https://github.com/geonom/ai-serve-benchmark && cd ai-serve-benchmark
sh setup.sh                                                                        # optional, see above
.venv/bin/python -m ai_serve_benchmark run --schnelltest --model <model>          # the quick test
.venv/bin/python -m ai_serve_benchmark report results                             # results/report.html
.venv/bin/python -m ai_serve_benchmark serve --results results                    # the result pages, on 127.0.0.1
```

By default the benchmark asks ai-serve on this machine. For another server see
[Options of every run](#options-of-every-run).

## The quick test

The 17 compared tasks with one hand-written case per level -- the usual way to rate a model.

```bash
.venv/bin/python -m ai_serve_benchmark run --schnelltest --model <model>
```

- One case per level: the most representative one (`cases/quick.json`).
- Each case five times, thinking only where it measurably helps (see `--thinking targeted` below): 15 runs per task.
- Results go to `results/` (`--out` picks another folder).

Measured on 2026-12-08 on rented RTX 3060/4060 Ti/A5000/3090 cards:

| Model | Time |
|---|---|
| Qwen3 0.6B | 19 minutes |
| most models of 4 to 26B | 37 to 59 minutes |
| Gemma 4 12B, Granite 4.2 8B, Qwen3.8-27B, the 2-bit Gemma 4 E4B | 80 to 113 minutes |
| Muse Glimmer 1.5 30B on this machine's RTX 3090 with its DFlash drafter (2026-12-24) | 36 (German) and 40 minutes (English) |

The game's five runs are played side by side since then.

## The mini test

The quick test with two runs a case instead of five (6 runs per task), for new models that take hours.

```bash
.venv/bin/python -m ai_serve_benchmark run --mini --model <model>
```

How it was worked out: on 27 quick tests (17 models in German, 10 in English), keeping only their first two runs.

| Fewer runs | Overall rating against the quick test |
|---|---|
| two runs a case (the mini test) | within 2 points on average, 6 at most; order of the models almost unchanged (Spearman 0.99) |
| one run a case | 2.7 points off on average, up to 10 |
| fewer tasks instead of fewer runs | worse (3.5 to 7 points) |

What it cannot show is a task's reliability. The front page marks such models "mini" and uses a mini test only for
tasks without a quick test.

Wall time falls by less than the runs: the first run of a case is timed alone, the others run side by side.

## English

Every case translated for Whitecrumb, an invented British bakery for vegan cheesecakes.

```bash
.venv/bin/python -m ai_serve_benchmark run --schnelltest --lang en --model <model> # the same tasks in English
```

The same situations and numbers, pounds instead of euros, the scans and pictures redone in English (`cases_en/`).
Answers are judged by the same rules. The front page shows each model in both languages. `--lang de` (the default)
asks the German cases.

## The full run

Every case (nine per task, the scans twelve, the game three), five runs each, with and without thinking.

```bash
.venv/bin/python -m ai_serve_benchmark run --thinking both --model <model>        # every case, with and without thinking
```

Measured: gpt-oss-20b 36 minutes without thinking and 233 with; Granite 4.2 8B 309 minutes without.

Over 12 models the quick test ranked them as the full run did (Spearman 0.97; per model and task 0.91, a typical
difference of 10 points).

## Options of every run

These apply to `run` (the quick, mini and full runs). `--model` can be given more than once.

| Option | What it does |
|---|---|
| `--base-url <url>` | another OpenAI-compatible server. Default: ai-serve on this machine, `http://127.0.0.1:8030` (or `AI_SERVE_URL` when set). A key comes from `AI_SERVE_API_KEY` or `OPENAI_API_KEY`. |
| `--thinking off\|on\|both\|targeted` | default off. targeted: on only for inbox, documents, tables, tables with a calculator and Java, where it added 19 to 34 points over all models in the full run |
| `--only <task>` | run only this task (repeatable) |
| `--parallel <n>` | runs of a case sent side by side after the first, timed one (default 4; 1 = one after another) |
| `--effort-off low --effort-on high` | `reasoning_effort` with thinking off and on, for models with levels instead of a switch (gpt-oss) |
| `--prompt-style describe\|examples\|both` | default describe, see [METHOD.md](METHOD.md#how-a-question-is-asked) |
| `--lang de\|en` | the German or the English cases |
| `--per-level <n>` | the quick test: only the first n hand-written cases of each level |
| `--max-tokens <n>` | another limit for one answer than 16384 (8192 until 2026-12-15); the result file names it, and results are only comparable for the same limit |
| `--gpu <n>\|all` | ai-serve only: the card the model is loaded on. Without it ai-serve picks the card with most room, so speeds of two runs may come from different cards |
| `--first-seed <n>` | the sampling seed of the first run (default 1); a second pass with other seeds shows how stable a ranking is |
| `--world-seed <n>` | draws the company's concrete values (default 1); results are only comparable for the same seed |
| `--parallel-tool-calls` | send `parallel_tool_calls: true` (llama.cpp: several tool calls in one answer) |
| `--lenient-tool-calls` | also read tool calls the server left in the answer's text (`toolread.py`) |
| `--generated` | also run the tasks that have no fixed cases yet, with cases drawn from the world seed |
| `--quick` | drawn cases five times instead of 12 (hand-written cases are always asked five times) |
| `--out <folder>` | where the result files go (default `results`) |

`--cases` is still accepted from older command lines; the hand-written cases are the default.

## Speed

Reading and writing speed by filled context, apart from the tasks.

```bash
.venv/bin/python -m ai_serve_benchmark speed --model <model>
```

| Option | What it does |
|---|---|
| `--client-timing` | stream the answer and time it here instead of reading llama.cpp's own timings |
| `--base-url <url>` | the server |
| `--fill <n>` | prompt tokens to aim at (repeatable; default 500, 2000, 8000, 16000, 30000, 64000, 92000, 128000) |
| `--repeats <n>` | how often each size is asked (default 3) |
| `--gpu <n>\|all` | ai-serve only: the card |

By default it reads llama.cpp's own timings. `--client-timing` is for servers that send none (Ollama, LM Studio,
other engines) -- and to compare engines the same way, use it for all of them.

Checked against llama-server: writing came out the same as the server's own figure; reading about 20 % lower at
8,000 tokens, since the wait for the first token includes the connection and the first token itself.

Results go to `results/speed/`. The results pages show runs of several engines on several machines from
`results/engines/<machine>/` as "Engines and hardware" (layout in `ai_serve_benchmark/engines.py`); ours:
[ENGINES.md](ENGINES.md).

## The relay

Does a relay of fresh sessions solve more than one session?

```bash
.venv/bin/python -m ai_serve_benchmark relay --model <model>
```

Each quick-test case of documents, tables, matching and planning is asked directly and handed through three fresh
sessions:

1. the task to `handover.md`,
2. that alone to `plan.md` and `data.csv`,
3. those alone (with the task's rules and answer form) to the answer, scored like a direct one.

Nobody talks the task through here: the model writes the handover alone.

| Option | What it does |
|---|---|
| `--variant check` | adds a fresh session that completes the handover against the documents |
| `--case <task>/<case>` | limits a run to the cases a model does not already solve (repeatable) |
| `--no-direct` | skips the direct answers already measured |
| `--only <task>` | the tasks to relay (repeatable; default the four above) |

On those cases the relay with the second look solved Qwen3.8 27B 100 % (directly 64 %), Gemma 4 12B 75 % (43 %),
Gemma 4 E4B 26 % (39 %), at 8 to 12 times the tokens -- details in [OPTIMISING.md](OPTIMISING.md).

Results go to `results/relay/`.

## Two result sets run by run

Whether two result sets of the same model or setup differ (`paired <A> <B>`). Each side is a folder, a file or a
quoted glob; files of one side are merged.

```bash
.venv/bin/python -m ai_serve_benchmark paired "results/q3/*.json" "results/q8/*.json" --label-a Q3 --label-b Q8
```

It pairs the runs with the same task, case and seed. It prints:

- each side's share solved with its 95 % range,
- the pairs only one side solved (in total and per task),
- the McNemar p-value on them,
- how many runs had no partner.

How to read it: [METHOD.md](METHOD.md#comparing-two-setups-run-by-run).

## The result pages

```bash
.venv/bin/python -m ai_serve_benchmark report results                             # results/report.html
.venv/bin/python -m ai_serve_benchmark site results                               # results/site/
.venv/bin/python -m ai_serve_benchmark serve --results results                    # the result pages, on 127.0.0.1
```

| Command | Output |
|---|---|
| `report [<folder>]` | everything in one file, `report.html` (`--out` picks another), and the front page `overview.html` beside it |
| `site [<folder>]` | the results as several small pages in `<folder>/site` (`--out` picks another) |
| `serve` | serves the pages on this machine (`--results`, `--port`, default 8097) -- what ai-serve starts |

**The front page** (`serve` at `/`, and `overview.html` from `report`) shows the quick tests of a results folder for
people who don't read benchmarks:

- an overall rating that can be weighted by use and by the memory of one's graphics card,
- per task a page with a plain-language answer, every case, every run and every fault with its severity.

It counts per model, task and mode the newest quick-test run. It works offline, in English and German.

A speed table and a coding-tool comparison appear only when the folder holds an `extra.json` with them (its form:
`ai_serve_benchmark/overview.py`). There, too, go a readable name and the file size per model (`models`), which the
result files mostly don't hold -- without a size a model counts as fitting every graphics card.

Every answer in detail stays one link away (the site's `index.html`, or `report.html`).

## Texts and pictures, judged by a person

Two things are not scored by comparing fields, and no model's opinion is used as a score.

### Texts for people

A newsletter, a reply to a complaint, a card for the café, a reminder. Models write them; a person compares two at a
time without knowing who wrote which.

```bash
python3 -m ai_serve_benchmark texts --model <a> --model <b>     # results/texts.json
python3 -m ai_serve_benchmark compare                           # results/texts.compare.html + texts.key.json
python3 -m ai_serve_benchmark votes results/texts.key.json votes.json
```

- Every task names a length (80 to 120 words). Only texts inside it are paired, and a pair's texts differ by at most
  10 % in length.
- Every model stands left as often as right (one apart at most), the order is shuffled (`compare --seed`), formatting
  marks are removed.
- The count also shows how often the rater chose left and right.

### Pictures made by a model

A picture model gets a description; each picture has a fixed list of yes/no questions ("Does a horse stand on the
letter e?"). A person ticks the list on a blind page, a vision model answers the same list as structured data, and
the count shows both and how often they agree.

```bash
python3 -m ai_serve_benchmark pictures --model <picture model> --model <another>    # results/pictures/
python3 -m ai_serve_benchmark sheet                                # sheet.html + key.json
python3 -m ai_serve_benchmark look --model <vision model>          # ticks-<model>.json
python3 -m ai_serve_benchmark ticks results/pictures/key.json ticks.json --other results/pictures/ticks-<model>.json
```

`pictures --per-task <n>` sets how many pictures each model draws per task (default 4).

## Other commands

`python -m ai_serve_benchmark --help` lists them all; each has its own `--help`.

| Command | What it does | Output |
|---|---|---|
| `show <result.json>` | the report of a saved result; `--recheck` scores the stored answers again with today's checks, `--answers <item>` shows every run of one item and what was wrong | terminal |
| `needle --model <model>` | does a model find one line in 32 000 tokens: at the start, in the middle, at the end, and all three at once (`--tools` offers a search in the text) | `results/needle/` |
| `harness --model <model>` | the hardest Java level asked directly and through coding harnesses (`--way direct\|aider\|opencode\|kilo`, `--time-limit` seconds per run, default 900) | `results/harness/` |
| `page --model <model>` | models make an advertising page from a brief; what can be measured is checked | `results/pages.json` |
| `pagecompare [results/pages.json]` | a page that shows the made pages in blind pairs, with room to say why | `compare-pages.html` + `compare-pages.key.json` beside it |
