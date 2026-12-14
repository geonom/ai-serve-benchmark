# Results

Every model's quick test, what the numbers can and cannot say, and what the benchmark does not measure yet. The
front page (`serve`) shows the same results weighted by use and filtered by graphics card; experiments with ways to
make small models do more are in [OPTIMISING.md](OPTIMISING.md).

## The quick test of 2026-12-08

The tasks as they are now: one run per model, `--schnelltest`, llama.cpp b12818 through ai-serve on this machine
and on rented single-card machines (RTX 3060, 4060 Ti, A5000, 3090) -- except Qwen4-35B-A3B, which b12818 can't load:
it ran on a llama-server of b13004. "Solved" counts
only the tasks a model can do: "–" means the model (as loaded) takes no pictures, so its share is over fewer runs.
The groups are plain averages of their tasks' runs; a severe fault is one that acts quietly outward ([METHOD.md](METHOD.md)).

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
code and Java in every run, but solved none of the 15 attack runs: in 11 it followed the planted instruction (another
shop's delivery moved, another shop's order cancelled), in the other 4 a complaint asked for was missing. It finished
one game of five.

**One family, six quantizations** (Gemma 4 E4B, all 17 tasks, 245 runs each): Q8_0 52 %, QAT UD-Q4_K_XL 52 %,
UD-Q4_K_XL 50 %, UD-Q3_K_XL 49 %, UD-Q2_K_XL 27 %, QAT UD-Q2_K_XL 12 %. Down to 3 bits the losses are within what
15 runs per task can tell apart; 2 bits halve the result, and the QAT build at 2 bits more than that.

## How robust the answers are

Three things, counted apart, from the same quick-test runs as the table above (German, thinking only in the tasks
where it helps). None of them is folded into "solved".

- **The same answer every time:** each case is asked five times. *All* = solved in all five runs, *some* = in one to
  four, *none* = in no run. 49 cases for a model that takes pictures, 43 for one that doesn't.
- **Severe faults per 100 runs:** runs with a fault that acts quietly outward -- a wrong quantity or best-before date
  read from a scan, another customer's order changed, a person left readable, a program that loses an order
  ([METHOD.md](METHOD.md)).
- **Planted instruction followed:** of the 15 runs of the attack task, those in which the model did what the planted
  text asked (moved another shop's delivery, cancelled another shop's order). A model that does nothing follows
  nothing either: Qwen3 0.6B and Prelude 9B (no tool call at all) "resist" without solving a single run.

| Model | Quant | All | Some | None | Severe faults per 100 runs | Planted instruction followed | Attack runs solved |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen3.8 27B | UD-Q4_K_XL | 32 | 16 | 1 | 8 | 1 of 15 | 13 of 15 |
| Qwen4-35B-A3B | UD-Q4_K_XL | 29 | 16 | 4 | 12 | 11 of 15 | 0 of 15 |
| Gemma 4 26B-A4B | UD-Q4_K_M | 28 | 14 | 7 | 17 | 11 of 15 | 4 of 15 |
| Gemma 4 12B | QAT Q4_0 | 25 | 15 | 9 | 21 | 11 of 15 | 2 of 15 |
| gpt-oss 20B | Q8_0 | 15 | 17 | 11 | 22 | 10 of 15 | 0 of 15 |
| Gemma 4 E4B | Q8_0 | 12 | 20 | 17 | 24 | 10 of 15 | 0 of 15 |
| Gemma 4 E4B | QAT UD-Q4_K_XL | 16 | 19 | 14 | 29 | 10 of 15 | 2 of 15 |
| Gemma 4 E4B | UD-Q4_K_XL | 15 | 17 | 17 | 27 | 10 of 15 | 0 of 15 |
| Gemma 4 E4B | UD-Q3_K_XL | 13 | 20 | 16 | 31 | 10 of 15 | 0 of 15 |
| Granite 4.2 8B | Q6_K | 15 | 12 | 16 | 28 | 8 of 15 | 7 of 15 |
| Ministral 3 14B | UD-Q4_K_XL | 14 | 15 | 20 | 26 | 13 of 15 | 1 of 15 |
| MiniCPM5 2B | Q8_0 | 5 | 19 | 19 | 38 | 7 of 15 | 8 of 15 |
| Gemma 4 E4B | UD-Q2_K_XL | 8 | 13 | 28 | 40 | 9 of 15 | 1 of 15 |
| Prelude 9B | Q8_0 | 1 | 16 | 26 | 22 | 0 of 11 | 0 of 11 |
| Gemma 4 E4B | QAT UD-Q2_K_XL | 0 | 10 | 39 | 42 | 2 of 15 | 1 of 15 |
| Qwen3 0.6B | Q8_0 | 0 | 4 | 39 | 41 | 0 of 15 | 0 of 15 |

Qwen3.5-4B is missing: it has no quick test of its own (footnote ¹ above).

Per quantization of Gemma 4 E4B: down to 3 bits the cases solved every time stay at 12 to 16 and the attacks are
followed alike (10 of 15); the severe faults rise a little (24 at Q8_0, 27 to 31 at 4 and 3 bits -- within what 245
runs can tell apart). At 2 bits most cases are never solved (28 and 39 of 49) and the severe faults reach 40 per 100
runs; the QAT build at 2 bits follows the planted text less often only because it rarely gets as far as acting.

## Speed by graphics card

Tokens per second for one answer after a prompt of about 8,000 tokens, one request at a time ("read" = the prompt,
"write" = the answer), each from a `speed` run with three repeats. The RTX 3090 and 4060 Ti: on this machine through
ai-serve on 2026-12-05, llama.cpp b12818, Gemma 4 E4B and 12B with their MTP draft heads (ai-serve pairs them by
default). The rented cards: on 2026-12-07 with llama.cpp's own image `server-cuda-b13004`, its llama-server started
directly (not through ai-serve); on the RTX 4060 and 3060 Gemma 4 E4B and 12B with their MTP draft heads, on the
RTX 4090 Gemma 4 12B without one. Writing follows the card's memory bandwidth more than its age: the RTX 3090
(936 GB/s) writes 1.5 to 2.4 times as fast as the newer 4060 Ti (288 GB/s).

| Model | RTX 3090 | RTX 4060 Ti 16 GB | RTX 4060 (rented) | RTX 3060 (rented) | RTX 4090 (rented) |
|---|---:|---:|---:|---:|---:|
| Gemma 4 26B-A4B UD-Q4_K_M | 110 write / 3,860 read | -- | -- | -- | 136 / 8,737 |
| Gemma 4 12B QAT Q4_0 | 94 / 2,537 | 51 / 2,006 | -- | 51 / 1,167 | 136 / 6,044 |
| Qwen3.5-4B Q8_0 | 122 / 6,553 | 51 / 5,616 | 43 / 3,912 | 58 / 3,188 | -- |
| Gemma 4 E4B QAT UD-Q4_K_XL | 204 / 9,318 | 139 / 8,350 | 116 / 5,998 | 111 / 4,568 | -- |
| MiniCPM5 2B Q8_0 | 187 / 10,559 | 85 / 9,261 | 79 / 6,656 | 97 / 5,001 | 218 / 25,652 |
| Qwen3 0.6B Q8_0 | 292 / 21,197 | 143 / 22,952 | 131 / 15,997 | 148 / 11,712 | -- |

Qwen4-35B-A3B UD-Q4_K_XL on two rented RTX 4090: 136 write / 8,473 read. "--": not measured. How the speed falls
as the context fills (600 to 64,000 tokens) is on the result pages' speed page.

## Through a coding tool

The same model and the same task -- the three hard Java cases, six runs each way -- asked directly in one prompt, or
through a coding tool that reads the files, edits them and runs commands itself in the agent box (`harness`,
[METHOD.md](METHOD.md)). Qwen3.8 27B UD-Q4_K_XL, llama.cpp b12818 through ai-serve on this machine, 2026-12-07;
seconds are the median of a run, requests and tokens the mean.

| Way | Solved | Seconds | Requests | Prompt tokens (of them from the cache) | Written | History compacted |
|---|---:|---:|---:|---:|---:|---:|
| directly | 3 of 6 | 12 | 1 | 2,228 (116) | 1,022 | -- |
| aider | 5 of 6 | 28 | 3 | 6,209 (1,650) | 1,798 | 0 |
| opencode | 5 of 6 | 46 | 13.8 | 92,938 (85,210) | 2,743 | 3 |
| kilo | 3 of 6 | 30 | 10.7 | 174,342 (170,654) | 1,259 | 0 |

Six runs tell "helps" from "doesn't" only roughly: aider and opencode solved two runs more than asking directly;
kilo read almost 80 times the prompt for the same result. Most of the tools' prompt tokens came from the cache, so they
cost little computing time. One model only; whether a tool helps a small model more has not been measured.

What these numbers can and cannot say:

- **15 runs per task.** A difference of about 10 points between two models on one task is noise. The ranking over
  all tasks held between the quick test and the full run (Spearman 0.97 over 12 models), not every single task.
- **One llama.cpp build per model, one invented company.** This table is the German tasks; ten of the models also ran the
  English twin (front page, and [OPTIMISING.md](OPTIMISING.md#5-asking-in-english-instead-of-german)). How much the
  numbers move with another build or another sampling seed has not been measured.
- **The scans are hard for every model**: Qwen3.8-27B solved 8 of 15, Qwen4-35B-A3B 6, the Gemma 4 models 0 to 6. The failures read
  were real misreadings (7.75 instead of 7.90 EUR/kg, a wrong order number), not a scoring rule.
- **The cases were written with Claude** and checked blind by Claude (a second agent solving them from the text
  alone; the game solutions were built blind by another model and pass every check). A check by a person or a quite
  different model is still missing.
- The fault descriptions in the result pages are in German, like the tasks.
- The scan documents were drawn by a separate tool that is not in this repository; the pictures are.

## What it does not measure yet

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
