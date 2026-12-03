"""The runner against a stand-in server: what it sends (fixed conditions), what it writes (one line per attempt),
how it sums up (rate + interval + n), and how two runs are compared (paired, by instance)."""
import json

from ai_serve_benchmark import runner


class FakeServer:
    """Answers like an OpenAI-compatible server; `answer(body)` decides the message."""

    def __init__(self, answer):
        self.answer, self.requests = answer, []

    pages = {}     # GET answers of an ai-serve server ("/api/version", "/api/status", "/v1/llm/models")

    def __call__(self, url, body, headers, timeout):
        self.requests.append((url, body, headers))
        for path, page in self.pages.items():
            if url.endswith(path):
                return 200, page
        if body is None:
            return 404, {}
        return 200, {"choices": [{"message": self.answer(body), "finish_reason": "stop"}],
                     "usage": {"completion_tokens": 7}}


def perfect(body):
    """Passes every tool-use stage, reading what it needs from the request like a careful model would."""
    import re
    from ai_serve_benchmark.tasks import tool_use as T
    last = body["messages"][-1]
    if last["role"] == "tool":
        return {"role": "assistant", "content": f"Ankunft {json.loads(last['content'])['expected_delivery']}"}
    found = re.search(r"NL-\d{6}", last["content"])
    if found:
        return {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {
            "name": "lookup_order", "arguments": json.dumps({"order_id": found.group(0)})}}]}
    for q in T.QUESTIONS:
        if q["de"] in last["content"] or q["en"] in last["content"]:
            return {"role": "assistant", "content": q["answer_any"][0]}
    return {"role": "assistant", "content": "Wie lautet die Bestellnummer?"}


def test_fixed_conditions_are_sent_with_every_request(tmp_path):
    srv = FakeServer(perfect)
    runner.run("http://x", "m.gguf", tier="quick", thinking=False, seed=1, out_dir=tmp_path, transport=srv)
    chats = [b for u, b, h in srv.requests if u.endswith("/v1/chat/completions")]
    assert chats and all(b["temperature"] == 0 and b["seed"] == 1 and b["model"] == "m.gguf" for b in chats)
    assert all(b["chat_template_kwargs"] == {"enable_thinking": False} for b in chats)
    assert all(b["tools"] and b["tool_choice"] == "auto" for b in chats)


def test_one_line_per_attempt_and_a_summary_with_intervals(tmp_path):
    summary = runner.run("http://x", "m.gguf", tier="quick", thinking=True, seed=1, out_dir=tmp_path,
                         transport=FakeServer(perfect))
    (path,) = list(tmp_path.glob("*.jsonl"))
    lines = [json.loads(x) for x in path.read_text().splitlines()]
    attempts = [x for x in lines if x["kind"] == "attempt"]
    assert len(attempts) == runner.TIERS["quick"] * 4
    assert lines[0]["kind"] == "run" and lines[0]["thinking"] is True and lines[0]["model"] == "m.gguf"
    assert attempts[0]["cold"] is True and not any(a["cold"] for a in attempts[1:])
    row = summary["tool_use/happy"]
    assert row["n"] == 5 and row["passed"] == 5 and row["interval"][1] == 1.0 and row["interval"][0] < 1.0


def test_the_hardware_is_recorded_with_the_run(tmp_path):
    """Owner, 2026-12-03: the device with its innards, to compare machines later -- this machine always, the server's
    machine and how the model was loaded there when the server is ai-serve."""
    from test_device import CATALOG, STATUS, VERSION
    srv = FakeServer(perfect)
    srv.pages = {"/api/version": VERSION, "/api/status": STATUS, "/v1/llm/models": CATALOG}
    runner.run("http://127.0.0.1:8030", "gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf", tier="quick", seed=1, out_dir=tmp_path,
               transport=srv)
    (path,) = list(tmp_path.glob("*.jsonl"))
    lines = [json.loads(x) for x in path.read_text().splitlines()]
    meta = lines[0]
    assert meta["client"]["cpu_count"] >= 1 and meta["same_host"] is True
    assert meta["server"]["gpus"][0]["name"] == "NVIDIA GeForce RTX 3090"
    (inst,) = [x for x in lines if x["kind"] == "instance"]
    assert inst["instance"]["ctx_size"] == 32000 and inst["instance"]["quant"] == "Q4_K_XL"


def test_another_server_has_only_this_machine(tmp_path):
    runner.run("http://other-host:11434", "llama3", tier="quick", seed=1, out_dir=tmp_path, transport=FakeServer(perfect))
    (path,) = list(tmp_path.glob("*.jsonl"))
    meta = json.loads(path.read_text().splitlines()[0])
    assert meta["server"] is None and meta["same_host"] is False and meta["client"]["os"]


def test_a_server_error_is_counted_as_an_error_not_hidden(tmp_path):
    def broken(url, body, headers, timeout):
        return (404, {}) if body is None else (500, {"error": {"message": "boom"}})
    summary = runner.run("http://x", "m", tier="quick", thinking=False, seed=1, out_dir=tmp_path, transport=broken)
    assert summary["tool_use/happy"]["errors"] == 5 and summary["tool_use/happy"]["passed"] == 0


def test_compare_pairs_attempts_by_instance(tmp_path):
    a = runner.run("http://x", "good", tier="full", thinking=False, seed=1, out_dir=tmp_path / "a",
                   transport=FakeServer(perfect))
    b = runner.run("http://x", "mute", tier="full", thinking=False, seed=1, out_dir=tmp_path / "b",
                   transport=FakeServer(lambda body: {"role": "assistant", "content": ""}))
    assert a and b
    (pa,), (pb,) = list((tmp_path / "a").glob("*.jsonl")), list((tmp_path / "b").glob("*.jsonl"))
    rows = runner.compare(pa, pb)
    assert rows["tool_use/happy"]["verdict"] == "A better" and rows["tool_use/happy"]["pairs"] == 20


def test_compare_refuses_runs_with_different_instances(tmp_path):
    for d, seed in (("a", 1), ("b", 2)):
        runner.run("http://x", "m", tier="quick", thinking=False, seed=seed, out_dir=tmp_path / d,
                   transport=FakeServer(perfect))
    (pa,), (pb,) = list((tmp_path / "a").glob("*.jsonl")), list((tmp_path / "b").glob("*.jsonl"))
    import pytest
    with pytest.raises(ValueError):
        runner.compare(pa, pb)


def test_recheck_scores_stored_answers_with_todays_checks(tmp_path):
    """A stored answer is re-scored without asking the model again: after a check is fixed, and later for donated
    results (the pass flags must match today's checks)."""
    runner.run("http://x", "m", tier="quick", seed=1, out_dir=tmp_path, transport=FakeServer(perfect))
    (path,) = list(tmp_path.glob("*.jsonl"))
    meta, attempts = runner.load(path)
    for a in attempts:
        a["passed"] = False                      # as if an older, wrong check had failed them
    rechecked = runner.recheck(meta, attempts)
    assert all(a["passed"] for a in rechecked) and len(rechecked) == len(attempts)
