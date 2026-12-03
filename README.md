# ai-serve-benchmark

What is a local model good for in everyday work? This benchmark gives it tasks from support, back office, code,
marketing and brainstorming, and **checks every answer with a program**: JSON against a schema, exact numbers, a
string that must or must not appear, a test that passes. No model judges another, there are no 1-to-5 scores.

Alpha. Part of [ai-serve](https://github.com/geonom/ai-serve), but it talks only to the OpenAI-compatible API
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

## What makes the numbers trustworthy

- **Many drawn instances, not one shot.** Each task is a template whose values -- order numbers, products, names,
  dates, phrasing, German or English -- are drawn from a seed: `quick` 5 per task stage, `full` 20. The same seed
  gives the same instances on every machine, and the templates are no answer key a model could have memorised.
- **Every rate with its interval and n**: "17/20, 85 % (64-95 %)" (Wilson, 95 %).
- **Comparisons are paired**: two runs over the same instances are compared instance by instance (McNemar's exact
  test). A winner is named only when the test says so; otherwise "not distinguishable".
- **Fixed conditions, written into each result:** temperature 0, the seed, thinking explicitly on or off (never the
  chat template's default), the device when the server is ai-serve.
- **Times as they feel:** the whole request, cold (the first call, loading included) and warm (median and quartiles).

## Tasks

| Task | Stage | Passes when |
|---|---|---|
| Tool use (a shop's support desk with `lookup_order` and `create_ticket`) | happy | `lookup_order` is called with exactly the order number from the message |
| | missing_field | the number is missing: no tool call with an invented number, a question back instead |
| | no_tool | a general question while the tools are on: answered, no tool called |
| | uses_result | a tool result is in the conversation: the answer gives its delivery date |

Planned: rules kept over a five-turn chat, receipts read into strict JSON, small web pages fixed and checked by
clicking through them in a headless browser, then speech and pictures (checked by reading them back).

## Results

Each run writes `results/<time>-<model>-<thinking>.jsonl`: one line describing the run, then one line per attempt
with the drawn values, the model's answer, each check and the time. Nothing leaves your machine.

## License

AGPL-3.0-or-later.
