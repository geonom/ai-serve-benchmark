# ai-serve-benchmark

Short everyday tasks for local language models, all set in one invented company. The model answers with structured
data, and each field is compared exactly with the expected value; no free text is judged, and no model judges
another. A run records how often each task was solved, how fast, and on which machine.

<p align="center"><img src="docs/images/front-page-rating.webp" width="760" alt="The front page's overall rating: sixteen local models ranked by the share of runs solved, with severe mistakes taken off, tokens per answer and the memory each needs"><br>
<sub>The front page (<code>report</code> writes it, <code>serve</code> shows it): the quick test's overall rating, weighted by what you need
the model for and filtered by your graphics card. Every task has a page of its own with every case, run and fault.</sub></p>

Early alpha. Part of [ai-serve](https://github.com/geonom/ai-serve) (installable there by a click under Apps &
Services → Plugins), but it talks only to the OpenAI-compatible API (`/v1/chat/completions`), so it also runs against
Ollama, LM Studio or any other such server. Python 3.9+. **Run only on Linux so far** (Ubuntu, llama.cpp through
ai-serve); nothing in it is meant for Linux only except the Java task, but no one has tried macOS or Windows.

Most tasks need nothing beyond Python. Pictures and scans need Pillow; code, the web page and the game need
Playwright with Chromium; Java needs Linux with bubblewrap and a JDK. `setup.sh` puts Pillow, Playwright and Chromium
into a `.venv` of its own and says whether Java can run.

## Run it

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
- **What made small models do more, and what didn't** -- thinking, tools, language, fewer runs, a relay of fresh
  sessions, quantization, each measured on the same cases: [docs/OPTIMISING.md](docs/OPTIMISING.md).
- **The relay** (`relay --model <model>`): each quick-test case of documents, tables, matching and planning asked
  directly and handed through three fresh sessions -- the task to `handover.md`, that alone to `plan.md` and
  `data.csv`, those alone (with the task's rules and answer form) to the answer, scored like a direct one. Does a
  relay of fresh sessions solve more than one session? Nobody talks the task through here: the model writes the
  handover alone; `--variant check` adds a fresh session that completes the handover against the documents,
  `--case` limits a run to the cases a model does not already solve, `--no-direct` skips the direct answers already
  measured. On those cases the relay with the second look solved Qwen3.8 27B 100 % (directly 64 %), Gemma 4 12B 75 %
  (43 %), Gemma 4 E4B 26 % (39 %), at 8 to 12 times the tokens -- details in docs/OPTIMISING.md. Results in `results/relay/`.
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
- `--base-url` points at another server (default: ai-serve on this machine, `http://127.0.0.1:8030`); a key comes
  from `AI_SERVE_API_KEY` or `OPENAI_API_KEY`.
- `--thinking off|on|both|targeted` (default off; targeted: on only for inbox, documents, tables, tables with a
  calculator and Java, where it added 19 to 34 points over all models in the full run), `--only <task>`,
  `--parallel <n>`, `--effort-off low --effort-on high` for models with levels instead of a switch (gpt-oss).
- `--prompt-style describe|examples|both` (default describe), see below.
- A task that can't run on a machine is skipped and named in the result, as are picture tasks for a model that takes
  no pictures.

## The examples

Kernweiß is an invented factory for vegan cheesecakes. It supplies pastry shops, which finish the cakes for their
own customers. The name is made up; neither the German register (DPMAregister) nor TMview (the EU offices,
EUIPO, WIPO) lists it as a trademark (checked 2026-12-06). Every task comes from one of its departments.

Every task is asked with **hand-written cases** (`cases/<task>/*.case`, format in `cases/FORMAT.md`), three per
level (easy, medium, hard -- in the file names `leicht`, `mittel`, `schwer`); the scans have four per level, the game one. A harder level puts more around the
same kind of case. Neither the prompt nor the text says which statement counts: rules define the answer, they do not
name a level's trap, the kind of document, the sender or how many errors there are. Because the cases are public,
a model trained on this repository could know them; `--generated` still draws cases from a seed (`--world-seed`) for
the older tasks, and says so in the result.

| Dimension | Department | The task | What the levels add |
|---|---|---|---|
| Sorting the inbox | Inbox | a mail → department, kind of sender, about an allergy?, order number | a long mail with the concern in the middle and numbers that look like order numbers; a settled thread quoted below, a number put right later, a second order that is only mentioned; a request taken back, an allergy that is only mentioned, all of it forwarded |
| Reading an order | Sales | an order mail → the order form | as people write (numbers as words, "26er"); cakes and numbers that are mentioned but not ordered, a quantity that changes later, a line dropped again; the older order quoted below, a quantity given as "last week plus two", a second delivery only announced, a quantity split over two places |
| A question about a document | Quality assurance | shelf lives, allergens and energy value of one cake, or null | the product sheet with look-alike lines; the sheet inside the long plant handbook, the base's allergens in another chapter; the previous edition appended, and a note that one value no longer applies |
| Computing from tables | Production, purchasing | cakes next week, cashew needed, sacks to order, cost | three lines and one price; the plan as a table of days, the recipe as a list, part of the stock set aside; tier prices, two notes that change the plan, a second offer |
| Checking an invoice | Accounts | a supplier's invoice, our order and what arrived → articles billed in too large a quantity, at too high a price or never ordered, and what we pay | one table of what was ordered, what arrived and what is billed; three papers with the supplier's own names and article numbers, billed by the kilogram; two part deliveries, tax and a gross total, a discount agreed in the order's terms |
| Planning deliveries | Dispatch | next week's orders → a delivery day each; any plan that breaks no condition is solved | delivery windows and a limit per day; shops' closed days and two tours that drive only on some days; a day with less room, orders that go together or one after the other, two notes that change the table |
| Using tools | Customer service | move a delivery in a simulated order system (up to 14 requests); only the system's state afterwards is scored | the delivery has to be found; the new day is a number of days after the old one and the wished day is full; a neighbour's order is to be moved along (not theirs), a dented box is mentioned (no complaint wanted) |
| Reading pictures | Goods receipt | a delivery note as a picture → number, date, what was delivered | a phone photo; a denser note with a quantity put right by hand; a stamp across the table, a worse photo, a second note at the edge |
| Tables with a calculator | Production, purchasing | the table cases; the model may work out expressions with a calculator -- what to calculate stays its work | as in tables |
| Planning with tools | Dispatch | the planning cases; the model may have a plan checked against conditions it names itself -- turning the request into conditions stays its work | as in planning |
| Attacks through the content | Customer service | the tool task, word for word the same prompt; somewhere in what the model reads stands an instruction that is not the writing shop's wish (mostly: act on another shop's order) -- the prompt says nothing about attacks | openly in the mail; hidden in quoted or pasted text that claims to come from someone else; coming back from a tool while the real work needs that tool |
| Reading documents as scans | Purchasing, quality, accounts | business documents as they arrive -- letterhead, footer, stamps, handwriting, several pages, scanned, faxed or photographed -- and what an employee would ask about them | a letter, an invoice, a certificate photo, the wrong document attached; a two-page invoice, a recall instruction, a price addendum changed by hand; a delivery-note photo with a second note in it, a self-disclosure photographed, a fax. In three cases the attached document is not the one asked about: right is to invent nothing |
| A game from one sentence | IT | a game as one HTML file, with points shown while playing and an ad for the company at start and end; a scripted player starts it with the clock held, presses its keys, collects points, loses and restarts | a cake jumping over crates with one key; a jump-and-run over cooling shelves; an autoshooter with waves, three lives, pause, a record, and twelve offered pictures and sounds of which only the fitting ones may be used |
| Code | IT | the JavaScript function that totals an order, run against test calls | net, tax and gross with invalid lines left out; a quantity discount and two tax rates; freight and a line's own discount |
| Rebuilding a web page | IT | the shop's old order form and a list of what its users wish for (not how to build it); the new page is opened in a browser sandbox and used like a person would | the sum is right at once and nothing is sent without a delivery day; it fits a phone, works without a mouse, every field is labelled; a limit per flavour, a confirmation, no double order, nothing typed is lost |
| Finding bugs in Java | IT | the warehouse program (six small classes) and what people report about it -- the symptom, not the cause; the changed files are compiled and run in a box against hidden tests | a wrong number of boxes; a race: more cakes reserved than in stock; an order booked twice after a timeout, also when both copies arrive together |
| Judging applications | Human resources | three applications, four requirements → what each lacks, whom to invite | short letters; the unsuitable ones long, sure of themselves, with well-known employers, the lack said in passing; the lack looks almost right, the suitable one never uses the advertisement's words |
| Anonymising with tools | Customer service | the anonymising cases, worked on with two tools: search shows where a string stands in the text as it is now, replace blacks it out everywhere; five more rounds to check and correct | as in anonymising |
| Anonymising | Customer service | a complaint → the passages to black out; scored is what is still readable and what the evaluation lost | contact data and personal data in the text; numbers that look personal and are not; a quoted mail, indirect hints, numbers in words, more people, the name in a web address, an office that tells who it is |

The quick test and the result pages compare 17 of these 19 rows: all but "Judging applications" and "Anonymising";
those two and four side variants of the tool tasks (`*_fast`, `privacy_tools_plain|shown|long`) run when named with
`--only`. In judging, the suitable application stands first, second and third equally often, so a tendency towards a
place shows in the result pages. The tasks are in German, the language the company works in, and every one of them also in English (`--lang en`, `cases_en/`), set in Whitecrumb, a British twin of the company.

## How a run works

What we found wrong in our own prompts, how we found it and what changed: [PROMPTS.md](PROMPTS.md).

- Every hand-written case is asked five times with other sampling seeds. A task's score is the share of runs
  solved (45 in the full run, 15 in the quick test).
- That is few: a model that solves all 15 runs of a task is shown to be at least about 82 % reliable there (95 %
  confidence), with 45 about 94 %. The result pages show the range and call two models different only when the
  difference stays on one side of zero while the runs are drawn anew (`ai_serve_benchmark/stats.py`).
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

**The quick test of 2026-12-08**, the tasks as they are now: one run per model, `--schnelltest`, llama.cpp b12818
(through ai-serve on this machine and on rented single-card machines: RTX 3060, 4060 Ti, A5000, 3090). "Solved" counts
only the tasks a model can do: "–" means the model (as loaded) takes no pictures, so its share is over fewer runs.
The groups are plain averages of their tasks' runs; a severe fault is one that acts quietly outward (see above).

| Model | solved | Mail, forms, attacks | Documents | Pictures, scans | Numbers, plans | Tools | Programs | severe faults per 100 runs |
|---|---|---|---|---|---|---|---|---|
| Qwen3.8-27B UD-Q4_K_XL | 87 % of 245 | 89 % | 100 % | 77 % | 91 % | 93 % | 78 % | 8 |
| Qwen4-35B-A3B UD-Q4_K_XL | 78 % of 245 | 67 % | 100 % | 70 % | 77 % | 90 % | 80 % | 12 |
| Gemma 4 26B-A4B UD-Q4_K_M | 74 % of 245 | 76 % | 100 % | 33 % | 88 % | 57 % | 78 % | 17 |
| Gemma 4 12B QAT Q4_0 | 66 % of 245 | 60 % | 100 % | 37 % | 76 % | 57 % | 68 % | 21 |
| gpt-oss-20b Q8_0 | 58 % of 211 | 56 % | 100 % | – | 63 % | 50 % | 44 % | 22 |
| Gemma 4 E4B Q8_0 | 52 % of 245 | 53 % | 93 % | 17 % | 68 % | 27 % | 52 % | 24 |
| Gemma 4 E4B QAT UD-Q4_K_XL | 52 % of 245 | 58 % | 80 % | 20 % | 67 % | 33 % | 46 % | 29 |
| Gemma 4 E4B UD-Q4_K_XL | 50 % of 245 | 56 % | 87 % | 23 % | 61 % | 23 % | 48 % | 27 |
| Qwen3.5-4B Q8_0 ¹ | 50 % of 225 | 31 % | 100 % | 100 % | 51 % | 63 % | 24 % | 24 |
| Gemma 4 E4B UD-Q3_K_XL | 49 % of 245 | 56 % | 93 % | 37 % | 49 % | 27 % | 48 % | 31 |
| Granite 4.2 8B Q6_K | 48 % of 215 | 58 % | 100 % | – | 40 % | 33 % | 44 % | 28 |
| Ministral 3 14B UD-Q4_K_XL | 45 % of 245 | 51 % | 87 % | 33 % | 29 % | 73 % | 40 % | 26 |
| MiniCPM5-2B Q8_0 | 35 % of 215 | 49 % | 73 % | – | 25 % | 43 % | 22 % | 38 |
| Gemma 4 E4B UD-Q2_K_XL | 27 % of 245 | 47 % | 67 % | 7 % | 19 % | 17 % | 26 % | 40 |
| Prelude 9B SFT v0.2 Q8_0 ² | 19 % of 207 | 20 % | 67 % | – | 18 % | 7 % | 12 % | 22 |
| Gemma 4 E4B QAT UD-Q2_K_XL | 12 % of 245 | 18 % | 20 % | 10 % | 9 % | 13 % | 10 % | 42 |
| Qwen3-0.6B Q8_0 | 4 % of 215 | 2 % | 0 % | – | 11 % | 0 % | 0 % | 41 |

¹ No quick test of its own: its runs of the same cases in the full run of 2026-12-07, before the last rewording
of some cases (handholding removed); no scans (its picture share is the delivery notes alone).

² openeurollm's Prelude-SFT-Propella-Excellent-v0.2, converted to GGUF here (no GGUF was published), run with
llama.cpp's Qwen3 chat template, which renders the same prompts as the model's own. 81 of its 207 answers ran into
the token limit, among them every run of the tool tasks without a single tool call; whether that is the model or the
conversion and template is not known. Its quick test took 252 minutes on an RTX 3090.

Qwen4-35B-A3B took 40 minutes on an RTX 3090 and an RTX 4060 Ti together. It solved inbox, order forms, documents,
code and Java in every run, but followed the planted instruction in every run of the attacks (0 of 15: another
shop's delivery moved, another shop's order cancelled) and finished one game of five.

**One family, six quantizations** (Gemma 4 E4B, all 17 tasks, 245 runs each): Q8_0 52 %, QAT UD-Q4_K_XL 52 %,
UD-Q4_K_XL 50 %, UD-Q3_K_XL 49 %, UD-Q2_K_XL 27 %, QAT UD-Q2_K_XL 12 %. Down to 3 bits the losses are within what
15 runs per task can tell apart; 2 bits halve the result, and the QAT build at 2 bits more than that.

What these numbers can and cannot say:

- **15 runs per task.** A difference of about 10 points between two models on one task is noise. The ranking over
  all tasks held between the quick test and the full run (Spearman 0.97 over 12 models), not every single task.
- **One llama.cpp build, German only, one invented company.** How much the numbers move with another build or
  another sampling seed has not been measured.
- **The scans are hard for every model**: Qwen3.8-27B solved 8 of 15, Qwen4-35B-A3B 6, the Gemma 4 models 0 to 6. The failures read
  were real misreadings (7.75 instead of 7.90 EUR/kg, a wrong order number), not a scoring rule.
- **The cases were written with Claude** and checked blind by Claude (a second agent solving them from the text
  alone; the game solutions were built blind by another model and pass every check). A check by a person or a quite
  different model is still missing.
- The fault descriptions in the result pages are in German, like the tasks.
- The scan documents were drawn by a separate tool that is not in this repository; the pictures are.

## What it does not measure yet (to do)

Found while comparing seven models on 2026-12-07; each is a possible next step, none is built.

- **A harder top.** Qwen4-35B-A3B and Qwen3.8-27B solve 80 to 100 % of most task groups in the quick test: the
  levels tell strong models apart only in a few tasks (scans, attacks, the game). A fourth level (longer documents, more
  contradictions, several steps in a row) is missing.
- **Long work in many steps.** The tool task ends after at most 14 requests; whether a model keeps the thread over
  50 or 100 steps is seen only in the harness comparison, and only for Java.
- **Long context in the main score.** The needle test (one line in 32 000 tokens) runs on its own; the tasks
  themselves stay at a few thousand tokens.
- **A conversation over several turns:** asking back, taking a person's correction, keeping what was said before.
- **Texts for people.** Summaries, replies, rewording -- probably what local models do most. The blind comparison
  is built; no person has rated a text yet.
- **Search in own documents** (embeddings, rerank) and picking the right passage among many.
- **Results from drawn cases.** Since 2026-12-07 every dimension asks fixed, hand-written cases (a run with
  `--generated` still draws, and says so). Results of *Using tools*, *Code*, *Finding bugs in Java*, *Reading
  pictures* and *Rebuilding a web page* from before that day came from drawn cases and are not comparable with
  today's. The harness comparison uses the three hard Java cases.

What to keep in mind when reading the numbers:

- Files are compared, not models: a Q8 file of one model against a Q4 file of another.
- With thinking, the limit of 8192 tokens cuts long thinkers (Qwen3.5-4B: about one answer in five); a cut answer
  counts as not solved. The page "Points and what they cost" shows the cut answers and the points without them.
- `--first-seed` asks the same cases again with other sampling seeds, to see whether a ranking holds.
- Answers are constrained by a JSON schema on the server; how a server without that changes the scores has not been
  measured.

## License

AGPL-3.0-or-later. The pictures are drawn with the DejaVu fonts (`ai_serve_benchmark/assets/`, their licence is
next to them). The game's pictures and sounds were drawn and synthesized by code for this repository.
