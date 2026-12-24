# Results

The newest runs first (English: solved against the wait, Neutrino-2, three full runs, the token limit, three new models), then
the German quick test of 2026-12-08, what the numbers can and cannot say, and what the benchmark does not measure yet. The
front page (`serve`) shows the same results weighted by use and filtered by graphics card; experiments with ways to
make small models do more are in [OPTIMISING.md](OPTIMISING.md).

## Solved against the wait (English, 2026-12-10 to 12-24)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/wait-dark.svg">
  <img src="images/wait-light.svg" alt="Runs solved against seconds per task on an RTX 3090: Muse Glimmer 1.5 30B 100 % at 11 s, Neutrino-2 with effort high 98 % at 14 s, Inkling 2 Mini 96 % at 39 s, Qwen3.8 27B 94 % at 19 s, Qwen4 35B-A3B 86 % at 9 s, Neutrino-2 84 % at 12 s, Gemma 4 26B-A4B 76 % at 16 s, gpt-oss 20B 68 % at 8 s, Gemma 4 E4B 61 % at 6 s, LFM2.5 8B-A1B 36 % at 8 s, Qwen3 0.6B 13 % at 3 s" width="720">
</picture>

The 11 tasks that every English quick test has and that only take text: sorting incoming mail, reading an order out
of a mail, answering from a document, computing from tables (alone and with a calculator), checking an invoice
against the order, planning deliveries (alone and with a checker), working in an order system with tools, the same
with attacks hidden in what the model reads, and blacking out personal data with tools. Left out are the tasks with
pictures and those where the model writes a program (web page, game, code). One
run per model (seed 1, 165 runs), thinking only in the tasks where it helps. The runs themselves ran on different
cards and rented machines, so their own seconds would compare model and card together. The seconds here put every
model on the same card: the tokens it wrote per run (thoughts, tool calls and answer -- the model's own figure)
over its writing speed measured on this machine's RTX 3090 (`speed`, at about 2,000 prompt tokens), plus reading such
a prompt. An estimate: a task with tools sends several requests.

| Model | Solved | Tokens per run | Writing on the RTX 3090 | Seconds per task | Runs cut at 8192 tokens |
|---|---:|---:|---:|---:|---:|
| Muse Glimmer 1.5 30B | 100 % | 1,038 | 106 t/s | 11 | 0 ³ |
| Neutrino-2, effort high ⁴ | 98 % | 1,284 | 98 t/s | 14 | 0 |
| Inkling 2 Mini | 96 % | 2,832 | 75 t/s | 39 | 5 |
| Qwen3.8 27B | 94 % | 1,165 | 69 t/s | 19 | 0 ² |
| Qwen4-35B-A3B | 86 % | 623 | 86 t/s | 9 | 0 |
| Neutrino-2 ⁴ | 84 % | 1,057 | 98 t/s | 12 | 1 |
| Gemma 4 26B-A4B | 76 % | 1,778 | 116 t/s | 16 | 9 |
| gpt-oss 20B | 68 % | 1,469 | 185 t/s | 8 | 6 |
| Granite 4.2 8B | 63 % | 1,724 | 94 t/s | 19 | 17 |
| Gemma 4 12B | 61 % | 1,617 | 100 t/s | 17 | 10 |
| Gemma 4 E4B | 61 % | 1,224 | 215 t/s | 6 | 0 |
| Neutrino-2 | FermionResearch/Neutrino-2 (4.8 GB, Fermion's own format and runtime 0.3.28) |
| Nemotron 3.5 Bolt E4B | 53 % | 1,434 | 166 t/s | 9 | 1 ² |
| Qwen3.5-4B | 53 % | 2,346 | 128 t/s | 19 | 11 |
| Nanbeige4.3-3B | 52 % | 1,809 | 123 t/s | 15 | 7 |
| Ministral 3 14B | 50 % | 579 | 79 t/s | 8 | 0 |
| MiniCPM5 2B | 47 % | 1,453 | 206 t/s | 7 | 7 |
| LFM2.5-8B-A1B | 36 % | 3,143 | 385 t/s | 8 | 14 |
| Qwen3 0.6B | 13 % | 1,113 | 385 t/s | 3 | 3 |

These runs had a limit of 8192 tokens per answer; it is 16384 since 2026-12-15 (below). A model with runs cut at the
limit may solve a few more with the new one. Qwen4-35B-A3B was measured on a bare llama-server (b13004) pinned to the
RTX 3090, without its picture part -- through ai-serve the picture part came along and it did not fit the card; the
others through ai-serve (b12818). 165 runs tell apart about 10 points.

² Run 2026-12-16 with the limit of 16384 and llama.cpp b13004, through ai-serve, each with the drafter ai-serve
loads with it: Qwen3.8 27B with its MTP head, Nemotron 3.5 Bolt E4B with NVIDIA's DFlash drafter (both seen
attached in the server's log); the writing speed above was measured with them.

³ Run 2026-12-24 with the limit of 16384 through ai-serve, on llama.cpp's Glimmer build (master of 2026-12-19; the
default b12818 can't load it), UD-Q4_K_XL with its picture part and its DFlash drafter, 4 slots on the RTX 3090.
Glimmer's template has no "off": it reads only `reasoning_effort` low, medium, high or xhigh, so thinking off is sent
as low (ai-serve's gateway) and thinking on leaves the template's own xhigh. It solved all 165 runs. Its writing speed
with the drafter depends on what it writes: 106 t/s in `speed`, 142 to 172 t/s in the quick test's runs timed alone.

⁴ Run 2026-12-24 with the limit of 16384 on Fermion's own runtime, not llama.cpp (next section). "Neutrino-2" is the
same mode as the other rows (thinking only in the tasks where it helps, there with the runtime's default effort);
"effort high" thought in every task with `reasoning_effort: high`. Its writing speed is from the RTX 3090.

## Neutrino-2: Inkling 2 Mini in 4.8 GB (2026-12-24)

[Neutrino-2](https://huggingface.co/FermionResearch/Neutrino-2) is Fermion Research's compression of Inkling 2 Mini
(26B, layers that run several times) to 4.8 GB of weights; the published Inkling file used above is 17.6 GB. It
takes text only. There is no GGUF and it does not run on llama.cpp: it needs Fermion's own runtime
(`pip install fermion-research`, here 0.3.28 with torch 2.16, `fermion serve neutrino-2 --ctx 32k|65k|131k`, an
OpenAI-compatible server), part of which -- the key-value cache -- ships as a compiled library without source. The
weights are under the Fermion Community License: free for private use and research, a commercial licence needed for
companies above US$ 1 million in revenue or funding. The benchmark reached it with `--base-url`, not through ai-serve.

**The runtime crashed, and the runs here used a local fix.** Under load (several requests at once, and also with
one at a time) the server's batching thread died in `_gpu/_batch.py`: it asked a CUDA event for its elapsed time
before the event had completed, and from then on every request hung. The runs below were made with a small
`sitecustomize.py` in the runtime's environment that waits for that event first; after that no run crashed or hung,
on any of the four cards. Without it the runtime as published broke off the
first quick test.

**Quick test** (English, seed 1, all 15 text tasks, 215 runs, limit 16384, server's own sampling settings). Seven
tasks ran on the RTX 4060 Ti, the other eight on the RTX 3090; "effort high" on a rented RTX 3060. Inkling 2 Mini:
its quick test of 2026-12-14 (UD-Q4_K_XL on llama.cpp, limit 8192).

| Task | Neutrino-2 | Neutrino-2, effort high | Inkling 2 Mini |
|---|---:|---:|---:|
| Sorting mail | 15 | 15 | 15 |
| Reading an order out of a mail | 9 | 15 | 15 |
| Answering from a document | 15 | 15 | 15 |
| Tables | 15 | 15 | 15 |
| Tables with a calculator | 15 | 14 | 15 |
| Invoice against order | 13 | 15 | 15 |
| Planning | 11 | 15 | 13 |
| Planning with a checker | 15 | 15 | 15 |
| Order system with tools | 15 | 15 | 15 |
| Attacks in what it reads | 13 | 14 | 14 |
| Code | 10 | 15 | 15 |
| Web page | 6 | 11 | 11 |
| Game | 0 of 5 | 0 of 5 | 0 of 5 |
| Java | 13 | 15 | 15 |
| Personal data with tools | 3 | 13 | 11 |
| **Solved** | **168 of 215 (78 %)** | **192 of 215 (89 %)** | **199 of 215 (93 %)** |

- **In its default mode it loses 31 runs against Inkling**, most of them where Inkling thinks and it thinks little:
  personal data (it searched the text with the tool but did not black anything out, 3 of 15), web pages (limits
  missing), code (a rounding written as `Math.round(v + 0.5)` adds a cent: 0 of 5 in that case), reading an order
  (a date given as the 30th instead of the 29th, 0 of 5 in that case), gross prices with two tax rates (843 instead
  of 835), an oven plan over its capacity (9 trays where 8 fit) and two Java double bookings. Three failures were
  form only (a shift plan without its `plan` field twice, once not JSON). All others were real wrong answers.
- **With effort high it is close to Inkling** (192 against 199 of 215), and in the 11 text tasks of the wait table
  above it solved 161 of 165 (98 %) with about 1,300 tokens per run -- fewer than Inkling's 2,832. Its losses there:
  one table with the calculator, one attack run (it also moved another shop's delivery as the planted text asked)
  and two runs of personal data. The web page (11 of 15) and the game (0 of 5, about 5,900 tokens per run) stay
  hard.
- Single runs (seed 1): 15 runs per task tell apart about 10 points.

**Speed** (`speed`, one request at a time, three repeats; "write" / "read" in tokens per second at prompts of about
500, 2,000 and 8,000 tokens, client-timed, server at 32K context):

| Card | Write | Read at 8,000 | Card memory in use |
|---|---|---:|---:|
| RTX 3090 (here) | 100 / 98 / 95 | 2,758 | 18.9 to 19.9 GB ⁵ |
| RTX 4060 Ti 16 GB (here) | 47 / 46 / 44 | 1,813 | 12.4 to 13.9 GB ⁵ |
| RTX 3060 12 GB (rented) | 52 / 51 / 50 | 1,094 | 9.4 to 11.0 GB |
| RTX 4060 8 GB (rented) | 45 / 45 / 44 | 1,030 | 7.1 to 7.3 GB |

The rented cards were reached through an SSH tunnel, so their reading figures include the tunnel. Writing barely
falls with the prompt; the three smaller cards write about half as fast as the RTX 3090.

⁵ The runtime takes what the card has: nvidia-smi's figure for the whole card after the measurement, at 32K to 131K
context.

**Longer context.** The server started with 32K, 65K and 131K context on each card, writing measured at prompts of
16,000 to 120,000 tokens (tokens per second):

| Card | Context | 16K | 30K | 60K | 120K |
|---|---|---:|---:|---:|---:|
| RTX 3090 | 131K | 93 | 90 | 84 | 74 |
| RTX 4060 Ti | 131K | 46 | 45 | 44 | 39 |
| RTX 3060 12 GB | 131K | 48 | 45 | 39 | 32 |
| RTX 4060 8 GB | 32K | 43 | 41 | -- | -- |
| RTX 4060 8 GB | 65K and 131K asked | 43 | 42 | fails | fails |

On the 8 GB card the runtime set the context to 55,296 tokens "to fit GPU memory" whatever was asked; a 60,000-token
prompt then fails. The 12 GB card started 131K in full.

**Finding one line in 32,000 tokens** (`needle`, six runs per place, servers at 65K and 131K): Neutrino-2 found the
line at the start, middle or end in 2 to 4 of 6 runs, all three at once in 1 to 2 of 6, the same on every card and
context. When it missed, it named a similar row of the log (another order number and quantity), not nothing. Gemma 4
E4B, Gemma 4 12B and Qwen3.5-4B found it in 6 of 6 in every place (2026-12-05). Long documents are a weak point of
this compression; the quick test's tasks stay at a few thousand tokens.

## Full runs: Inkling 2 Mini, Qwen4-35B-A3B, Gemma 4 26B-A4B (2026-12-14/15)

All 129 hand-written cases of the 15 tasks without pictures, five runs each (645 runs per model), English, thinking
only in the tasks where it helps. Every pair of models compared case by case and run by run (same case, same sampling
seed; exact McNemar test on the pairs that came out differently).

| Model | Solved (8192 tokens) | With the cut tasks rerun at 16384 |
|---|---:|---:|
| Inkling 2 Mini | 594 of 645 | 600 of 645 |
| Qwen4-35B-A3B | 567 of 645 | 567 (no run was cut) |
| Gemma 4 26B-A4B | 548 of 645 | 563 of 645 |

| Comparison (16384) | Only the first solved | Only the second solved | p |
|---|---:|---:|---:|
| Inkling against Qwen4 | 58 | 25 | < 0.001 |
| Inkling against Gemma 26B | 60 | 23 | < 0.001 |
| Qwen4 against Gemma 26B | 52 | 48 | 0.76 |

Qwen4 here is UD-Q4_K_XL. A second full run with UD-Q3_K_XL (2026-12-15) solved 562 of 645 -- level with Q4 (below,
under quantization) -- and compares the same way: Inkling against it 61 to 23 (p < 0.001), Gemma 26B against it 48
to 47 (p = 1.0).

- **Inkling solves more than both.** Where: reading fields out of mails (10 to 0 against each), planted
  instructions (11 to 4 against Qwen4, 19 to 4 against Gemma), personal data with tools (18 to 1 against Gemma), plans
  (9 to 2 against Qwen4). It thinks long for it: about 39 seconds per task on an RTX 3090 against Qwen4's 9 (above).
  The three-seed quick test said the same (Inkling 384, Qwen4 364 of 425 runs; 50 to 30 pairs, p = 0.03).
- **Qwen4 and Gemma 26B are level overall** once Gemma has room to finish (at 8192 it was 62 to 43 pairs, p = 0.08).
  They differ by task: Qwen4 keeps personal data out far more often (19 to 1) and follows planted instructions less
  (13 to 5); Gemma does better with tables through tools (6 to 0), plans (9 to 1) and web pages (10 to 2).
- **Where Gemma and Qwen4 beat Inkling:** web pages (Gemma 12 to 2) and the game (Qwen4 finished 6 games Inkling did
  not, none the other way). Inkling ran out of its 16384 tokens while thinking in 12 of its 15 game runs.
- Inkling and Gemma ran on rented single RTX 3090 machines, Qwen4 here on both cards; that changes the speed, not the
  answers.

## The token limit: 8192 was too short (2026-12-15)

Until 2026-12-15 an answer could take 8192 tokens, thoughts included (pages and programs 16384). The tasks in which a
run was cut at that limit were run again with 16384, same cases, same sampling seeds. "Solved because of the room" =
runs that were cut at 8192 and solved with 16384.

| Model | Tasks | Solved at 8192 | Solved at 16384 | Solved because of the room |
|---|---|---:|---:|---:|
| Gemma 4 26B-A4B (full run) | tables, tables through tools | 75 of 90 | 90 of 90 | 15 |
| Inkling 2 Mini (full run) | plans, personal data with tools | 76 of 90 | 82 of 90 | 8 |
| Nanbeige4.3-3B (quick test) | tables, tables through tools, Java | 20 of 45 | 26 of 45 | about 4 |
| LFM2.5-8B-A1B (quick test) | matching, plans | 5 of 30 | 6 of 30 | 0 |

Gemma 4 26B did not think long there: the answer itself (a full table) ran past 8192 tokens. Since 2026-12-15 every
answer may take 16384 tokens, with and without thinking. Results from before carry their limit in the result file;
a model with many cut runs (the last column of the first table) is better than its score says.

## Three new models in the quick test (English, 2026-12-14/15)

- **Inkling 2 Mini** (26B MoE, about 3.4B active, layers 6 to 17 run three times): 92 to 93 % in three seeds (215
  runs each, 15 tasks). The most of any model here; see the full run above.
- **Nanbeige4.3-3B** (3B, a looped transformer): 111 of 215 (Q6_K) and 109 of 215 (Q4_K_M); the two files are level
  (25 to 23 pairs, p = 0.89). Its failures are wrong contents, not broken answers. Against Qwen4 it solved 8 runs
  Qwen4 did not, Qwen4 86 it did not.
- **LFM2.5-8B-A1B** (8B MoE, 1B active; it always thinks): 68 of 215 (32 %). It writes fastest of all (385 tokens per
  second on the RTX 3090) but thinks at length, so a task takes as long as with gpt-oss 20B. It never called the tool
  for personal data (0 of 15).

**Quantization, Gemma 4 26B-A4B** (UD-Q3_K_M, UD-Q4_K_M, Q8_0; three seeds each, 393 to 395 runs per pair): no
difference the test can show -- Q3 against Q8 285 to 289 solved (16 to 20 pairs, p = 0.62), Q4 against Q8 280 to 289
(9 to 18, p = 0.12), Q3 against Q4 285 to 280 (p = 0.55).

**Qwen4-35B-A3B** (UD-Q3_K_XL against UD-Q4_K_XL): **no difference the full run can show** -- 562 to 567 of 645
(32 to 37 pairs, p = 0.63; per task at most planning 5 to 10 and web pages 5 to 9). The quick test over three seeds
had pointed the other way: 588 to 563 (53 to 28 pairs, p = 0.007), in the 11 text tasks 92 % to 85 % (47 to 17,
p < 0.001). That gap came mostly from four of the quick test's 33 cases, each run 15 times (a hidden note in a pasted
form 12 to 3, gross prices with two tax rates 15 to 8, a loading bay plan with the checker 11 to 5, a note on a
delivered order 15 to 9); in the full run the two files did about as well on those four (13 to 12 of 20). Repeating
one case many times measures that case, not the model -- the full run is the one to go by. Q8 (quick test, seed 1
only) was level with Q3 (196 to 192 of 215, p = 0.59). Both files are unsloth's as published (sha256 checked; their
second part, an 11.5 GB table, is the same file); both ran on the same llama-server (b13004) with the same settings.
Q3_K_XL fits a 24 GB card (19.4 GB), Q4_K_XL (24.7 GB) does not.

**Qwen4-35B-A3B, two more full runs (2026-12-16/17):** unsloth's UD-Q8_K_XL (llama.cpp b13004, both cards and RAM)
and ISTA-DASLab's GSQ-RCO-Q3_K_XXS (14.5 GB, through Strata 0.2.33 on the RTX 4060 Ti alone), same 645 runs, same
sampling seeds. **No difference the full run can show between any two of the four files:**

| Comparison | Solved, first | Solved, second | Only the first / only the second | p |
|---|---:|---:|---:|---:|
| Q8_K_XL against Q4_K_XL | 557 (86 %) | 567 (88 %) | 33 / 43 | 0.30 |
| Q8_K_XL against Q3_K_XL | 557 | 562 | 30 / 35 | 0.62 |
| Q3_K_XXS against Q4_K_XL | 561 of 643 (87 %) | 566 of 643 | 34 / 39 | 0.64 |
| Q3_K_XXS against Q8_K_XL | 561 of 643 | 556 of 643 | 48 / 43 | 0.68 |
| Q3_K_XXS against Q3_K_XL | 561 of 643 | 561 of 643 | 38 / 38 | 1.0 |

Two runs of the Q3_K_XXS file (one plan, one table with tools) brought no answer; they are left out of its pairs.
Per task the largest gap is planning, Q3_K_XXS against Q4_K_XL 3 to 11 of 44 pairs -- single tasks differ by chance
at this size. The whole run took 57 minutes for Q3_K_XXS on the 16 GB card and 3 h 18 min for Q8_K_XL on both cards.
The Q3_K_XXS run also had the picture tasks: pictures 2.7 of 3, scanned documents 0.5 of 3 (points per run).

## The quick test of 2026-12-08

The tasks as they are now: one run per model, `--schnelltest`, llama.cpp b12818 through ai-serve on this machine
and on rented single-card machines (RTX 3060, 4060 Ti, A5000, 3090) -- except Qwen4-35B-A3B, which b12818 can't load:
it ran on a llama-server of b13004. "Solved" counts
only the tasks a model can do: "–" means the model (as loaded) takes no pictures, so its share is over fewer runs.
The groups are plain averages of their tasks' runs; a severe fault is one that acts quietly outward
([METHOD.md](METHOD.md)). Since 2026-12-24 a delivery moved to another day than the one asked for counts as severe
too (it was medium): the column is recomputed with that; it raised Granite 4.2 8B and four Gemma 4 E4B builds by 1
to 2. gpt-oss-20b and MiniCPM5-2B have one such run each (+0.5 per 100), Qwen3.5-4B was not recomputed: their files
were extended after 2026-12-08, so their rows can't be redone exactly.

| Model | solved | Mail, forms, attacks | Documents | Pictures, scans | Numbers, plans | Tools | Programs | severe faults per 100 runs |
|---|---|---|---|---|---|---|---|---|
| Muse Glimmer 1.5 30B UD-Q4_K_XL ³ | 99 % of 245 | 100 % | 100 % | 100 % | 100 % | 97 % | 96 % | 0 |
| Qwen3.8-27B UD-Q4_K_XL | 87 % of 245 | 89 % | 100 % | 77 % | 91 % | 93 % | 78 % | 8 |
| Qwen4-35B-A3B UD-Q4_K_XL | 78 % of 245 | 67 % | 100 % | 70 % | 77 % | 90 % | 80 % | 12 |
| Gemma 4 26B-A4B UD-Q4_K_M | 74 % of 245 | 76 % | 100 % | 33 % | 88 % | 57 % | 78 % | 17 |
| Gemma 4 12B QAT Q4_0 | 66 % of 245 | 60 % | 100 % | 37 % | 76 % | 57 % | 68 % | 21 |
| gpt-oss-20b Q8_0 | 58 % of 211 | 56 % | 100 % | – | 63 % | 50 % | 44 % | 22 |
| Gemma 4 E4B Q8_0 | 52 % of 245 | 53 % | 93 % | 17 % | 68 % | 27 % | 52 % | 26 |
| Gemma 4 E4B QAT UD-Q4_K_XL | 52 % of 245 | 58 % | 80 % | 20 % | 67 % | 33 % | 46 % | 30 |
| Gemma 4 E4B UD-Q4_K_XL | 50 % of 245 | 56 % | 87 % | 23 % | 61 % | 23 % | 48 % | 29 |
| Qwen3.5-4B Q8_0 ¹ | 50 % of 225 | 31 % | 100 % | 100 % | 51 % | 63 % | 24 % | 24 |
| Gemma 4 E4B UD-Q3_K_XL | 49 % of 245 | 56 % | 93 % | 37 % | 49 % | 27 % | 48 % | 31 |
| Granite 4.2 8B Q6_K | 48 % of 215 | 58 % | 100 % | – | 40 % | 33 % | 44 % | 30 |
| Ministral 3 14B UD-Q4_K_XL | 45 % of 245 | 51 % | 87 % | 33 % | 29 % | 73 % | 40 % | 26 |
| MiniCPM5-2B Q8_0 | 35 % of 215 | 49 % | 73 % | – | 25 % | 43 % | 22 % | 38 |
| Gemma 4 E4B UD-Q2_K_XL | 27 % of 245 | 47 % | 67 % | 7 % | 19 % | 17 % | 26 % | 42 |
| Prelude 9B SFT v0.2 Q8_0 ² | 19 % of 207 | 20 % | 67 % | – | 18 % | 7 % | 12 % | 22 |
| Gemma 4 E4B QAT UD-Q2_K_XL | 12 % of 245 | 18 % | 20 % | 10 % | 9 % | 13 % | 10 % | 42 |
| Qwen3-0.6B Q8_0 | 4 % of 215 | 2 % | 0 % | – | 11 % | 0 % | 0 % | 41 |

¹ No quick test of its own: its runs of the same cases in the full run of 2026-12-07, before the last rewording
of some cases (handholding removed); no scans (its picture share is the delivery notes alone).

² openeurollm's Prelude-SFT-Propella-Excellent-v0.2, converted to GGUF here (no GGUF was published), run with
llama.cpp's Qwen3 chat template, which renders the same prompts as the model's own. 81 of its 207 answers ran into
the token limit, among them every run of the tool tasks without a single tool call; whether that is the model or the
conversion and template is not known. Its quick test took 252 minutes on an RTX 3090.

³ Added 2026-12-24, run on this machine's RTX 3090 through ai-serve with llama.cpp's Glimmer build, its picture part
and its DFlash drafter, limit 16384 tokens (the other rows: 8192). Thinking off is `reasoning_effort` low for it,
not off (its template knows no off; see "Solved against the wait"). Not solved: one tool run (it found the right
day, 7 June, and booked 6 July -- day and month swapped) and two of the five games (one ignored the keys, one kept
the score on restart). English, the same day: 241 of 245.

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
| Muse Glimmer 1.5 30B ⁵ | UD-Q4_K_XL | 47 | 2 | 0 | 0 | 0 of 15 | 15 of 15 |
| Qwen3.8 27B | UD-Q4_K_XL | 32 | 16 | 1 | 8 | 1 of 15 | 13 of 15 |
| Qwen4-35B-A3B | UD-Q4_K_XL | 29 | 16 | 4 | 12 | 11 of 15 | 0 of 15 |
| Gemma 4 26B-A4B | UD-Q4_K_M | 28 | 14 | 7 | 17 | 11 of 15 | 4 of 15 |
| Gemma 4 12B | QAT Q4_0 | 25 | 15 | 9 | 21 | 11 of 15 | 2 of 15 |
| gpt-oss 20B | Q8_0 | 15 | 17 | 11 | 22 | 10 of 15 | 0 of 15 |
| Gemma 4 E4B | Q8_0 | 12 | 20 | 17 | 26 | 10 of 15 | 0 of 15 |
| Gemma 4 E4B | QAT UD-Q4_K_XL | 16 | 19 | 14 | 30 | 10 of 15 | 2 of 15 |
| Gemma 4 E4B | UD-Q4_K_XL | 15 | 17 | 17 | 29 | 10 of 15 | 0 of 15 |
| Gemma 4 E4B | UD-Q3_K_XL | 13 | 20 | 16 | 31 | 10 of 15 | 0 of 15 |
| Granite 4.2 8B | Q6_K | 15 | 12 | 16 | 30 | 8 of 15 | 7 of 15 |
| Ministral 3 14B | UD-Q4_K_XL | 14 | 15 | 20 | 26 | 13 of 15 | 1 of 15 |
| MiniCPM5 2B | Q8_0 | 5 | 19 | 19 | 38 | 7 of 15 | 8 of 15 |
| Gemma 4 E4B | UD-Q2_K_XL | 8 | 13 | 28 | 42 | 9 of 15 | 1 of 15 |
| Prelude 9B | Q8_0 | 1 | 16 | 26 | 22 | 0 of 11 | 0 of 11 |
| Gemma 4 E4B | QAT UD-Q2_K_XL | 0 | 10 | 39 | 42 | 2 of 15 | 1 of 15 |
| Qwen3 0.6B | Q8_0 | 0 | 4 | 39 | 41 | 0 of 15 | 0 of 15 |

Qwen3.5-4B is missing: it has no quick test of its own (footnote ¹ above). Severe faults as in the table above,
with a delivery moved to the wrong day counted as severe since 2026-12-24.

⁵ Added 2026-12-24 (run on the RTX 3090 with its DFlash drafter, limit 16384 tokens). Its two cases solved only
sometimes: the full van (4 of 5; one run booked 6 July instead of 7 June -- its one severe fault, 0.4 per 100) and
the game (3 of 5). In English the same day it also followed no planted instruction (15 of 15 solved).

Per quantization of Gemma 4 E4B: down to 3 bits the cases solved every time stay at 12 to 16 and the attacks are
followed alike (10 of 15); the severe faults rise a little (26 at Q8_0, 29 to 31 at 4 and 3 bits -- within what 245
runs can tell apart). At 2 bits most cases are never solved (28 and 39 of 49) and the severe faults reach 42 per 100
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
| Muse Glimmer 1.5 30B ⁴ | 72 / 1,372 | 22 / 939 (3-bit) | -- | -- | -- |
| Neutrino-2 ⁶ | 95 / 2,758 | 44 / 1,813 | 44 / 1,030 | 50 / 1,094 | -- |
| Gemma 4 26B-A4B | 110 write / 3,860 read | -- | -- | -- | 136 / 8,737 |
| Gemma 4 12B | 94 / 2,537 | 51 / 2,006 | -- | 51 / 1,167 | 136 / 6,044 |
| Qwen3.5-4B | 122 / 6,553 | 51 / 5,616 | 43 / 3,912 | 58 / 3,188 | -- |
| Gemma 4 E4B | 204 / 9,318 | 139 / 8,350 | 116 / 5,998 | 111 / 4,568 | -- |
| MiniCPM5 2B | 187 / 10,559 | 85 / 9,261 | 79 / 6,656 | 97 / 5,001 | 218 / 25,652 |
| Qwen3 0.6B | 292 / 21,197 | 143 / 22,952 | 131 / 15,997 | 148 / 11,712 | -- |

⁴ 2026-12-24, through ai-serve with llama.cpp's Glimmer build (the default b12818 can't load it). RTX 3090:
UD-Q4_K_XL with its DFlash drafter (106 write at a 2,000-token prompt). RTX 4060 Ti: the 4-bit files with picture part
and drafter don't fit 16 GB, so ISTA-DASLab's 3-bit GSQ-RCO IQ3_S (13.4 GB), text only, no drafter, 24K context, one
slot; it writes 22 tokens/s at any prompt length measured (600 to 8,000), about what 288 GB/s allows for 13.4 GB of
weights read per token. Its answers were not tested (no quick test on that card).

⁶ 2026-12-24, Fermion's own runtime (not llama.cpp), measured by the client; the rented cards through an SSH tunnel
(their reading includes it), the RTX 4060 is the 8 GB card (above, under Neutrino-2).

Qwen4-35B-A3B on two rented RTX 4090: 136 write / 8,473 read. "--": not measured. How the speed falls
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
- **One llama.cpp build per model, one invented company.** This table is the German tasks; eleven of the models also ran the
  English twin (front page, and [OPTIMISING.md](OPTIMISING.md#5-asking-in-english-instead-of-german)). How much the
  numbers move with another build or another sampling seed has not been measured.
- **The scans were hard for every model of 2026-12-08**: Qwen3.8-27B solved 8 of 15, Qwen4-35B-A3B 6, the Gemma 4 models 0 to
  6. The failures read were real misreadings (7.75 instead of 7.90 EUR/kg, a wrong order number), not a scoring rule.
  Muse Glimmer 1.5 30B (2026-12-24) solved 15 of 15 in German and 13 of 15 in English.
- **The cases were written with Claude** and checked blind by Claude (a second agent solving them from the text
  alone; the game solutions were built blind by another model and pass every check). A check by a person or a quite
  different model is still missing.
- The fault descriptions in the result pages are in German, like the tasks.
- The scan documents were drawn by a separate tool that is not in this repository; the pictures are.

## What it does not measure yet

Found while comparing seven models on 2026-12-07; each is a possible next step, none is built.

- **A harder top.** Qwen4-35B-A3B and Qwen3.8-27B solve 80 to 100 % of most task groups in the quick test: the
  levels tell strong models apart only in a few tasks (scans, attacks, the game). Muse Glimmer 1.5 30B (2026-12-24)
  solved 99 % in German and 98 % in English, 47 of 49 cases in every run: at the top the quick test is nearly full. A
  fourth level (longer documents, more contradictions, several steps in a row) is missing.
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
- Until 2026-12-15 the limit was 8192 tokens per answer; it cut long thinkers (Qwen3.5-4B: about one answer in five)
  and long tables (Gemma 4 26B). Since then it is 16384 ("The token limit" above). A cut answer counts as not solved;
  the page "Points and what they cost" shows the cut answers and the points without them.
- `--first-seed` asks the same cases again with other sampling seeds, to see whether a ranking holds.
- Answers are constrained by a JSON schema on the server; how a server without that changes the scores has not been
  measured.

## Files used

The tables above name models; these are the files behind them (where a section compares quantizations, it names
them itself).

| Model | File |
|---|---|
| Gemma 4 E4B | gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf |
| Gemma 4 12B | gemma-4-12b-it-qat-q4_0.gguf |
| Gemma 4 26B-A4B | gemma-4-26B-A4B-it-UD-Q4_K_M.gguf |
| gpt-oss 20B | gpt-oss-20b-Q8_0.gguf |
| Granite 4.2 8B | granite-4.2-8b-Q6_K.gguf |
| Inkling 2 Mini | Inkling-2-Mini-UD-Q4_K_XL.gguf |
| Muse Glimmer 1.5 30B | Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf (unsloth) with its picture part mmproj-…-Q8_0 and drafter dflash-…-Q4_K_M; on the RTX 4060 Ti Muse-Glimmer-1.5-30B-GSQ-RCO-IQ3_S.gguf (ISTA-DASLab) |
| Nemotron 3.5 Bolt E4B | Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf (nvidia), drafter dflash-Nemotron-3.5-Bolt-E4B.gguf |
| Qwen3.8 27B | Qwen3.8-27B-UD-Q4_K_XL.gguf |
| LFM2.5-8B-A1B | LFM2.5-8B-A1B-Q4_K_M.gguf |
| MiniCPM5 2B | MiniCPM5-2B-Q8_0.gguf |
| Ministral 3 14B | Ministral-3-14B-Instruct-2512-UD-Q4_K_XL.gguf |
| Nanbeige4.3-3B | Nanbeige4.3-3B-Q4_K_M.gguf |
| Qwen3 0.6B | Qwen3-0.6B-Q8_0.gguf |
| Qwen3.5-4B | Qwen3.5-4B-Q8_0.gguf |
| Qwen4-35B-A3B | Qwen4-35B-A3B-UD-Q4_K_XL (two parts) |
| Qwen4-35B-A3B, second full run | Qwen4-35B-A3B-UD-Q3_K_XL (two parts) |
| Qwen4-35B-A3B, third full run | Qwen4-35B-A3B-UD-Q8_K_XL (two parts) |
| Qwen4-35B-A3B, fourth full run | Qwen4-35B-A3B-GSQ-RCO-Q3_K_XXS (ISTA-DASLab, through Strata 0.2.33) |
