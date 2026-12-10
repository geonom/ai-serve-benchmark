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
code and Java in every run, but followed the planted instruction in every run of the attacks (0 of 15: another
shop's delivery moved, another shop's order cancelled) and finished one game of five.

**One family, six quantizations** (Gemma 4 E4B, all 17 tasks, 245 runs each): Q8_0 52 %, QAT UD-Q4_K_XL 52 %,
UD-Q4_K_XL 50 %, UD-Q3_K_XL 49 %, UD-Q2_K_XL 27 %, QAT UD-Q2_K_XL 12 %. Down to 3 bits the losses are within what
15 runs per task can tell apart; 2 bits halve the result, and the QAT build at 2 bits more than that.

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
