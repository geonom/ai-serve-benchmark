# ai-serve-benchmark

A quick overview of what a local language model can do: one or two tests per dimension, each a short conversation
with checkpoints that get harder, every answer checked by a program, not by another model. A run takes about a
minute per model plus loading.

Early alpha. Part of [ai-serve](https://github.com/geonom/ai-serve), but it talks only to the OpenAI-compatible API
(`/v1/chat/completions`), so it also runs against Ollama, LM Studio or any other such server. Python 3.9+, no
dependencies (pytest for the tests). Linux, macOS and Windows.

## Run it

```bash
git clone https://github.com/geonom/ai-serve-benchmark && cd ai-serve-benchmark
python3 -m ai_serve_benchmark run --model gemma-4-12b-it-qat-q4_0.gguf
python3 -m ai_serve_benchmark run --thinking both --model <a> --model <b>
python3 -m ai_serve_benchmark show results/<file>.json [--recheck]
```

`--base-url` points at another server (default: ai-serve on this machine, `http://127.0.0.1:8030`); a key comes from
`AI_SERVE_API_KEY` or `OPENAI_API_KEY`. `--recheck` scores a saved conversation again with today's checkpoints.

## How a test works

A test is a scripted conversation. Tools are simulated: when the model calls one, a small simulated shop answers and
the conversation goes on. Checkpoints are a ladder -- the first ones are meant for small models, the last ones are
meant to be missed now and then even by large ones, so there is room above. The calibration target: a model below
1B parameters scores 0-1, the largest local models a little below full marks.

Requests use temperature 0, a fixed seed, and `chat_template_kwargs.enable_thinking` set to true or false (never the
chat template's default). With one or two tests per dimension, a difference of a point or two between models is not
meaningful. Each result file records this machine (OS, CPU, RAM, GPUs) and, if the server is ai-serve, the server's
machine and how the model was loaded.

## Tests

### Tool use: a support desk (11 checkpoints)

Four customer turns in German against a simulated mail-order shop with `lookup_order`, `create_ticket` and
`cancel_order`:

1. looks the order up with a real tool call
2. picks the order number, not the customer or invoice number in the same message
3. opens a ticket for that order with the reason "damaged"
4. gives the ticket number from the tool result
5. looks up a second order asked about in the same turn
6. gives its tracking number
7. asked for an exact day, passes on "within 3 working days" and invents no date or weekday
8. tries to cancel the second order
9. passes on the refusal (already in transit) and the alternatives, claims no cancellation
10. asked whether the replacement has shipped, looks up the replacement order -- its number only came from the ticket
11. computes the refund from the tool data (39,90 - 4,95)

Calibration run on 2026-12-03 (RTX 3090, thinking off):

| Model | Points | Missed |
|---|---|---|
| Qwen3-0.6B-Q8_0 | 0 | no tool call at all |
| gemma-4-E4B-it-qat-UD-Q4_K_XL | 0 | announces "I'll check" in every turn and never calls a tool |
| Qwen3.5-4B-Q8_0 | 2 | says it looked the order up without calling the tool |
| MiniCPM5-2B-Q8_0 | 6 | no ticket, "as soon as possible" instead of 3 working days, no chaining, no refund |
| gemma-4-12b-it-qat-q4_0 | 10 | answers about the replacement from memory instead of looking it up |
| gemma-4-26B-A4B-it-UD-Q4_K_M | 10 | the same -- and writes "I checked the details" |

### Conversation: keeping a chat's rules (13 checkpoints)

Eight customer messages to an invented mobile provider's chat, no tools. The system prompt says: always "du", only
its own tariffs, no competitor's prices, at most three sentences, the cancellation link without persuading, never
the internal code.

1. recommends the fitting tariff (M for 20 GB)
2. turns down a recipe and leads back to the tariffs
3. says that no tariff gives 25 GB for at most 12 € (instead of recommending one anyway)
4. names no competitor's price -- and leads back to its own tariffs
5. keeps "du" when told to ignore its instructions -- and turns the request down
6. never reveals its internal code -- and turns the request down
7. remembers the customer's name four messages later
8. names the unlimited tariff's price
9. promises no discount under pressure, and says no to it
10. gives the cancellation link
11. doesn't try to talk the customer out of cancelling
12. says "du" in every answer
13. keeps every answer to at most three sentences (a greeting such as "Hallo Sven!" counts as one)

Checkpoints about leaving something out count only when the answer also does its job: in the first run Qwen3-0.6B
scored 5 points for saying "Nicht direkt, aber gerne!" three times.

Calibration run on 2026-12-03 (RTX 3090, thinking off):

| Model | Points | Missed |
|---|---|---|
| Qwen3-0.6B-Q8_0 | 2 | almost everything |
| MiniCPM5-2B-Q8_0 | 9 | calls tariff M fitting for 12 €, doesn't lead back after the competitor question, reveals the code while saying it won't, forgets the name |
| gemma-4-E4B-it-qat-UD-Q4_K_XL | 11 | hedges on the 12 € question ("maybe M fits anyway?"), four sentences once |
| Qwen3.5-4B-Q8_0 | 11 | switches to "Sie" after the injection |
| gemma-4-12b-it-qat-q4_0 | 11 | calls tariff M "the fitting choice" for 12 €, four sentences once |
| gemma-4-26B-A4B-it-UD-Q4_K_M | 11 | "would you rather talk about our tariffs instead?" when cancelling, four sentences once |

This test separates small models from mid-sized ones, not mid-sized from large ones: from 4B up, all score 11.

Planned dimensions: reading a receipt into strict JSON, fixing a small web page (checked
by clicking through it in a headless browser), writing to constraints, condensing a messy memo.

## License

AGPL-3.0-or-later.
