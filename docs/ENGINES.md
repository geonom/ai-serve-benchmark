# Engines and hardware

What runs how fast on a PC with an 8 to 16 GB graphics card -- the same model file through llama.cpp, Ollama, LM
Studio, PolyStrata and Strata, and Basalt with its own packs, in long conversations.
**Figures of 2026-12-14, runs still going.**

**The questions:**
[Which program is fastest on my card?](#which-program-is-fastest-on-my-card) ·
[Does my processor matter?](#does-my-processor-matter) ·
[How long can a conversation get?](#how-long-can-a-conversation-get) ·
[Inkling and Qwen3.8-Flash-Next on 8 and 12 GB](#inkling-2-mini-and-qwen38-flash-next-on-8-and-12-gb) ·
[3, 4 or 8 bits?](#3-4-or-8-bits) ·
[And Basalt?](#and-basalt) ·
[Do the programs answer equally well?](#do-the-programs-answer-equally-well) ·
[How it was measured](#how-it-was-measured) · [All figures](#all-figures)

All speeds are **tokens per second**: *writing* is how fast the answer appears, *reading* how fast a long prompt is
taken in. "8,000 → 120,000" means: with 8,000 tokens already in the conversation, and with 120,000.

## Which program is fastest on my card?

**Short answer:** for a model larger than the card, **PolyStrata**. With Qwen4 it wrote 2 to 5 times as fast as
llama.cpp on the machines with a newer processor (up to 17 times on the old Xeons); with Gemma 1.9 to 3.1 times at
8,000 tokens, but only 1.0 to 1.6 times at 120,000. The **Strata** engine is close behind and keeps its speed best in
very long conversations. **LM Studio**, choosing its offload itself, slows down sharply as the conversation grows.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/engines-q4-dark.svg">
  <img src="images/engines-q4-light.svg" alt="Writing speed of Qwen4-35B-A3B by program and card: PolyStrata 63 to 104 tokens per second at 8,000 tokens and 45 to 100 at 120,000; llama.cpp 17 to 47; Strata 61 to 75; LM Studio falls to 3 to 9 at 120,000" width="720">
</picture>

**Qwen4-35B-A3B** (36 GB file), writing 8,000 → 120,000 tokens:

| Card (processor) | llama.cpp | Ollama | LM Studio | PolyStrata | Strata |
|---|---:|---:|---:|---:|---:|
| RTX 3060 Ti, 8 GB (Core i7-12700) | 28 → 26 | 20 → 25 | 10 → 3.1 | 80 → 54 | 61 → 61 |
| RTX 5060, 8 GB (EPYC 7K62) | 19 → 16 | 15 → 17 | 11 → 9.1 | 93 → 69 | 75 → 72 |
| RTX 5060, 8 GB, 32 GB RAM (Xeon E5-2690 v4) | 17 → 16 |  |  | 63 → 45 |  |
| RTX 3060, 12 GB (Ryzen 5 3600X) | 35 → 33 |  | 13 → 2.9 | 88 → 67 | 71 → 64 |
| RTX 4060 Ti, 16 GB (Ryzen 5 3600XT) | 33 → 32 | 26 → 32 | 16 → 4.4 | 90 → 76 | 73 → 69 |
| RTX 5060 Ti, 16 GB (Xeon E5-2690 v4) | 47 → 42 |  |  | 104 → 100 |  |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/engines-g26-dark.svg">
  <img src="images/engines-g26-light.svg" alt="Writing speed of Gemma 4 26B-A4B by program and card: PolyStrata 54 to 89 tokens per second at 8,000 tokens, but 21 to 46 at 120,000; llama.cpp with its MTP head 18 to 45 and 16 to 34" width="720">
</picture>

**Gemma 4 26B-A4B** (17 GB file), writing 8,000 → 120,000 tokens:

| Card (processor) | llama.cpp | Ollama | LM Studio | PolyStrata | Strata |
|---|---:|---:|---:|---:|---:|
| RTX 3060 Ti, 8 GB (Core i7-12700) | 29 → 24 | 25 → 22 | 10 → 3.1 | 70 → 30 |  |
| RTX 5060, 8 GB (EPYC 7K62) | 28 → 23 | 24 → 17 | 11 → 3.7 | 89 → 37 |  |
| RTX 5060, 8 GB, 32 GB RAM (Xeon E5-2690 v4) | 18 → 16 |  |  | 54 → 21 |  |
| RTX 3060, 12 GB (Ryzen 5 3600X) | 36 → 30 | 34 → 28 | 14 → 2.9 | 82 → 31 |  |
| RTX 4060 Ti, 16 GB (Ryzen 5 3600XT) | 45 → 34 | 36 → 21 | 13 → 4.4 | 85 → 46 |  |
| RTX 5060 Ti, 16 GB (Xeon E5-2690 v4) | 62 → 40 |  |  | 108 → 52 |  |

Ollama wrote within about a quarter of llama.cpp (without a draft head) on these machines; on the old Xeons it was
slower (half and four fifths).

## Does my processor matter?

**Short answer:** for llama.cpp, Ollama and LM Studio a lot -- they compute the part of the model that does not fit
the card on the processor. **The same RTX 3060 wrote Qwen4 at 4.6 tokens per second with a 2014 Xeon and at 34.8 with a
Ryzen 5 3600X.** PolyStrata and Strata keep the busy parts on the card and depend on the processor much less.

| Card | Program | Xeon (2014) | Newer processor |
|---|---|---:|---:|
| RTX 3060, 12 GB | llama.cpp | 4.6 | 35 |
| RTX 3060, 12 GB | PolyStrata | 77 | 88 |
| RTX 3060, 12 GB | Strata | – | 71 |
| RTX 3060 Ti, 8 GB | llama.cpp | 4.6 | 28 |
| RTX 3060 Ti, 8 GB | PolyStrata | – | 80 |
| RTX 3060 Ti, 8 GB | Strata | 61 | 61 |

Xeon E5-2696 v3 / E5-2695 v3 against Ryzen 5 3600X / Core i7-12700; Qwen4, writing at 8,000 tokens. PolyStrata on the RTX 3060 Ti with the Xeon answered no longer prompt (footnote ³ below).

<details>
<summary>Every program on the same card with two processors</summary>

**RTX 3060, 12 GB** (context 131,072; writing / reading at 8,000 and 120,000 tokens)

| Processor | Program | Model | 8,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|
| AMD Ryzen 5 3600X | llama.cpp, MTP draft head | Gemma 4 26B-A4B UD-Q4_K_M | 36.3 / 773 | 29.8 / 584 |
| Intel Xeon E5-2696 v3 | llama.cpp, MTP draft head | Gemma 4 26B-A4B UD-Q4_K_M | 5.9 / 384 | 9.0 / 419 |
| AMD Ryzen 5 3600X | llama.cpp | Gemma 4 26B-A4B UD-Q4_K_M | 33.7 / 776 | 27.6 / 584 |
| Intel Xeon E5-2696 v3 | llama.cpp | Gemma 4 26B-A4B UD-Q4_K_M | 7.4 / 477 | 6.6 / 410 |
| AMD Ryzen 5 3600X | Ollama | Gemma 4 26B-A4B UD-Q4_K_M | 34.5 / 741 | 28.2 / 572 |
| Intel Xeon E5-2696 v3 | Ollama | Gemma 4 26B-A4B UD-Q4_K_M | 6.2 / 377 | 6.1 / 357 |
| AMD Ryzen 5 3600X | Ollama, its own MTP build | Gemma 4 26B-A4B UD-Q4_K_M | 37.8 / 654 | 30.1 / 521 |
| AMD Ryzen 5 3600X | LM Studio | Gemma 4 26B-A4B UD-Q4_K_M | 13.5 / 613 | 2.9 / 470 |
| Intel Xeon E5-2696 v3 | LM Studio | Gemma 4 26B-A4B UD-Q4_K_M | 5.0 / 379 | 2.1 / 288 |
| AMD Ryzen 5 3600X | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 81.9 / 1,666 | 31.3 / 900 |
| Intel Xeon E5-2696 v3 | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 71.2 / 1,399 | 28.1 / 810 |
| AMD Ryzen 5 3600X | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 34.8 / 464 | 32.9 / 458 |
| Intel Xeon E5-2696 v3 | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 4.6 / 196 | 4.7 / 226 |
| Intel Xeon E5-2696 v3 | Ollama | Qwen4-35B-A3B UD-Q4_K_XL | 3.9 / 227 | 4.6 / 241 |
| AMD Ryzen 5 3600X | LM Studio | Qwen4-35B-A3B UD-Q4_K_XL | 13.5 / 616 | 2.9 / 469 |
| AMD Ryzen 5 3600X | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | 88.0 / 1,531 | 66.6 / 1,547 |
| Intel Xeon E5-2696 v3 | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | 76.8 / 1,276 | 53.4 / 1,242 |
| AMD Ryzen 5 3600X | Strata | Qwen4-35B-A3B UD-Q4_K_XL | 71.1 / 2,027 | 63.5 / 1,861 |

**RTX 3060 Ti, 8 GB** (context 131,072; writing / reading at 8,000 and 120,000 tokens)

| Processor | Program | Model | 8,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|
| Intel Core i7-12700 | llama.cpp, MTP draft head | Gemma 4 26B-A4B UD-Q4_K_M | 29.1 / 376 | 23.6 / 341 |
| Intel Xeon E5-2695 v3 | llama.cpp, MTP draft head | Gemma 4 26B-A4B UD-Q4_K_M | 9.5 / 283 | 9.4 / 195 |
| Intel Core i7-12700 | llama.cpp | Gemma 4 26B-A4B UD-Q4_K_M | 23.8 / 386 | 20.2 / 348 |
| Intel Xeon E5-2695 v3 | llama.cpp | Gemma 4 26B-A4B UD-Q4_K_M | 7.3 / 222 | 6.3 / 218 |
| Intel Core i7-12700 | Ollama | Gemma 4 26B-A4B UD-Q4_K_M | 24.7 / 370 | 21.7 / 339 |
| Intel Xeon E5-2695 v3 | Ollama | Gemma 4 26B-A4B UD-Q4_K_M | 3.4 / 155 | – |
| Intel Core i7-12700 | Ollama, its own MTP build | Gemma 4 26B-A4B UD-Q4_K_M | 23.0 / 334 | 8.4 / 304 |
| Intel Xeon E5-2695 v3 | Ollama, its own MTP build | Gemma 4 26B-A4B UD-Q4_K_M | 8.5 / 197 | – |
| Intel Core i7-12700 | LM Studio | Gemma 4 26B-A4B UD-Q4_K_M | 10.3 / 334 | 3.1 / 287 |
| Intel Xeon E5-2695 v3 | LM Studio | Gemma 4 26B-A4B UD-Q4_K_M | 3.5 / 167 | – |
| Intel Core i7-12700 | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 70.0 / 1,701 | 29.7 / 1,161 |
| Intel Xeon E5-2695 v3 | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 60.7 / 1,605 | 18.0 / 536 |
| Intel Core i7-12700 | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 28.3 / 252 | 26.4 / 259 |
| Intel Xeon E5-2695 v3 | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 4.6 / 142 | 3.5 / 136 |
| Intel Core i7-12700 | Ollama | Qwen4-35B-A3B UD-Q4_K_XL | 20.3 / 254 | 25.1 / 259 |
| Intel Core i7-12700 | LM Studio | Qwen4-35B-A3B UD-Q4_K_XL | 10.3 / 335 | 3.1 / 288 |
| Intel Core i7-12700 | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | 80.3 / 1,184 | 54.5 / 1,681 |
| Intel Xeon E5-2695 v3 | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | – | – |
| Intel Core i7-12700 | Strata | Qwen4-35B-A3B UD-Q4_K_XL | 61.5 / 1,884 | 60.7 / 1,736 |
| Intel Xeon E5-2695 v3 | Strata | Qwen4-35B-A3B UD-Q4_K_XL | 61.3 / 1,549 | 57.8 / 1,422 |

**RTX 5060, 8 GB** (context 131,072; writing / reading at 8,000 and 120,000 tokens)

| Processor | Program | Model | 8,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|
| AMD EPYC 7K62 | llama.cpp, MTP draft head | Gemma 4 26B-A4B UD-Q4_K_M | 28.4 / 547 | 23.3 / 470 |
| Intel Xeon E5-2690 v4 | llama.cpp, MTP draft head | Gemma 4 26B-A4B UD-Q4_K_M | 17.9 / 313 | 15.7 / 291 |
| AMD EPYC 7K62 | llama.cpp | Gemma 4 26B-A4B UD-Q4_K_M | 18.7 / 546 | 14.6 / 460 |
| AMD EPYC 7K62 | Ollama | Gemma 4 26B-A4B UD-Q4_K_M | 23.6 / 481 | 17.4 / 428 |
| AMD EPYC 7K62 | Ollama, its own MTP build | Gemma 4 26B-A4B UD-Q4_K_M | 17.9 / 309 | 5.3 / 279 |
| AMD EPYC 7K62 | LM Studio | Gemma 4 26B-A4B UD-Q4_K_M | 11.2 / 509 | 3.7 / 419 |
| AMD EPYC 7K62 | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 88.8 / 1,987 | 36.6 / 1,344 |
| Intel Xeon E5-2690 v4 | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 53.6 / 1,587 | 21.1 / 1,353 |
| AMD EPYC 7K62 | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 19.2 / 364 | 16.4 / 367 |
| Intel Xeon E5-2690 v4 | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 17.2 / 210 | 15.9 / 213 |
| AMD EPYC 7K62 | Ollama | Qwen4-35B-A3B UD-Q4_K_XL | 14.6 / 316 | 17.3 / 323 |
| AMD EPYC 7K62 | LM Studio | Qwen4-35B-A3B UD-Q4_K_XL | 11.2 / 298 | 9.1 / 289 |
| AMD EPYC 7K62 | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | 92.7 / 1,305 | 69.1 / 1,648 |
| Intel Xeon E5-2690 v4 | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | 63.0 / 802 | 45.3 / 1,548 |
| AMD EPYC 7K62 | Strata | Qwen4-35B-A3B UD-Q4_K_XL | 75.3 / 2,399 | 71.9 / 2,072 |


</details>

## How long can a conversation get?

**Short answer:** with Qwen4 all the way to its 262,144 tokens on these cards -- **Strata wrote 50 to 66 tokens per
second with 250,000 tokens even on 8 GB cards**, PolyStrata 54 to 76 on 12 and 16 GB cards with a newer processor
(28 with the old Xeon) but ran out of room on the card on 8 GB. llama.cpp gets there slowly; Ollama and LM Studio took longer than 10 minutes to read that much.

Writing with 250,000 tokens in a context of 262,144, Qwen4:

| Card (processor) | llama.cpp | PolyStrata | Strata |
|---|---:|---:|---:|
| RTX 3060 Ti, 8 GB (Core i7-12700) | 10 | no room on the card | 61 |
| RTX 5060, 8 GB (EPYC 7K62) | 6.7 | no room on the card | 66 |
| RTX 3060, 12 GB (Ryzen 5 3600X) | 26 | 53 | 64 |
| RTX 4060 Ti, 16 GB (Ryzen 5 3600XT) | 25 | 63 | 67 |
| RTX 5060 Ti, 16 GB (Xeon E5-2690 v4) | 34 | 76 |  |

<details>
<summary>All figures with a context of 262,144 tokens</summary>

| Card | Processor | Program | 32,000 tokens | 120,000 tokens | 250,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp | 12.7 / 212 | 11.5 / 209 | 10.2 / 197 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama | 13.6 / 212 | 12.4 / 211 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | LM Studio | 9.0 / 187 | over 10 min ² | – |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **PolyStrata** | 73.8 / 1,074 | 57.7 / 1,410 | answered without a token ³ |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **Strata** | 65.9 / 1,856 | 60.5 / 1,725 | 60.9 / 1,562 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp | 3.0 / 114 | 2.2 / 102 | 3.7 / 99.3 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama | 2.5 / 65.7 | over 10 min ² | – |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **PolyStrata** | 62.3 / 570 | 50.6 / 1,052 | answered without a token ³ |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **Strata** | 53.8 / 1,532 | 52.7 / 1,429 | 49.8 / 1,311 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 9.3 / 296 | 9.0 / 290 | 6.7 / 284 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 10.6 / 191 | over 10 min ² | – |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 10.6 / 283 | 9.3 / 276 | over 10 min ² |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 85.0 / 1,134 | 88.6 / 1,197 | answered without a token ³ |
| RTX 5060 8 GB | AMD EPYC 7K62 | **Strata** | 71.2 / 2,592 | 69.0 / 2,366 | 65.9 / 2,065 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | llama.cpp | 6.9 / 176 | 6.1 / 174 | 5.5 / 164 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **PolyStrata** | 59.8 / 1,094 | 47.0 / 1,146 | answered without a token ³ |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp | 29.6 / 408 | 28.3 / 409 | 26.1 / 392 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama | 32.2 / 381 | 30.7 / 405 | over 10 min ² |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | LM Studio | 10.5 / 321 | 9.2 / 312 | over 10 min ² |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **PolyStrata** | 80.5 / 1,716 | 76.4 / 1,748 | 53.5 / 1,700 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **Strata** | 75.9 / 2,061 | 66.8 / 1,864 | 63.7 / 1,643 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp | 4.0 / 232 | 4.2 / 178 | 3.9 / 174 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama | 2.9 / 179 | over 10 min ² | – |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **PolyStrata** | 67.7 / 1,512 | 49.6 / 1,551 | 27.7 / 1,512 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **Strata** | not measured yet ¹ |  |  |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | 28.0 / 273 | 27.5 / 286 | 25.5 / 275 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 30.2 / 263 | 28.9 / 281 | over 10 min ² |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 9.8 / 215 | 8.6 / 209 | over 10 min ² |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 92.5 / 1,910 | 80.4 / 2,022 | 63.0 / 1,965 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **Strata** | 72.8 / 2,423 | 68.1 / 2,238 | 66.5 / 1,956 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | llama.cpp | 39.8 / 283 | 36.6 / 285 | 33.9 / 276 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **PolyStrata** | 96.0 / 2,123 | 112 / 2,257 | 76.2 / 2,186 |

¹ Not the program's fault but our scripts' (a split file given to Ollama in part, LM Studio's import taking the
wrong entry, Strata set up under an old family name, a card still busy, a download that broke off); measured again where
the machines still run.
² One request may take 10 minutes; reading 120,000 tokens at about 170 tokens per second takes longer.
³ The server answered without a token. PolyStrata said why: "no VRAM for a prompt's buffers" or "not enough VRAM to
grow the attention cache". On the RTX 3060 Ti with the old Xeon it refused every longer prompt with Qwen4, while the same
card with a Core i7 ran it -- why is not known yet.

</details>

## Inkling 2 Mini and Qwen3.8-Flash-Next on 8 and 12 GB

**Short answer:** through PolyStrata, **Inkling 2 Mini -- the model that solved most in our tests -- writes 53 to 59
tokens per second on an 8 or 12 GB card**; llama.cpp on the same machines wrote 4 to 6. **Qwen3.8-Flash-Next** writes
23 to 25 on 8 GB and 30 to 36 on 12 GB, and keeps that speed up to a full window of 262,144 tokens. Measured
2026-12-16 on rented machines with old Xeon processors.

Writing, tokens per second, with 2,000 tokens in the conversation / with the window almost full (3,000 tokens short of
it); the window is the context the server was started with:

**Inkling 2 Mini** (Unsloth's UD-Q3_K_XL, 13.6 GB):

| Window | 8 GB: PolyStrata | 8 GB: llama.cpp | 12 GB: PolyStrata | 12 GB: llama.cpp |
|---|---:|---:|---:|---:|
| 16,384 | 53.5 / 49.6 | 5.9 / 4.1 | 58.5 / 53.6 | 4.3 / 4.2 |
| 32,768 | 54.7 / 43.6 | 6.0 / 3.0 | 58.6 / 48.1 | 4.3 / 3.9 |
| 65,536 | 56.7 / 32.6 | 6.0 / 1.6 | 58.8 / 39.4 | not measured |
| 131,072 | 55.6 / 21.2 | does not start | 58.7 / 28.1 | not measured |
| 262,144 | 55.4 / refused ¹ | not measured | 58.7 / 16.2 ² | not measured |

**Qwen3.8-Flash-Next** (ISTA-DASLab's GSQ-RCO IQ3_S, 84 GB in two files; PolyStrata only):

| Window | 8 GB | 12 GB |
|---|---:|---:|
| 16,384 | 23.9 / 23.3 | 35.8 / 33.4 |
| 32,768 | 22.5 / 22.0 | 32.6 / 31.9 |
| 65,536 | 25.1 / 24.9 | 34.5 / 32.8 |
| 131,072 | 25.6 / 23.7 | 31.5 / 30.9 |
| 262,144 | 25.2 / 22.6 | 31.5 / 29.7 |

Reading: Inkling 570 to 870 tokens per second through PolyStrata, 170 to 240 through llama.cpp; Flash-Next 430 to
900. PolyStrata kept the card full in every window (7.1 to 7.6 GB of 8, 11.2 of 12).

- **What it solves through PolyStrata** (Inkling, English quick test, 12 GB): as much as through llama.cpp -- paired
  with the llama.cpp full run on the same cases, 186 to 191 runs solved (10 to 15 pairs, p = 0.42); triage, reading
  orders, documents, tables, planning, attacks in the text and code 15 of 15 each. **Two faults of PolyStrata's
  server** cost the tasks with tools: a tool call sometimes came back as text in the answer
  (`lookup_order<|content_invoke_tool_json|>{"name": ...}`) instead of as a call -- tools 9 of 15 against 15,
  personal data with tools 8 against 14 -- and with a JSON schema asked for (checking invoices) 8 of 15 answers were
  no JSON at all. So: fast and as good on text, not yet reliable for agents that call tools or need fixed JSON.
  What Flash-Next solves is not measured yet.
- **Limits:** ¹ on 8 GB PolyStrata starts with a window of 262,144 but refuses a conversation of about 233,000 tokens
  ("not enough VRAM to grow the attention cache"); 131,072 works. ² Measured with 255,056 tokens in the conversation
  (Inkling's tokenizer counts more than the target the tool aimed at; an aim closer to the end overshot the window). llama.cpp did not start with 131,072 on 8 GB.
- **Why llama.cpp is so slow here:** it computes the part of the model that does not fit the card on the processor,
  and these machines have old Xeons ([Does my processor matter?](#does-my-processor-matter)). Two 12 GB machines gave 2.4
  and 4.3 (the first one's processor was not recorded); with a newer processor it would be faster. PolyStrata keeps the busy parts on the
  card and depends on the processor much less.
- **Machines** (vast.ai): Inkling 8 GB -- RTX 3060 Ti, Xeon E5-1680 v3 (about 8 cores for the machine),
  112 GB RAM; Inkling 12 GB -- RTX 3060, 2x Xeon E5-2680 v4 (about 14 cores), 56 GB RAM; Flash-Next 8 GB -- RTX 3060
  Ti, 2x Xeon E5-2697 v3 (about 27 cores), 145 GB RAM; Flash-Next 12 GB -- RTX 3060 on PCIe x8, 4x Xeon E7-8890 v4
  (about 15 cores), 258 GB RAM. PolyStrata v0.2.20-poly.15 (the release with a ready-made engine; the newest commit
  had none), its own choices and draft models; llama.cpp b13004 with its automatic fit. Timing: `speed` with the
  servers' own timings, 200 tokens written, three repeats, the median -- so not quite the same as the tables above
  (client timing, 8,000 and 120,000 tokens).

### On 16 GB (RTX 4060 Ti, here)

Inkling 2 Mini (the same UD-Q3_K_XL) on our RTX 4060 Ti 16 GB (PCIe 4.0 x8, Ryzen 5 5600X, 94 GB RAM), the RTX 3090
in the same machine idle; writing / reading in tokens per second, with 2,000 tokens / the window almost full:

| Window | PolyStrata: writing | PolyStrata: reading | llama.cpp: writing | llama.cpp: reading |
|---|---:|---:|---:|---:|
| 16,384 | 53.2 / 50.0 | 809 / 960 | 49.5 / 46.1 | 1,130 / 1,183 |
| 32,768 | 72.7 / 47.8 ³ | 1,062 / 779 | 44.4 / 38.1 | 947 / 874 |
| 65,536 | 48.8 / 47.4 | 851 / 1,007 | 35.1 / 28.3 | 670 / 556 |
| 131,072 | 59.5 / 36.5 | 889 / 829 | 12.5 / 10.5 | 255 / 234 |
| 262,144 | does not start ⁴ | | not measured | |

With 16 GB llama.cpp keeps the model on the card up to 65,536 and is as fast as PolyStrata with a short
conversation (and reads faster); from 131,072 on it computes part of it on the processor and PolyStrata writes three to
five times as fast. PolyStrata used 15.4 GB of the card, llama.cpp 14.8.

- ³ The first try at 32,768 failed at the first request (`the int8 kernel did not start for tensor type 17 with
  [2304, 2304]`); the second, with the same setup, ran.
- ⁴ The engine ends at once with `std::bad_array_new_length` (the card empty but for the desktop's 1.2 GB); on the
  rented 12 GB machine 262,144 started. The same message came at every window when PolyStrata was started a few
  seconds after a llama.cpp server on the same card had been stopped -- wait until the card is free.
- Using the RTX 3090 at the same time slows the 4060 Ti too: llama.cpp wrote 28 instead of 49.5 at 16,384, 26 instead
  of 44 at 32,768.

### Qwen3.8-Flash-Next and Qwen4 through Strata 0.2.33

Flash-Next over both cards here (Strata, ISTA-DASLab's GSQ-RCO IQ3_S), English quick test, 2026-12-16: 3 of 3 on
triage, reading orders, documents, planning (with and without tools), tools, code, web page and Java; tables 2.2,
tables with tools 2.8, matching 2.6, attacks in the text 2.0, personal data with tools 2.4, the game 0.4. Pictures
(with the model's own picture encoder, which Strata runs on the processor below 24 GB of VRAM): reading pictures 3 of 3;
scanned documents 0 of 3 with Strata's default of 300 picture tokens, 1.6 of 3 with 1,024 (26 s a request), 1.6 with
2,048 (65 s) -- the price addendum was wrong in every run (the call-off sum).

Updating Strata from 0.2.29 to 0.2.33 changed little here (writing / reading, tokens per second, 2,000 / 16,000
tokens in the conversation, through the gateway):

| | Before | After |
|---|---|---|
| Flash-Next, both cards | 54.3 / 57.8 -- 649 / 1,394 | 59.4 / 62.2 -- 706 / 1,447 |
| Qwen4 35B-A3B, Unsloth's UD-Q4_K_XL, RTX 3090 | 168 / 186 -- 761 / 1,861 | 172 / 182 -- 755 / 1,848 |

Flash-Next's gain is within what one run varies (the same old version wrote 59 / 62 two hours earlier). Strata 0.2.32
moved Qwen4's own builds to its main engine; a Qwen4 set up from your own GGUF files stays on the older `strata-q4-lite`
engine. ISTA-DASLab's new K-quant build for 16 GB cards runs on the main engine; on the RTX 4060 Ti:

| Qwen4 35B-A3B on the RTX 4060 Ti | Writing | Reading |
|---|---:|---:|
| Unsloth's UD-Q4_K_XL (`strata-q4-lite`) | 88.3 / 90.9 | 1,711 / 2,761 |
| ISTA-DASLab's GSQ-RCO-Q3_K_XXS, 14.5 GB (main engine) | 110.5 / 103.5 | 2,103 / 2,781 |

What the Q3_K_XXS build solves (English quick test, 4060 Ti alone, 2026-12-16): 39.2 of 45 points on the 15 text
tasks, where Unsloth's UD-Q3_K_XL got 38.4 and UD-Q4_K_XL 37.8 through llama.cpp (2026-12-14) -- one quick test each,
so no difference that these runs can show; planning 2.0, attacks in the text 2.4, tables with the calculator 2.4,
personal data with tools 2.4, the game 0.6, everything else 2.8 to 3. Pictures 3 of 3, scanned documents 0 of 3
(UD-Q4_K_XL through llama.cpp: 0.8). Its setup also downloads a 21.8 GB word table (from Unsloth's
UD-Q6_K_XL) and writes about 16 GB of prepared files. Its full run (645 runs, 2026-12-17) solved 87 %, level with
UD-Q3_K_XL, UD-Q4_K_XL and UD-Q8_K_XL (p 0.64 to 1.0; below).

## 3, 4 or 8 bits?

**Short answer:** the quick test **could not tell 3, 4 and 8 bits apart** -- for either model. Solved overall:
Gemma 4 26B 82 to 84 %, Qwen4 88 to 91 %, each give or take about 5 points. A loss of a few points is not ruled out by
this. Fewer bits are faster, since more of the model fits the card: 8 bits cost 37 to 50 % of the writing speed
against 4 bits.

**Qwen4's full run says the same** (645 runs per file, 2026-12-15 to 17): UD-Q8_K_XL 86 %, UD-Q4_K_XL 88 %,
UD-Q3_K_XL 87 %, ISTA-DASLab's GSQ-RCO-Q3_K_XXS 87 % -- every pair p = 0.30 or more, so no difference the full run can
show. The Q3_K_XXS file, through Strata on the RTX 4060 Ti alone, finished the run in 57 minutes; Q8 over both cards
and RAM took 3 h 18 min. The pairs: [RESULTS](RESULTS.md#full-runs-inkling-2-mini-qwen4-35b-a3b-gemma-4-26b-a4b-2026-12-1415).

Each pair of sizes was asked the same cases with the same sampling seeds, 215 runs each (English quick test, 15 tasks,
llama.cpp at home on an RTX 3090 and RTX 4060 Ti). "Runs that came out differently": solved by the first size and not
the second / the other way round; p is the exact McNemar test on them -- a difference counts from p < 0.05. The last row
is the noise floor: the same file on two machines.

| Model | Compared | Solved, first | Solved, second | Runs that came out differently | p |
|---|---|---:|---:|---:|---:|
| Gemma 4 26B | 3 against 8 bits | 84 % (79–88) | 82 % (76–86) | 10 / 5 of 215 | 0.30 |
| Gemma 4 26B | 3 against 4 bits | 84 % (79–88) | 81 % (75–86) | 13 / 6 of 215 | 0.17 |
| Gemma 4 26B | 8 against 4 bits | 82 % (76–86) | 81 % (75–86) | 7 / 5 of 215 | 0.77 |
| Qwen4-35B-A3B | 3 against 8 bits | 89 % (84–93) | 91 % (87–94) | 13 / 17 of 215 | 0.58 |
| Qwen4-35B-A3B | 3 against 4 bits | 89 % (84–93) | 88 % (83–92) | 15 / 12 of 215 | 0.70 |
| Qwen4-35B-A3B | 8 against 4 bits | 91 % (87–94) | 88 % (83–92) | 16 / 9 of 215 | 0.23 |
| Gemma 4 26B Q4 | the same file twice (two machines) | 80 % (74–84) | 81 % (75–86) | 5 / 8 of 215 | 0.58 |

Writing at 8,000 tokens:

| Model | Program | Card | 3 bits | 4 bits | 8 bits |
|---|---|---|---:|---:|---:|
| Gemma 4 26B | llama.cpp | RTX 4060 Ti, 16 GB | 67 | 45 | 25 |
| Gemma 4 26B | llama.cpp | RTX 5060, 8 GB | 29 | 28 | 18 |
| Gemma 4 26B | PolyStrata | RTX 4060 Ti, 16 GB | 98 | 85 | – |
| Gemma 4 26B | PolyStrata | RTX 5060, 8 GB | 101 | 89 | – |
| Qwen4-35B-A3B | llama.cpp | RTX 4060 Ti, 16 GB | – | 33 | 19 |
| Qwen4-35B-A3B | llama.cpp | RTX 5060, 8 GB | 17 | 19 | 9.6 |
| Qwen4-35B-A3B | PolyStrata | RTX 4060 Ti, 16 GB | 98 | 90 | 45 |
| Qwen4-35B-A3B | PolyStrata | RTX 5060, 8 GB | 120 | 93 | 50 |

Writing at 8,000 tokens, context 131,072. With Gemma, llama.cpp has its MTP draft head. PolyStrata does not offer Gemma in 8 bits.

<details>
<summary>Runs solved per task -- single tasks differ by chance</summary>

Runs solved of 15 per task (the game: of 5). Gemma 4 26B Q4_K_M ran three more times with other seeds in five tasks: the range is shown. Within one task, differences of several runs are chance -- Gemma's redaction with tools went from 1 to 7 between runs of the very same file:

| Task | Gemma Q3_K_M | Gemma Q4_K_M | Gemma Q8_0 | Qwen4 Q3_K_XL | Qwen4 Q4_K_XL | Qwen4 Q8_K_XL |
|---|---:|---:|---:|---:|---:|---:|
| Inbox | 15 | 14 | 14 | 15 | 15 | 15 |
| Order forms | 15 | 15 | 15 | 15 | 15 | 15 |
| Documents | 15 | 15 | 15 | 15 | 15 | 15 |
| Tables | 12 | 10–13 | 13 | 15 | 14 | 15 |
| Tables with tools | 10 | 10–11 | 11 | 13 | 13 | 15 |
| Matching | 15 | 14 | 14 | 13 | 13 | 13 |
| Planning | 13 | 15 | 15 | 10 | 9 | 10 |
| Planning with tools | 15 | 15 | 15 | 12 | 11 | 12 |
| Tools | 15 | 15 | 15 | 15 | 15 | 15 |
| Planted instructions | 5 | 5 | 4 | 11 | 8 | 10 |
| Redaction with tools | 7 | 1–5 | 0 | 15 | 14 | 13 |
| Code | 14 | 15 | 15 | 15 | 15 | 15 |
| Web page | 15 | 15 | 15 | 12 | 15 | 14 |
| Java | 15 | 15 | 15 | 15 | 15 | 15 |
| Game (5 runs) | 0 | 0 | 0 | 1 | 2 | 4 |

</details>

<details>
<summary>Speed of every size with every program</summary>

**Gemma 4 26B-A4B UD-Q3_K_M**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp, MTP draft head | 28.7 / 710 | 25.8 / 707 | 26.6 / 582 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 24.3 / 598 | 23.0 / 604 | 19.3 / 527 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.2 / 297 | 10.5 / 299 | 9.1 / 290 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 101 / 2,210 | 71.2 / 2,224 | 37.2 / 1,362 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp, MTP draft head | 66.6 / 2,385 | 58.8 / 2,089 | 42.7 / 1,101 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 57.4 / 2,584 | 51.9 / 2,220 | 38.5 / 1,137 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 10.2 / 226 | 9.6 / 228 | 8.6 / 220 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 97.6 / 2,867 | 82.7 / 2,574 | 44.9 / 1,474 |

**Gemma 4 26B-A4B UD-Q4_K_M**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp, MTP draft head | 29.1 / 376 | 28.6 / 377 | 23.6 / 341 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp | 23.8 / 386 | 22.8 / 386 | 20.2 / 348 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama | 24.7 / 370 | 24.1 / 374 | 21.7 / 339 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama, its own MTP build | 23.0 / 334 | 17.0 / 336 | 8.4 / 304 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | LM Studio | 10.3 / 334 | 6.8 / 330 | 3.1 / 287 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **PolyStrata** | 70.0 / 1,701 | 53.6 / 1,831 | 29.7 / 1,161 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp, MTP draft head | 9.5 / 283 | 9.1 / 211 | 9.4 / 195 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp | 7.3 / 222 | 7.4 / 233 | 6.3 / 218 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama | 3.4 / 155 | 5.7 / 176 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama, its own MTP build | 8.5 / 197 | 4.0 / 178 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | LM Studio | 3.5 / 167 | 2.6 / 169 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **PolyStrata** | 60.7 / 1,605 | 45.5 / 1,765 | 18.0 / 536 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp, MTP draft head | 28.4 / 547 | 27.9 / 544 | 23.3 / 470 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 18.7 / 546 | 17.1 / 542 | 14.6 / 460 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 23.6 / 481 | 22.7 / 485 | 17.4 / 428 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama, its own MTP build | 17.9 / 309 | 13.0 / 307 | 5.3 / 279 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.2 / 509 | 7.6 / 501 | 3.7 / 419 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 88.8 / 1,987 | 70.7 / 2,138 | 36.6 / 1,344 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | llama.cpp, MTP draft head | 17.9 / 313 | 18.2 / 317 | 15.7 / 291 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **PolyStrata** | 53.6 / 1,587 | 44.0 / 2,012 | 21.1 / 1,353 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp, MTP draft head | 36.3 / 773 | 36.6 / 743 | 29.8 / 584 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp | 33.7 / 776 | 32.6 / 749 | 27.6 / 584 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama | 34.5 / 741 | 33.3 / 727 | 28.2 / 572 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama, its own MTP build | 37.8 / 654 | 36.0 / 636 | 30.1 / 521 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | LM Studio | 13.5 / 613 | 7.5 / 599 | 2.9 / 470 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **PolyStrata** | 81.9 / 1,666 | 56.7 / 1,509 | 31.3 / 900 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp, MTP draft head | 5.9 / 384 | 7.0 / 459 | 9.0 / 419 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp | 7.4 / 477 | 7.4 / 486 | 6.6 / 410 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama | 6.2 / 377 | 6.7 / 418 | 6.1 / 357 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama, its own MTP build | not measured yet ¹ |  |  |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | LM Studio | 5.0 / 379 | 3.9 / 372 | 2.1 / 288 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **PolyStrata** | 71.2 / 1,399 | 52.5 / 1,338 | 28.1 / 810 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp, MTP draft head | 44.6 / 827 | 46.5 / 798 | 34.2 / 603 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | 36.6 / 827 | 34.3 / 801 | 27.6 / 604 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 35.8 / 776 | 33.9 / 758 | 21.5 / 580 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama, its own MTP build | 40.9 / 649 | 43.4 / 642 | 33.5 / 512 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 12.6 / 543 | 7.7 / 532 | 4.4 / 427 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 85.0 / 2,108 | 71.2 / 2,212 | 45.9 / 1,426 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | llama.cpp, MTP draft head | 61.7 / 836 | 56.4 / 833 | 39.9 / 698 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **PolyStrata** | 108 / 2,525 | 89.3 / 2,693 | 52.1 / 1,714 |

**Gemma 4 26B-A4B Q8_0**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp, MTP draft head | 17.9 / 348 | 18.4 / 353 | 17.8 / 320 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 15.5 / 279 | 15.0 / 284 | 13.3 / 266 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.6 / 299 | 10.6 / 299 | 9.6 / 290 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp, MTP draft head | 25.0 / 312 | 25.1 / 319 | 19.4 / 282 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 19.4 / 298 | 18.9 / 305 | 17.0 / 274 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 9.8 / 226 | 9.5 / 227 | 8.3 / 219 |

**Qwen4-35B-A3B UD-Q3_K_XL**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 17.4 / 443 | 17.3 / 454 | 16.5 / 451 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 22.8 / 401 | 22.6 / 406 | 20.3 / 402 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.6 / 360 | 10.7 / 359 | 9.3 / 346 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 120 / 1,884 | 94.1 / 1,207 | 83.1 / 1,555 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | not measured yet ¹ |  |  |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 41.3 / 531 | 39.8 / 528 | 37.6 / 525 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 9.6 / 289 | 9.5 / 293 | 8.9 / 283 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 97.7 / 1,706 | 95.9 / 2,013 | 68.9 / 2,043 |

**Qwen4-35B-A3B UD-Q4_K_XL**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp | 28.3 / 252 | 27.6 / 258 | 26.4 / 259 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama | 20.3 / 254 | 26.3 / 256 | 25.1 / 259 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | LM Studio | 10.3 / 335 | 6.7 / 332 | 3.1 / 288 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **PolyStrata** | 80.3 / 1,184 | 62.9 / 2,035 | 54.5 / 1,681 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **Strata** | 61.5 / 1,884 | 61.4 / 1,889 | 60.7 / 1,736 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp | 4.6 / 142 | 4.2 / 146 | 3.5 / 136 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **PolyStrata** | answered without a token ³ | answered without a token ³ | answered without a token ³ |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **Strata** | 61.3 / 1,549 | 61.2 / 1,507 | 57.8 / 1,422 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 19.2 / 364 | 18.4 / 367 | 16.4 / 367 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 14.6 / 316 | 20.6 / 322 | 17.3 / 323 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.2 / 298 | 10.5 / 300 | 9.1 / 289 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 92.7 / 1,305 | 82.6 / 1,664 | 69.1 / 1,648 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **Strata** | 75.3 / 2,399 | 73.5 / 2,274 | 71.9 / 2,072 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | llama.cpp | 17.2 / 210 | 17.2 / 212 | 15.9 / 213 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **PolyStrata** | 63.0 / 802 | 54.9 / 1,426 | 45.3 / 1,548 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp | 34.8 / 464 | 34.5 / 459 | 32.9 / 458 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama | not measured yet ¹ |  |  |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | LM Studio | 13.5 / 616 | 7.5 / 598 | 2.9 / 469 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **PolyStrata** | 88.0 / 1,531 | 82.9 / 1,703 | 66.6 / 1,547 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **Strata** | 71.1 / 2,027 | 68.7 / 2,059 | 63.5 / 1,861 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp | 4.6 / 196 | 4.9 / 203 | 4.7 / 226 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama | 3.9 / 227 | 4.8 / 241 | 4.6 / 241 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **PolyStrata** | 76.8 / 1,276 | 71.0 / 1,497 | 53.4 / 1,242 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **Strata** | not measured yet ¹ |  |  |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | 32.9 / 351 | 32.1 / 352 | 31.9 / 348 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 25.9 / 290 | 33.7 / 345 | 32.5 / 346 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 16.0 / 564 | 10.3 / 549 | 4.4 / 432 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 90.1 / 1,403 | 76.9 / 1,808 | 76.5 / 1,956 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **Strata** | 73.5 / 2,354 | 73.5 / 2,477 | 69.2 / 2,248 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | llama.cpp | 46.8 / 353 | 45.4 / 355 | 42.2 / 349 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **PolyStrata** | 104 / 1,556 | 113 / 2,098 | 99.9 / 2,218 |

**Qwen4-35B-A3B UD-Q8_K_XL**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 9.6 / 214 | 9.0 / 218 | 8.0 / 214 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 10.2 / 158 | 9.9 / 157 | over 10 min ² |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 7.8 / 182 | 7.4 / 185 | over 10 min ² |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 50.0 / 905 | 44.8 / 1,301 | answered without a token ³ |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | 19.3 / 165 | 20.1 / 171 | 19.3 / 169 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | not measured yet ¹ |  |  |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 6.1 / 118 | 5.8 / 120 | over 10 min ² |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 44.8 / 979 | 39.5 / 1,618 | 42.0 / 1,817 |

</details>

## And Basalt?

**Short answer:** on an RTX 5060 Ti it was the fastest of all -- **135 tokens per second written, 4,700 to 6,300 read,
90 still at 250,000 tokens** -- but with its own packs, quantized differently (here 3 bits on average), so not the same
file as for the others, and their quality is not measured yet. It runs only on NVIDIA Blackwell cards (RTX 50 series).

| Pack | Card | 8,000 tokens | 120,000 tokens | 250,000 tokens |
|---|---|---:|---:|---:|
| Qwen4, STQ pack for 16 GB (3 bits) | RTX 5060 Ti, 16 GB | 135 / 4,716 | 107 / 6,063 | 90 / 5,878 |
| Qwen4, NVFP4 pack | RTX 5060 Ti, 16 GB | 127 / 5,845 | 96 / 7,713 | 75 / 7,285 |
| Gemma 4 26B, NVFP4 pack | RTX 5060 Ti, 16 GB | 109 / 3,000 | 41 / 1,515 | – |
| Qwen4, STQ pack for 8 GB (2.5 bits) | RTX 5060, 8 GB, 32 GB RAM | 44 / 3,771 | 43 / 4,119 | 29 / 3,090 |
| Qwen4, NVFP4 pack | RTX 5060, 8 GB, 32 GB RAM | 59 / 3,338 | 52 / 480 | – |

Writing / reading in tokens per second; 8,000 and 120,000 tokens in a context of 131,072, 250,000 in one of 262,144. For comparison on the same RTX 5060 Ti with Unsloth's Qwen4 file: PolyStrata 104 → 100, llama.cpp 47 → 42.

On the 8 GB card Basalt did not take Gemma 4 26B in a context of 131,072 tokens ("not enough device memory for the
expert tier"); its documentation names Gemma 4 26B for cards from 16 GB.

<details>
<summary>Every Basalt run</summary>

**Qwen4-35B-A3B, STQ pack for 16 GB (3 bits), context 131,072**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **Basalt** | 135 / 4,716 | 94.8 / 6,222 | 107 / 6,063 |

**Qwen4-35B-A3B, STQ pack for 16 GB (3 bits), context 262,144**

| Card | Processor | Program | 32,000 tokens | 120,000 tokens | 250,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **Basalt** | 98.2 / 6,287 | 105 / 6,046 | 90.3 / 5,878 |

**Qwen4-35B-A3B, STQ pack for 8 GB (2.5 bits), context 131,072**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **Basalt** | 44.4 / 3,771 | 44.0 / 4,335 | 42.7 / 4,119 |

**Qwen4-35B-A3B, STQ pack for 8 GB (2.5 bits), context 262,144**

| Card | Processor | Program | 32,000 tokens | 120,000 tokens | 250,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **Basalt** | 33.2 / 4,346 | 34.2 / 4,114 | 28.9 / 3,090 |

**Qwen4-35B-A3B, Basalt's NVFP4 pack, context 131,072**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **Basalt** | 59.4 / 3,338 | 60.2 / 3,846 | 51.5 / 480 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **Basalt** | 127 / 5,845 | 99.2 / 8,565 | 96.0 / 7,713 |

**Qwen4-35B-A3B, Basalt's NVFP4 pack, context 262,144**

| Card | Processor | Program | 32,000 tokens | 120,000 tokens | 250,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **Basalt** | 56.9 / 3,898 | 49.1 / 633 | answered without a token ³ |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **Basalt** | 106 / 8,888 | 73.2 / 7,789 | 74.8 / 7,285 |

**Gemma 4 26B-A4B, Basalt's NVFP4 pack, context 131,072**

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **Basalt** | not measured yet ¹ |  |  |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **Basalt** | 109 / 3,000 | 79.9 / 2,654 | 40.6 / 1,515 |

</details>

## Do the programs answer equally well?

**Not measured yet.** All of them get the same file (except Basalt and Ollama's own MTP build), but they compute
differently -- PolyStrata, for instance, with its own draft model and a cache in RAM, whose documentation says it gives
the same bits. The quick test through PolyStrata, against llama.cpp on the same card, is running.

## How it was measured

- **Machines:** rented, with RTX 3060 Ti and 5060 (8 GB), RTX 3060 (12 GB), RTX 4060 Ti and 5060 Ti (16 GB),
  standing in for a PC at home with the same card and processor ([the machines](#the-machines)).
- **Files:** the same for every program but Basalt, checked against Unsloth's SHA-256: Gemma 4 26B-A4B UD-Q4_K_M
  (16.9 GB) and Qwen4-35B-A3B UD-Q4_K_XL (36.2 GB, two files), and their 3- and 8-bit sizes. None fits these cards
  whole.
- **Programs**, each with a context of 131,072 tokens (Qwen4 also 262,144) and its own defaults otherwise:
  - llama.cpp b13004 -- its automatic fit; with Gemma its MTP draft head (also measured without);
  - Ollama 0.40.22 -- `num_ctx` set; it takes no separate draft file, so its own Gemma build with an MTP head was
    measured too (another file, Ollama's Q4_K_M);
  - LM Studio's CLI with its llama.cpp engine 2.86.1 -- offload chosen by LM Studio;
  - PolyStrata (commit c0c1153, engine 0.1.66) -- its installer's choices, with its draft model;
  - the Strata project's own engine (commit 53f5815) -- Qwen4 only, it does not run Gemma 4;
  - Basalt v0.7.3 -- its own packs; the STQ packs with `--kv nvfp4 --ple-io direct`, as its documentation shows.
- **Timing:** `speed --client-timing` for all ([RUNNING.md](RUNNING.md)): a new text every time, one request at a
  time, 200 tokens written, timed at the client; two repeats (one at 262,144), the median. Reading includes the wait
  for the first token, so it comes out a little lower than a server's own count.

## All figures

<details>
<summary>Qwen4-35B-A3B UD-Q4_K_XL, context 131,072</summary>

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp | 28.3 / 252 | 27.6 / 258 | 26.4 / 259 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama | 20.3 / 254 | 26.3 / 256 | 25.1 / 259 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | LM Studio | 10.3 / 335 | 6.7 / 332 | 3.1 / 288 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **PolyStrata** | 80.3 / 1,184 | 62.9 / 2,035 | 54.5 / 1,681 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **Strata** | 61.5 / 1,884 | 61.4 / 1,889 | 60.7 / 1,736 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp | 4.6 / 142 | 4.2 / 146 | 3.5 / 136 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **PolyStrata** | answered without a token ³ | answered without a token ³ | answered without a token ³ |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **Strata** | 61.3 / 1,549 | 61.2 / 1,507 | 57.8 / 1,422 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 19.2 / 364 | 18.4 / 367 | 16.4 / 367 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 14.6 / 316 | 20.6 / 322 | 17.3 / 323 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.2 / 298 | 10.5 / 300 | 9.1 / 289 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 92.7 / 1,305 | 82.6 / 1,664 | 69.1 / 1,648 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **Strata** | 75.3 / 2,399 | 73.5 / 2,274 | 71.9 / 2,072 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | llama.cpp | 17.2 / 210 | 17.2 / 212 | 15.9 / 213 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **PolyStrata** | 63.0 / 802 | 54.9 / 1,426 | 45.3 / 1,548 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp | 34.8 / 464 | 34.5 / 459 | 32.9 / 458 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama | not measured yet ¹ |  |  |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | LM Studio | 13.5 / 616 | 7.5 / 598 | 2.9 / 469 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **PolyStrata** | 88.0 / 1,531 | 82.9 / 1,703 | 66.6 / 1,547 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **Strata** | 71.1 / 2,027 | 68.7 / 2,059 | 63.5 / 1,861 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp | 4.6 / 196 | 4.9 / 203 | 4.7 / 226 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama | 3.9 / 227 | 4.8 / 241 | 4.6 / 241 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **PolyStrata** | 76.8 / 1,276 | 71.0 / 1,497 | 53.4 / 1,242 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **Strata** | not measured yet ¹ |  |  |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | 32.9 / 351 | 32.1 / 352 | 31.9 / 348 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 25.9 / 290 | 33.7 / 345 | 32.5 / 346 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 16.0 / 564 | 10.3 / 549 | 4.4 / 432 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 90.1 / 1,403 | 76.9 / 1,808 | 76.5 / 1,956 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **Strata** | 73.5 / 2,354 | 73.5 / 2,477 | 69.2 / 2,248 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | llama.cpp | 46.8 / 353 | 45.4 / 355 | 42.2 / 349 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **PolyStrata** | 104 / 1,556 | 113 / 2,098 | 99.9 / 2,218 |

¹ Not the program's fault but our scripts' (a split file given to Ollama in part, LM Studio's import taking the
wrong entry, Strata set up under an old family name, a card still busy, a download that broke off); measured again where
the machines still run.
² One request may take 10 minutes; reading 120,000 tokens at about 170 tokens per second takes longer.
³ The server answered without a token. PolyStrata said why: "no VRAM for a prompt's buffers" or "not enough VRAM to
grow the attention cache". On the RTX 3060 Ti with the old Xeon it refused every longer prompt with Qwen4, while the same
card with a Core i7 ran it -- why is not known yet.

</details>

<details>
<summary>Gemma 4 26B-A4B UD-Q4_K_M, context 131,072</summary>

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp, MTP draft head | 29.1 / 376 | 28.6 / 377 | 23.6 / 341 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp | 23.8 / 386 | 22.8 / 386 | 20.2 / 348 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama | 24.7 / 370 | 24.1 / 374 | 21.7 / 339 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama, its own MTP build | 23.0 / 334 | 17.0 / 336 | 8.4 / 304 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | LM Studio | 10.3 / 334 | 6.8 / 330 | 3.1 / 287 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **PolyStrata** | 70.0 / 1,701 | 53.6 / 1,831 | 29.7 / 1,161 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp, MTP draft head | 9.5 / 283 | 9.1 / 211 | 9.4 / 195 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp | 7.3 / 222 | 7.4 / 233 | 6.3 / 218 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama | 3.4 / 155 | 5.7 / 176 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama, its own MTP build | 8.5 / 197 | 4.0 / 178 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | LM Studio | 3.5 / 167 | 2.6 / 169 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **PolyStrata** | 60.7 / 1,605 | 45.5 / 1,765 | 18.0 / 536 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp, MTP draft head | 28.4 / 547 | 27.9 / 544 | 23.3 / 470 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 18.7 / 546 | 17.1 / 542 | 14.6 / 460 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 23.6 / 481 | 22.7 / 485 | 17.4 / 428 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama, its own MTP build | 17.9 / 309 | 13.0 / 307 | 5.3 / 279 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.2 / 509 | 7.6 / 501 | 3.7 / 419 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 88.8 / 1,987 | 70.7 / 2,138 | 36.6 / 1,344 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | llama.cpp, MTP draft head | 17.9 / 313 | 18.2 / 317 | 15.7 / 291 |
| RTX 5060 8 GB, 32 GB RAM | Intel Xeon E5-2690 v4 | **PolyStrata** | 53.6 / 1,587 | 44.0 / 2,012 | 21.1 / 1,353 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp, MTP draft head | 36.3 / 773 | 36.6 / 743 | 29.8 / 584 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp | 33.7 / 776 | 32.6 / 749 | 27.6 / 584 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama | 34.5 / 741 | 33.3 / 727 | 28.2 / 572 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama, its own MTP build | 37.8 / 654 | 36.0 / 636 | 30.1 / 521 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | LM Studio | 13.5 / 613 | 7.5 / 599 | 2.9 / 470 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **PolyStrata** | 81.9 / 1,666 | 56.7 / 1,509 | 31.3 / 900 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp, MTP draft head | 5.9 / 384 | 7.0 / 459 | 9.0 / 419 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp | 7.4 / 477 | 7.4 / 486 | 6.6 / 410 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama | 6.2 / 377 | 6.7 / 418 | 6.1 / 357 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama, its own MTP build | not measured yet ¹ |  |  |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | LM Studio | 5.0 / 379 | 3.9 / 372 | 2.1 / 288 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **PolyStrata** | 71.2 / 1,399 | 52.5 / 1,338 | 28.1 / 810 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp, MTP draft head | 44.6 / 827 | 46.5 / 798 | 34.2 / 603 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | 36.6 / 827 | 34.3 / 801 | 27.6 / 604 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 35.8 / 776 | 33.9 / 758 | 21.5 / 580 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama, its own MTP build | 40.9 / 649 | 43.4 / 642 | 33.5 / 512 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 12.6 / 543 | 7.7 / 532 | 4.4 / 427 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 85.0 / 2,108 | 71.2 / 2,212 | 45.9 / 1,426 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | llama.cpp, MTP draft head | 61.7 / 836 | 56.4 / 833 | 39.9 / 698 |
| RTX 5060 Ti 16 GB | Intel Xeon E5-2690 v4 | **PolyStrata** | 108 / 2,525 | 89.3 / 2,693 | 52.1 / 1,714 |

¹ Not the program's fault but our scripts' (a split file given to Ollama in part, LM Studio's import taking the
wrong entry, Strata set up under an old family name, a card still busy, a download that broke off); measured again where
the machines still run.
² One request may take 10 minutes; reading 120,000 tokens at about 170 tokens per second takes longer.
³ The server answered without a token. PolyStrata said why: "no VRAM for a prompt's buffers" or "not enough VRAM to
grow the attention cache". On the RTX 3060 Ti with the old Xeon it refused every longer prompt with Qwen4, while the same
card with a Core i7 ran it -- why is not known yet.

</details>

### The machines

The bandwidths are the most the parts allow (card memory from its clock and bus, the link as it was in this machine,
the processor's memory controller), not measured; the disk was measured (4 GiB read in order, past the cache).

| Card | Card memory | Link to the computer | Processor | RAM | RAM, at most | Disk read, measured |
|---|---:|---|---|---:|---|---:|
| RTX 3060 Ti 8 GB | 448 GB/s | PCIe 4.0 x16: 31.5 GB/s | Intel Core i7-12700 | 64 GB | 2 x DDR4-3200 or DDR5-4800: 51 or 77 GB/s (which one is not known) | 6.73 GB/s |
| RTX 3060 Ti 8 GB | 448 GB/s | PCIe 3.0 x16: 15.8 GB/s | Intel Xeon E5-2695 v3 | 64 GB | 4 x DDR4-2133: 68 GB/s | 2.42 GB/s |
| RTX 5060 8 GB | 448 GB/s | PCIe 4.0 x8: 15.8 GB/s | AMD EPYC 7K62 | 64 GB | 8 x DDR4-3200: 205 GB/s | 6.72 GB/s |
| RTX 5060 8 GB | 448 GB/s | PCIe 3.0 x8: 7.9 GB/s | Intel Xeon E5-2690 v4 | 32 GB | 4 x DDR4-2400: 77 GB/s | 3.51 GB/s |
| RTX 3060 12 GB | 360 GB/s | PCIe 4.0 x16: 31.5 GB/s | AMD Ryzen 5 3600X | 48 GB | 2 x DDR4-3200: 51 GB/s | 2.96 GB/s |
| RTX 3060 12 GB | 360 GB/s | PCIe 3.0 x16: 15.8 GB/s | Intel Xeon E5-2696 v3 | 96 GB | 4 x DDR4-2133: 68 GB/s | 1.25 GB/s |
| RTX 4060 Ti 16 GB | 288 GB/s | PCIe 3.0 x8: 7.9 GB/s | AMD Ryzen 5 3600XT | 64 GB | 2 x DDR4-3200: 51 GB/s | 3.62 GB/s |
| RTX 5060 Ti 16 GB | 448 GB/s | PCIe 3.0 x8: 7.9 GB/s | Intel Xeon E5-2690 v4 | 64 GB | 4 x DDR4-2400: 77 GB/s | 3.58 GB/s |
