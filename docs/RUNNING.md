# Running the benchmark

The short version is in the [README](../README.md#try-it). This page has every kind of run and every option.

## Setting up

Python 3.9+. Most tasks need nothing beyond Python. Pictures and scans need Pillow; code, the web page and the game
need Playwright with Chromium; Java needs Linux with bubblewrap and a JDK. `setup.sh` puts Pillow, Playwright and
Chromium into a `.venv` of its own and says whether Java can run. **Run only on Linux so far** (Ubuntu, llama.cpp
through ai-serve); nothing in it is meant for Linux only except the Java task, but no one has tried macOS or Windows.

The benchmark talks only to the OpenAI-compatible API (`/v1/chat/completions`), so other such servers (Ollama,
LM Studio) should work too; it has only been run through ai-serve and llama-server.

## Kinds of run and options

```bash
git clone https://github.com/geonom/ai-serve-benchmark && cd ai-serve-benchmark
sh setup.sh                                                                        # optional, see above
.venv/bin/python -m ai_serve_benchmark run --schnelltest --model <model>          # the quick test
.venv/bin/python -m ai_serve_benchmark run --mini --model <model>                 # the quick test, two runs a case
.venv/bin/python -m ai_serve_benchmark run --schnelltest --lang en --model <model> # the same tasks in English
.venv/bin/python -m ai_serve_benchmark run --thinking both --model <model>        # every case, with and without thinking
.venv/bin/python -m ai_serve_benchmark report results                             # results/report.html
.venv/bin/python -m ai_serve_benchmark serve --results results                    # the result pages, on 127.0.0.1
```

- **The quick test** (`--schnelltest`): the 17 compared tasks, one hand-written case per level (the most
  representative one, `cases/quick.json`), each case five times, thinking only where it measurably helps (below):
  15 runs per task. Measured on 2026-12-08 on rented RTX 3060/4060 Ti/A5000/3090 cards: 19 minutes (Qwen3 0.6B),
  37 to 59 minutes for most models of 4 to 26B, 80 to 113 minutes for Gemma 4 12B, Granite 4.2 8B, Qwen3.8-27B and
  the 2-bit Gemma 4 E4B. The game's five runs are played side by side since then.
- **The mini test** (`--mini`): the quick test with two runs a case instead of five (6 runs per task), for new
  models that take hours. Worked out on 27 quick tests (17 models in German, 10 in English) by keeping only their first
  two runs: the overall rating stayed within 2 points of the quick test on average, 6 at most, and the order of the
  models almost unchanged (Spearman 0.99). One run a case was 2.7 points off on average but up to 10; keeping fewer
  tasks instead of fewer runs was worse (3.5 to 7 points). What it cannot show is a task's reliability. The front page
  marks such models "mini" and uses a mini test only for tasks without a quick test. Wall time falls by less than the
  runs (the first run of a case is timed alone, the others run side by side).
- **English** (`--lang en`): every case translated for Whitecrumb, an invented British bakery for vegan cheesecakes:
  the same situations and numbers, pounds instead of euros, the scans and pictures redone in English
  (`cases_en/`). Answers are judged by the same rules; the front page shows each model in both languages.
- **Speed** (`speed --model <model>`): reading and writing speed by filled context, apart from the tasks. It reads
  llama.cpp's own timings; `--client-timing` streams the answer and times it here instead, for servers that send none
  (Ollama, LM Studio, other engines) -- and to compare engines the same way, use it for all of them. Checked against
  llama-server: writing came out the same as the server's own figure; reading about 20 % lower at 8,000 tokens,
  since the wait for the first token includes the connection and the first token itself. `--base-url` points at
  the server, `--fill` picks the sizes. The results pages show runs of several engines on several machines from
  `results/engines/<machine>/` as "Engines and hardware" (layout in `ai_serve_benchmark/engines.py`); ours:
  [ENGINES.md](ENGINES.md).
- **What made small models do more, and what didn't** -- thinking, tools, language, fewer runs, a relay of fresh
  sessions, quantization, each measured on the same cases: [OPTIMISING.md](OPTIMISING.md).
- **The relay** (`relay --model <model>`): each quick-test case of documents, tables, matching and planning asked
  directly and handed through three fresh sessions -- the task to `handover.md`, that alone to `plan.md` and
  `data.csv`, those alone (with the task's rules and answer form) to the answer, scored like a direct one. Does a
  relay of fresh sessions solve more than one session? Nobody talks the task through here: the model writes the
  handover alone; `--variant check` adds a fresh session that completes the handover against the documents,
  `--case` limits a run to the cases a model does not already solve, `--no-direct` skips the direct answers already
  measured. On those cases the relay with the second look solved Qwen3.8 27B 100 % (directly 64 %), Gemma 4 12B 75 %
  (43 %), Gemma 4 E4B 26 % (39 %), at 8 to 12 times the tokens -- details in [OPTIMISING.md](OPTIMISING.md). Results in `results/relay/`.
- **The full run**: every case (nine per task, the scans twelve, the game three), five runs each, `--thinking both`.
  Measured: gpt-oss-20b 36 minutes without thinking and 233 with; Granite 4.2 8B 309 minutes without. Over 12 models
  the quick test ranked them as the full run did (Spearman 0.97; per model and task 0.91, a typical difference of
  10 points).
- **The front page** (`serve` at `/`, and `report` writes it as `overview.html` beside `report.html`): the quick
  tests of a results folder for people who don't read benchmarks -- an overall rating that can be weighted by use
  and by the memory of one's graphics card, and per task a page with a plain-language answer, every case, every run
  and every fault with its severity. It counts per model, task and mode the newest quick-test run; it works offline,
  in English and German. A speed table and a coding-tool comparison appear only when the folder holds an
  `extra.json` with them (its form: `ai_serve_benchmark/overview.py`); there, too, a readable name and the file size
  per model (`models`), which the result files mostly don't hold -- without a size a model counts as fitting every
  graphics card. Every answer in detail stays one link away
  (the site's `index.html`, or `report.html`).
- **Two result sets run by run** (`paired <A> <B>`): each side a folder, a file or a quoted glob; files of one
  side are merged.

  ```bash
  .venv/bin/python -m ai_serve_benchmark paired "results/q3/*.json" "results/q8/*.json" --label-a Q3 --label-b Q8
  ```

  It pairs the runs with the same task, case and seed and prints each side's share solved with its 95 % range, the
  pairs only one side solved (in total and per task), the McNemar p-value on them and how many runs had no partner
  (see [METHOD.md](METHOD.md)).
- `--base-url` points at another server (default: ai-serve on this machine, `http://127.0.0.1:8030`); a key comes
  from `AI_SERVE_API_KEY` or `OPENAI_API_KEY`.
- `--thinking off|on|both|targeted` (default off; targeted: on only for inbox, documents, tables, tables with a
  calculator and Java, where it added 19 to 34 points over all models in the full run), `--only <task>`,
  `--parallel <n>`, `--effort-off low --effort-on high` for models with levels instead of a switch (gpt-oss).
- `--prompt-style describe|examples|both` (default describe), see [METHOD.md](METHOD.md).
- A task that can't run on a machine is skipped and named in the result, as are picture tasks for a model that takes
  no pictures.

## Texts and pictures, judged by a person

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
