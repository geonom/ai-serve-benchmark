"""The runner against a stand-in OpenAI-compatible server. Every item runs 12 times (5 in quick mode) with different
seeds and the maker's recommended sampling; an item's score is the share of runs it solved, so reliability shows by
itself: solved every time, never, or sometimes. One result file per model and thinking mode with the hardware, every
answer, speed and what went wrong on the side."""
import json

from ai_serve_benchmark import runner
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import ALL

GOLD = {it.user: it for dim in ALL for it in dim.build(W.World(1))}
N_ITEMS = len(GOLD)


class FakeServer:
    """Answers every item with its expected JSON; `spoil(item, seed)` may return another answer."""

    def __init__(self, spoil=lambda item, seed: None, finish="stop"):
        self.requests, self.pages, self.spoil, self.finish = [], {}, spoil, finish

    def __call__(self, url, body, headers, timeout):
        self.requests.append((url, body))
        for path, page in self.pages.items():
            if url.endswith(path):
                return 200, page
        if body is None:
            return 404, {}
        item = GOLD[body["messages"][-1]["content"]]
        content = self.spoil(item, body["seed"])
        if content is None:
            content = json.dumps(item.expected)
        return 200, {"choices": [{"message": {"role": "assistant", "content": content},
                                  "finish_reason": self.finish}],
                     "usage": {"completion_tokens": 30, "prompt_tokens": 400},
                     "timings": {"prompt_per_second": 2000.0, "predicted_per_second": 100.0}}


def chats(srv):
    return [b for u, b in srv.requests if u.endswith("/v1/chat/completions")]


def test_twelve_runs_per_item_five_in_quick_mode(tmp_path):
    srv = FakeServer()
    result = runner.run("http://x", "m.gguf", out_dir=tmp_path, transport=srv)
    assert len(chats(srv)) == 12 * N_ITEMS and result["runs"] == 12
    srv = FakeServer()
    assert runner.run("http://x", "m.gguf", quick=True, out_dir=tmp_path, transport=srv)["runs"] == 5
    assert len(chats(srv)) == 5 * N_ITEMS


def test_every_run_has_its_own_seed_the_schema_and_explicit_thinking(tmp_path):
    srv = FakeServer()
    runner.run("http://x", "m.gguf", quick=True, thinking=False, out_dir=tmp_path, transport=srv)
    one_item = [b for b in chats(srv) if b["messages"][-1]["content"] == chats(srv)[0]["messages"][-1]["content"]]
    assert sorted(b["seed"] for b in one_item) == [1, 2, 3, 4, 5]
    b = one_item[0]
    assert b["response_format"]["type"] == "json_schema" and b["response_format"]["json_schema"]["schema"]["required"]
    assert b["chat_template_kwargs"] == {"enable_thinking": False} and b["messages"][0]["role"] == "system"


def test_sampling_is_the_makers_recommendation_and_never_greedy(tmp_path):
    srv = FakeServer()
    result = runner.run("http://x", "Qwen3.5-4B-Q8_0.gguf", quick=True, out_dir=tmp_path, transport=srv)
    assert all(b["temperature"] == 0.7 and b["top_k"] == 20 and b["presence_penalty"] == 1.5 for b in chats(srv))
    assert "huggingface.co/Qwen" in result["sampling"]["general"]["source"]
    srv = FakeServer()
    result = runner.run("http://x", "gemma-4-12b-it-qat-q4_0.gguf", quick=True, out_dir=tmp_path, transport=srv)
    assert all("temperature" not in b and "top_k" not in b for b in chats(srv))     # the server's defaults apply
    assert "server default" in result["sampling"]["general"]["source"]


def test_an_items_score_is_the_share_of_runs_it_solved(tmp_path):
    flaky_id, never_id = "triage/new_order", "extraction/order_simple"

    def spoil(item, seed):
        if item.id == never_id or (item.id == flaky_id and seed % 2 == 0):
            return json.dumps(dict(item.expected, **{next(iter(item.expected)): "falsch"}))
    result = runner.run("http://x", "m", out_dir=tmp_path, transport=FakeServer(spoil))
    tri, ext = result["dimensions"]["triage"], result["dimensions"]["extraction"]
    assert tri["items"][flaky_id]["passed"] == 6 and tri["items"][flaky_id]["stability"] == "mixed"
    assert ext["items"][never_id]["passed"] == 0 and ext["items"][never_id]["stability"] == "never"
    assert tri["score"] == len(tri["items"]) - 0.5 and tri["max"] == len(tri["items"])
    assert ext["score"] == len(ext["items"]) - 1
    assert tri["stability"] == {"always": len(tri["items"]) - 1, "mixed": 1, "never": 0}


def test_the_file_holds_hardware_answers_speed_and_slips(tmp_path):
    from test_device import CATALOG, STATUS, VERSION
    srv = FakeServer(spoil=lambda item, seed: "kein JSON" if item.id == "triage/new_order" and seed == 1 else None)
    srv.pages = {"/api/version": VERSION, "/api/status": STATUS, "/v1/llm/models": CATALOG}
    runner.run("http://127.0.0.1:8030", "gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf", quick=True, out_dir=tmp_path,
               transport=srv)
    (path,) = list(tmp_path.glob("*.json"))
    saved = json.loads(path.read_text())
    assert saved["server"]["gpus"][0]["name"] == "NVIDIA GeForce RTX 3090" and saved["instance"]["ctx_size"] == 32000
    assert saved["client"]["cpu_count"] >= 1 and saved["world_seed"] == 1 and "first_request_seconds" in saved
    tri = saved["dimensions"]["triage"]
    attempts = tri["items"]["triage/new_order"]["attempts"]
    assert len(attempts) == 5 and attempts[0]["invalid_json"] is True and attempts[0]["answer"] == "kein JSON"
    assert tri["reliability"]["invalid_json"] == 1 and tri["reliability"]["cut_off"] == 0
    assert tri["speed"]["requests"] == 5 * len(tri["items"]) and tri["speed"]["generation_tokens_per_s"] == 100.0
    assert tri["speed"]["prompt_tokens_per_s"] == 2000.0
    assert tri["speed"]["tokens_per_s_overall"] is None or tri["speed"]["tokens_per_s_overall"] > 0


def test_cut_off_answers_and_server_errors_are_counted_not_hidden(tmp_path):
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=FakeServer(finish="length"))
    assert r["dimensions"]["triage"]["reliability"]["cut_off"] == 5 * len(r["dimensions"]["triage"]["items"])

    def broken(url, body, headers, timeout):
        return (404, {}) if body is None else (500, {"error": {"message": "boom"}})
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=broken)
    assert "boom" in r["error"] and r["dimensions"] == {}      # a server that never answers ends the run at once


def test_a_full_gpu_is_waited_for_then_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "RETRY_WAIT_S", 0)
    srv, refusals = FakeServer(), [2]

    def busy_then_fine(url, body, headers, timeout):
        if body is not None and refusals[0]:
            refusals[0] -= 1
            return 507, {"error": {"message": "Insufficient VRAM on all GPUs"}}
        return srv(url, body, headers, timeout)
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=busy_then_fine)
    assert r["dimensions"]["triage"]["score"] == r["dimensions"]["triage"]["max"]
    assert r["dimensions"]["triage"]["reliability"]["retried_507"] == 2


def test_recheck_scores_the_stored_answers_again(tmp_path):
    runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=FakeServer())
    (path,) = list(tmp_path.glob("*.json"))
    saved = json.loads(path.read_text())
    for it in saved["dimensions"]["triage"]["items"].values():
        it["passed"] = 0
    again = runner.recheck(saved)
    assert again["dimensions"]["triage"]["score"] == again["dimensions"]["triage"]["max"]
