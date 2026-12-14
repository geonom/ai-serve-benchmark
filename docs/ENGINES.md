# Engines and hardware

What to expect from a PC with a small graphics card: the same model file, run by different programs, in a long
conversation. **First figures, 2026-12-14; runs are still going** (a 12 GB card of an older generation, Gemma and Qwen4
in 3 and 8 bits, Inkling 2 Mini, and whether the answers stay as good). Speed only so far -- the quality of the answers
per program has not been measured yet.

Each cell: **writing / reading** in tokens per second, with that many tokens already in the conversation.

## At a glance

Tokens per second **written**, with 8,000 → 120,000 tokens already in the conversation, context of 131,072 tokens. One
computer per card, the one with the newer processor (the older ones are in the full tables below). An empty cell: not
measured yet, or the program does not run that model (Strata does not run Gemma 4).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/engines-q4-dark.svg">
  <img src="images/engines-q4-light.svg" alt="Writing speed of Qwen4-35B-A3B by program and card: PolyStrata 80 to 93 tokens per second at 8,000 tokens and 54 to 76 at 120,000; llama.cpp 19 to 35; Strata 75 and 72 on the RTX 5060; LM Studio falls from 16 to 4.4 on the RTX 4060 Ti" width="720">
</picture>

**Qwen4-35B-A3B UD-Q4_K_XL**

| Card (processor) | llama.cpp | Ollama | LM Studio | PolyStrata | Strata |
|---|---:|---:|---:|---:|---:|
| RTX 3060 Ti, 8 GB (Core i7-12700) | 28 → 26 |  |  | 80 → 54 |  |
| RTX 5060, 8 GB (EPYC 7K62) | 19 → 16 | 15 → 17 | 11 → 9.1 | 93 → 69 | 75 → 72 |
| RTX 3060, 12 GB (Ryzen 5 3600X) | 35 → 33 |  |  | 88 → 67 |  |
| RTX 4060 Ti, 16 GB (Ryzen 5 3600XT) | 33 → 32 | 26 → 32 | 16 → 4.4 | 90 → 76 |  |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/engines-g26-dark.svg">
  <img src="images/engines-g26-light.svg" alt="Writing speed of Gemma 4 26B-A4B by program and card: PolyStrata 70 to 89 tokens per second at 8,000 tokens, but 30 to 46 at 120,000; llama.cpp with its MTP head 28 to 45 and 23 to 34" width="720">
</picture>

**Gemma 4 26B-A4B UD-Q4_K_M**

| Card (processor) | llama.cpp | Ollama | LM Studio | PolyStrata | Strata |
|---|---:|---:|---:|---:|---:|
| RTX 3060 Ti, 8 GB (Core i7-12700) | 29 → 24 | 25 → 22 |  | 70 → 30 |  |
| RTX 5060, 8 GB (EPYC 7K62) | 28 → 23 | 24 → 17 | 11 → 3.7 | 89 → 37 |  |
| RTX 3060, 12 GB (Ryzen 5 3600X) | 36 → 30 | 34 → 28 |  | 82 → 31 |  |
| RTX 4060 Ti, 16 GB (Ryzen 5 3600XT) | 45 → 34 | 36 → 21 | 13 → 4.4 | 85 → 46 |  |


## What it shows so far

- **PolyStrata** wrote Qwen4 at 77 to 93 tokens per second with 8,000 tokens in the conversation on every machine it ran
  on, with 8, 12 or 16 GB, and still at 53 to 77 with 120,000. llama.cpp wrote 4.6 to 35, depending on card and
  processor.
- **The processor** decides much of llama.cpp's speed: the same RTX 3060 wrote Qwen4 at 4.6 tokens per second with a
  2014 Xeon and at 34.8 with a Ryzen 5 3600X. PolyStrata on the same two machines: 76.8 and 88.0.
- **The Strata project's own engine** read Qwen4 fastest (2,000 to 2,600 tokens per second on the RTX 5060) and kept its
  writing speed over the whole context (75 at 8,000, 66 at 250,000 tokens).
- **Gemma 4 26B** gains less: PolyStrata wrote 61 to 89 tokens per second at 8,000 tokens, but 18 to 46 at 120,000.
  On the four machines with a newer processor that is 1.0 to 1.6 times llama.cpp with its MTP head at 120,000 tokens.
- **LM Studio**, left to choose the offload itself, got slower the longer the conversation (Gemma on the RTX 4060 Ti:
  12.6 tokens per second at 8,000, 4.4 at 120,000). Whether other settings do better was not tried.
- **Ollama**, on the same file, wrote within about a quarter of llama.cpp without a draft head -- slower on the Xeon,
  faster on the RTX 5060.

Not measured yet: whether the programs give answers of the same quality (PolyStrata's documentation says its long-context
cache computes the same bits; we have not checked), and Basalt on a Blackwell card.

## How it was measured

- Rented machines with RTX 3060 Ti and 5060 (8 GB), RTX 3060 (12 GB) and RTX 4060 Ti (16 GB), standing in for a PC at
  home with the same card and processor (the machines are listed at the end).
- The same files for every program, checked against Unsloth's SHA-256: Gemma 4 26B-A4B UD-Q4_K_M (16.9 GB) and
  Qwen4-35B-A3B UD-Q4_K_XL (36.2 GB, two files). Neither fits these cards; each program decides what stays on the
  card and what goes to the computer's memory.
- Every program loaded with a context of 131,072 tokens (Qwen4 also 262,144), in its own defaults otherwise:
  llama.cpp b13004 (its automatic fit; with Gemma its MTP draft head, as ai-serve pairs it -- also measured without),
  Ollama 0.40.22 (`num_ctx` set; no separate draft file, so its own Gemma build with an MTP head was measured too --
  another file, Ollama's Q4_K_M), LM Studio's CLI with its llama.cpp engine 2.86.1 (offload chosen by LM Studio),
  PolyStrata (commit c0c1153, engine 0.1.66; its installer's choices, with its draft model) and the Strata project's
  own engine (commit 53f5815; Qwen4 only, it does not run Gemma 4).
- `speed --client-timing` for all of them ([RUNNING.md](RUNNING.md)): a new text every time, one request at a time,
  200 tokens written, timed at the client; two repeats (one at 262,144), the median. Reading includes the wait for the
  first token, so it comes out a little lower than a server's own count.

## All figures

### Qwen4-35B-A3B UD-Q4_K_XL, context 131,072

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp | 28.3 / 252 | 27.6 / 258 | 26.4 / 259 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **PolyStrata** | 80.3 / 1,184 | 62.9 / 2,035 | 54.5 / 1,681 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp | 4.6 / 142 | 4.2 / 146 | 3.5 / 136 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **PolyStrata** | no room on the card ³ | no room on the card ³ | no room on the card ³ |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 19.2 / 364 | 18.4 / 367 | 16.4 / 367 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 14.6 / 316 | 20.6 / 322 | 17.3 / 323 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.2 / 298 | 10.5 / 300 | 9.1 / 289 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 92.7 / 1,305 | 82.6 / 1,664 | 69.1 / 1,648 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **Strata** | 75.3 / 2,399 | 73.5 / 2,274 | 71.9 / 2,072 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp | 34.8 / 464 | 34.5 / 459 | 32.9 / 458 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama | not measured yet ¹ |  |  |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **PolyStrata** | 88.0 / 1,531 | 82.9 / 1,703 | 66.6 / 1,547 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp | 4.6 / 196 | 4.9 / 203 | 4.7 / 226 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama | 3.9 / 227 | 4.8 / 241 | 4.6 / 241 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **PolyStrata** | 76.8 / 1,276 | 71.0 / 1,497 | 53.4 / 1,242 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | 32.9 / 351 | 32.1 / 352 | 31.9 / 348 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 25.9 / 290 | 33.7 / 345 | 32.5 / 346 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 16.0 / 564 | 10.3 / 549 | 4.4 / 432 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 90.1 / 1,403 | 76.9 / 1,808 | 76.5 / 1,956 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **Strata** | not measured yet ¹ |  |  |

### Qwen4-35B-A3B UD-Q4_K_XL, context 262,144

| Card | Processor | Program | 32,000 tokens | 120,000 tokens | 250,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp | 12.7 / 212 | 11.5 / 209 | 10.2 / 197 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **PolyStrata** | 73.8 / 1,074 | 57.7 / 1,410 | no room on the card ³ |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 9.3 / 296 | 9.0 / 290 | 6.7 / 284 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 10.6 / 191 | over 10 min ² | – |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | not measured yet ¹ |  |  |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 85.0 / 1,134 | 88.6 / 1,197 | no room on the card ³ |
| RTX 5060 8 GB | AMD EPYC 7K62 | **Strata** | 71.2 / 2,592 | 69.0 / 2,366 | 65.9 / 2,065 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp | 29.6 / 408 | 28.3 / 409 | 26.1 / 392 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama | not measured yet ¹ |  |  |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | **PolyStrata** | 80.5 / 1,716 | 76.4 / 1,748 | 53.5 / 1,700 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | llama.cpp | 4.0 / 232 | 4.2 / 178 | 3.9 / 174 |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | Ollama | not measured yet ¹ |  |  |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 12 GB | Intel Xeon E5-2696 v3 | **PolyStrata** | 67.7 / 1,512 | 49.6 / 1,551 | 27.7 / 1,512 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | llama.cpp | 28.0 / 273 | 27.5 / 286 | 25.5 / 275 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | Ollama | 30.2 / 263 | 28.9 / 281 | over 10 min ² |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | LM Studio | 9.8 / 215 | 8.6 / 209 | over 10 min ² |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **PolyStrata** | 92.5 / 1,910 | 80.4 / 2,022 | 63.0 / 1,965 |
| RTX 4060 Ti 16 GB | AMD Ryzen 5 3600XT | **Strata** | not measured yet ¹ |  |  |

### Gemma 4 26B-A4B UD-Q4_K_M, context 131,072

| Card | Processor | Program | 8,000 tokens | 32,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|---:|
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | llama.cpp, MTP draft head | 29.1 / 376 | 28.6 / 377 | 23.6 / 341 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | Ollama | 24.7 / 370 | 24.1 / 374 | 21.7 / 339 |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | LM Studio | not measured yet ¹ |  |  |
| RTX 3060 Ti 8 GB | Intel Core i7-12700 | **PolyStrata** | 70.0 / 1,701 | 53.6 / 1,831 | 29.7 / 1,161 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | llama.cpp, MTP draft head | 9.5 / 283 | 9.1 / 211 | 9.4 / 195 |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | Ollama | 3.4 / 155 | 5.7 / 176 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | LM Studio | 3.5 / 167 | 2.6 / 169 | over 10 min ² |
| RTX 3060 Ti 8 GB | Intel Xeon E5-2695 v3 | **PolyStrata** | 60.7 / 1,605 | 45.5 / 1,765 | 18.0 / 536 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp, MTP draft head | 28.4 / 547 | 27.9 / 544 | 23.3 / 470 |
| RTX 5060 8 GB | AMD EPYC 7K62 | llama.cpp | 18.7 / 546 | 17.1 / 542 | 14.6 / 460 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama | 23.6 / 481 | 22.7 / 485 | 17.4 / 428 |
| RTX 5060 8 GB | AMD EPYC 7K62 | Ollama, its own MTP build | 17.9 / 309 | 13.0 / 307 | 5.3 / 279 |
| RTX 5060 8 GB | AMD EPYC 7K62 | LM Studio | 11.2 / 509 | 7.6 / 501 | 3.7 / 419 |
| RTX 5060 8 GB | AMD EPYC 7K62 | **PolyStrata** | 88.8 / 1,987 | 70.7 / 2,138 | 36.6 / 1,344 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp, MTP draft head | 36.3 / 773 | 36.6 / 743 | 29.8 / 584 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | llama.cpp | 33.7 / 776 | 32.6 / 749 | 27.6 / 584 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama | 34.5 / 741 | 33.3 / 727 | 28.2 / 572 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | Ollama, its own MTP build | 37.8 / 654 | 36.0 / 636 | 30.1 / 521 |
| RTX 3060 12 GB | AMD Ryzen 5 3600X | LM Studio | not measured yet ¹ |  |  |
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

¹ Our scripts' fault, not the program's: Ollama was given only the first of Qwen4's two files, LM Studio's import took
the wrong entry, Strata was set up under an old family name, a card was still busy. Measured again where the boxes
still run; this page will be updated.
² One request may take 10 minutes; reading 120,000 tokens at about 170 tokens per second takes longer.
³ PolyStrata answered without a token: "no VRAM for a prompt's buffers" or "not enough VRAM to grow the attention
cache". On the RTX 3060 Ti with the old Xeon it refused every longer prompt with Qwen4, while the same card with a
Core i7 ran it -- why is not known yet.

## What the computer behind the card does

The same card in two computers. llama.cpp, Ollama and LM Studio compute the part of the model outside the card on the
processor, so the processor decides much of their speed; PolyStrata keeps the parts in use on the card and depends on
it much less.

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
| Intel Xeon E5-2696 v3 | LM Studio | Gemma 4 26B-A4B UD-Q4_K_M | 5.0 / 379 | 2.1 / 288 |
| AMD Ryzen 5 3600X | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 81.9 / 1,666 | 31.3 / 900 |
| Intel Xeon E5-2696 v3 | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 71.2 / 1,399 | 28.1 / 810 |
| AMD Ryzen 5 3600X | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 34.8 / 464 | 32.9 / 458 |
| Intel Xeon E5-2696 v3 | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 4.6 / 196 | 4.7 / 226 |
| Intel Xeon E5-2696 v3 | Ollama | Qwen4-35B-A3B UD-Q4_K_XL | 3.9 / 227 | 4.6 / 241 |
| AMD Ryzen 5 3600X | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | 88.0 / 1,531 | 66.6 / 1,547 |
| Intel Xeon E5-2696 v3 | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | 76.8 / 1,276 | 53.4 / 1,242 |

**RTX 3060 Ti, 8 GB** (context 131,072; writing / reading at 8,000 and 120,000 tokens)

| Processor | Program | Model | 8,000 tokens | 120,000 tokens |
|---|---|---|---:|---:|
| Intel Core i7-12700 | llama.cpp, MTP draft head | Gemma 4 26B-A4B UD-Q4_K_M | 29.1 / 376 | 23.6 / 341 |
| Intel Xeon E5-2695 v3 | llama.cpp, MTP draft head | Gemma 4 26B-A4B UD-Q4_K_M | 9.5 / 283 | 9.4 / 195 |
| Intel Core i7-12700 | Ollama | Gemma 4 26B-A4B UD-Q4_K_M | 24.7 / 370 | 21.7 / 339 |
| Intel Xeon E5-2695 v3 | Ollama | Gemma 4 26B-A4B UD-Q4_K_M | 3.4 / 155 | – |
| Intel Xeon E5-2695 v3 | LM Studio | Gemma 4 26B-A4B UD-Q4_K_M | 3.5 / 167 | – |
| Intel Core i7-12700 | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 70.0 / 1,701 | 29.7 / 1,161 |
| Intel Xeon E5-2695 v3 | PolyStrata | Gemma 4 26B-A4B UD-Q4_K_M | 60.7 / 1,605 | 18.0 / 536 |
| Intel Core i7-12700 | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 28.3 / 252 | 26.4 / 259 |
| Intel Xeon E5-2695 v3 | llama.cpp | Qwen4-35B-A3B UD-Q4_K_XL | 4.6 / 142 | 3.5 / 136 |
| Intel Core i7-12700 | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | 80.3 / 1,184 | 54.5 / 1,681 |
| Intel Xeon E5-2695 v3 | PolyStrata | Qwen4-35B-A3B UD-Q4_K_XL | – | – |

## The computers

The bandwidths are the most the parts allow -- the card's memory (its memory clock and bus), the link between card and
computer as it was in this machine, the processor's memory controller -- not measured. A rented machine shares its
memory with others; at home it depends on the modules fitted. The disk was measured (4 GiB read in order, past the
cache); it matters once a model no longer fits in RAM.

| Card | Card memory | Link to the computer | Processor | RAM | RAM, at most | Disk read, measured |
|---|---:|---|---|---:|---|---:|
| RTX 3060 Ti 8 GB | 448 GB/s | PCIe 4.0 x16: 31.5 GB/s | Intel Core i7-12700 | 64 GB | 2 x DDR4-3200 or DDR5-4800: 51 or 77 GB/s (which one is not known) | 6.73 GB/s |
| RTX 3060 Ti 8 GB | 448 GB/s | PCIe 3.0 x16: 15.8 GB/s | Intel Xeon E5-2695 v3 | 64 GB | 4 x DDR4-2133: 68 GB/s | – |
| RTX 5060 8 GB | 448 GB/s | PCIe 4.0 x8: 15.8 GB/s | AMD EPYC 7K62 | 64 GB | 8 x DDR4-3200: 205 GB/s | 6.72 GB/s |
| RTX 3060 12 GB | 360 GB/s | PCIe 4.0 x16: 31.5 GB/s | AMD Ryzen 5 3600X | 48 GB | 2 x DDR4-3200: 51 GB/s | 2.96 GB/s |
| RTX 3060 12 GB | 360 GB/s | PCIe 3.0 x16: 15.8 GB/s | Intel Xeon E5-2696 v3 | 96 GB | 4 x DDR4-2133: 68 GB/s | 1.25 GB/s |
| RTX 4060 Ti 16 GB | 288 GB/s | PCIe 3.0 x8: 7.9 GB/s | AMD Ryzen 5 3600XT | 64 GB | 2 x DDR4-3200: 51 GB/s | 3.62 GB/s |
