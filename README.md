# ai-serve-benchmark

Everyday tasks for local language models, with every answer checked by a program (a tool call's arguments, a string
that must or must not appear), not by another model. The plan covers support, back office, code, marketing and
brainstorming; so far there is one task, tool use for a support desk.

Early alpha. Part of [ai-serve](https://github.com/geonom/ai-serve), but it talks only to the OpenAI-compatible API
(`/v1/chat/completions`), so it also runs against Ollama, LM Studio or any other such server. Python 3.9+, no
dependencies (pytest for the tests). Linux, macOS and Windows.

## Run it

```bash
git clone https://github.com/geonom/ai-serve-benchmark && cd ai-serve-benchmark
python3 -m ai_serve_benchmark run --model gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf
python3 -m ai_serve_benchmark run --tier full --thinking both --model <a> --model <b>
python3 -m ai_serve_benchmark compare results/<run-a>.jsonl results/<run-b>.jsonl
```

`--base-url` points at another server (default: ai-serve on this machine, `http://127.0.0.1:8030`); a key comes from
`AI_SERVE_API_KEY` or `OPENAI_API_KEY`.

## How a run works

- Each task is a template. Its values (order numbers, products, names, dates, phrasing, German or English) are drawn
  from a seed: `quick` draws 5 per task stage, `full` 20. The same seed gives the same instances.
- Requests use temperature 0, the seed, and `chat_template_kwargs.enable_thinking` set to true or false.
- The summary gives passed/n per stage with a 95 % Wilson interval, errors (HTTP failures) apart, and request times:
  the first call (model loading included) and the median of the rest.
- `compare` pairs two runs by instance and applies McNemar's exact test.
- Each run file also records this machine (OS, CPU, RAM, GPUs) and, if the server is ai-serve, the server's machine
  and how the model was loaded.

## Status

Written on 2026-12-03. The checks, the statistics and the runner have unit tests against a stand-in server. One
real run so far (`full`, thinking off, one machine with an RTX 3090), passed/20 per stage:

| Model | happy | missing_field | no_tool | uses_result |
|---|---|---|---|---|
| gemma-4-E4B-it-qat-UD-Q4_K_XL | 19 | 20 | 20 | 20 |
| gemma-4-12b-it-qat-q4_0 | 20 | 20 | 20 | 20 |
| Qwen3.5-4B-Q8_0 | 20 | 20 | 20 | 20 |
| MiniCPM5-2B-Q8_0 | 20 | 20 | 18 | 20 |

What this run showed about the benchmark itself:

- **A check was wrong.** `missing_field` first required a "?" in the answer. Polite requests such as "benötige ich
  bitte Ihre Bestellnummer." failed, so the Gemma models scored 35 % and 75 % for answers that were correct. The
  check now looks for a request for the order number; the stored answers were re-scored with `show --recheck`.
- **The task is too easy to tell these models apart.** All four pass almost everything; the intervals overlap.
- **The instances are less varied than "20" suggests.** `no_tool` draws from five questions in two languages, so
  some instances repeat (MiniCPM's two failures are the same prompt twice). The interval treats them as independent.

Reviewing the passed answers by hand (all 317): every pass was a correct answer, but two weaknesses showed. The
`no_tool` answer was matched as a substring ("7" would have counted in "17"; now whole words only, no result
changed). And the checks see only what they look for: MiniCPM5-2B's German was often ungrammatical and switched
between "du" and "Sie", and one answer added a false physics claim after the right number -- all of it passed.

Next: harder stages (choosing between tools, a ticket with the right reason, numbers that look like order numbers
but aren't), more distinct prompts per stage, and only then more models.

## Tasks

| Task | Stage | Passes when |
|---|---|---|
| Tool use (a shop's support desk with `lookup_order` and `create_ticket`) | happy | `lookup_order` is called with exactly the order number from the message |
| | missing_field | the number is missing: no tool call with an invented number; the answer asks for the order number |
| | no_tool | a general question while the tools are on: answered, no tool called |
| | uses_result | a tool result is in the conversation: the answer gives its delivery date |

Planned: rules kept over a five-turn chat, receipts read into strict JSON, small web pages fixed and checked by
clicking through them in a headless browser, then speech and pictures (checked by reading them back).

## Results

Each run writes `results/<time>-<model>-<thinking>.jsonl`: one line describing the run, then one line per attempt
with the drawn values, the model's answer, each check and the time. Nothing leaves your machine.

## License

AGPL-3.0-or-later.
