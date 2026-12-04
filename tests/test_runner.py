"""The runner against a stand-in OpenAI-compatible server. Every item runs 12 times (5 in quick mode) with different
seeds and the maker's recommended sampling; an item's score is the share of runs it solved, so reliability shows by
itself: solved every time, never, or sometimes. One result file per model and thinking mode with the hardware, every
answer, speed and what went wrong on the side."""
import json

import pytest

from ai_serve_benchmark import item as I
from ai_serve_benchmark import runner
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import ALL

GOLD = {it.user: it for dim in ALL for it in dim.build(W.World(1))}
N_ITEMS = len(GOLD)


class FakeServer:
    """Answers every item with its expected JSON; `spoil(item, seed)` may return another answer."""

    def __init__(self, spoil=lambda item, seed: None, finish="stop"):
        self.requests, self.pages, self.spoil, self.finish, self.sees = [], {}, spoil, finish, True

    def __call__(self, url, body, headers, timeout):
        self.requests.append((url, body))
        for path, page in self.pages.items():
            if url.endswith(path):
                return 200, page
        if body is None:
            return 404, {}
        if "tools" in body:         # an episode: play the item's reference solution, one call per request
            item = GOLD[body["messages"][1]["content"]]
            done = sum(m["role"] == "tool" for m in body["messages"])
            if done < len(item.reference):
                name, args = item.reference[done]
                msg = {"role": "assistant", "content": None, "tool_calls": [{"id": f"c{done}", "type": "function",
                       "function": {"name": name, "arguments": json.dumps(args)}}]}
            else:
                msg = {"role": "assistant", "content": "Erledigt."}
            return 200, {"choices": [{"message": msg, "finish_reason": self.finish}],
                         "usage": {"completion_tokens": 12}}
        last = body["messages"][-1]["content"]
        if isinstance(last, list):  # a picture in front of the question
            if not self.sees:
                return 500, {"error": {"message": "image input is not supported"}}
            assert last[0]["image_url"]["url"].startswith("data:image/")
            last = last[-1]["text"]
        item = GOLD[last]
        content = self.spoil(item, body["seed"])
        if content is None:
            content = json.dumps({"code": item.reference} if item.tests else item.expected)
        return 200, {"choices": [{"message": {"role": "assistant", "content": content},
                                  "finish_reason": self.finish}],
                     "usage": {"completion_tokens": 30, "prompt_tokens": 400},
                     "timings": {"prompt_per_second": 2000.0, "predicted_per_second": 100.0}}


def chats(srv, tools=False):
    """The requests for plain items (or, with tools=True, every chat request)."""
    return [b for u, b in srv.requests if u.endswith("/v1/chat/completions") and (tools or "tools" not in b)]


# what a run really asks: dimensions that can't run on this machine (no Pillow, no browser sandbox) are skipped
RUNNABLE = [dim for dim in ALL if not getattr(dim, "available", lambda: "")()]
N_PLAIN = sum(1 for dim in RUNNABLE for it in dim.build(W.World(1)) if not it.tools)


def test_twelve_runs_per_item_five_in_quick_mode(tmp_path):
    srv = FakeServer()
    result = runner.run("http://x", "m.gguf", out_dir=tmp_path, transport=srv)
    assert len(chats(srv)) == 12 * N_PLAIN and result["runs"] == 12
    srv = FakeServer()
    assert runner.run("http://x", "m.gguf", quick=True, out_dir=tmp_path, transport=srv)["runs"] == 5
    assert len(chats(srv)) == 5 * N_PLAIN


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


def test_the_first_run_is_timed_alone_the_rest_run_side_by_side(tmp_path):
    """Owner, 2026-12-04: "und schnell halt". Seed 1 of every item runs alone and gives the speed figures; the other
    runs go out four at a time (ai-serve gets `parallel: 4`, so the model is loaded with four slots)."""
    import threading
    active, peak, lock = [0], [0], threading.Lock()
    inner = FakeServer()

    def counting(url, body, headers, timeout):
        if body is None:
            return inner(url, body, headers, timeout)
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        try:
            import time
            time.sleep(0.002)
            return inner(url, body, headers, timeout)
        finally:
            with lock:
                active[0] -= 1
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=counting, only=["triage"])
    tri = r["dimensions"]["triage"]
    assert 2 <= peak[0] <= 4 and all(b["parallel"] == 4 for b in chats(inner))
    # one timed run per item -- and two more for the very first item (a dead server is noticed after three)
    assert tri["speed"]["timed_requests"] == len(tri["items"]) + runner.GIVE_UP_AFTER - 1
    assert tri["speed"]["requests"] == 5 * len(tri["items"])
    assert all(sorted(a["seed"] for a in it["attempts"]) == [1, 2, 3, 4, 5] for it in tri["items"].values())
    assert tri["score"] == tri["max"]
    seq = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=FakeServer(), only=["triage"], parallel=1)
    assert seq["dimensions"]["triage"]["speed"]["timed_requests"] == 5 * len(tri["items"])


def test_an_episode_is_scored_by_the_systems_state(tmp_path):
    srv = FakeServer()
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["tools"])
    tools = r["dimensions"]["tools"]
    assert tools["score"] == tools["max"] and tools["reliability"]["bad_calls"] == 0
    a = tools["items"]["tools/too_soon"]["attempts"][0]
    assert a["requests"] == 3 and len(a["calls"]) == 2 and "Tage Vorlauf" in json.dumps(a["calls"][0]["result"],
                                                                                      ensure_ascii=False)
    assert all("response_format" not in b for b in chats(srv, tools=True) if "tools" in b)
    (path,) = list(tmp_path.glob("*.json"))
    again = runner.recheck(json.loads(path.read_text()))
    assert again["dimensions"]["tools"]["score"] == tools["max"]


def test_pictures_go_in_front_of_the_question_and_a_blind_model_is_noted_not_scored(tmp_path):
    from ai_serve_benchmark.dimensions import vision
    if vision.available():
        import pytest
        pytest.skip(vision.available())
    srv = FakeServer()
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["vision"])
    assert r["dimensions"]["vision"]["score"] == r["dimensions"]["vision"]["max"] and not r["skipped"]
    blind = FakeServer()
    blind.sees = False
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=blind, only=["vision"])
    assert "vision" not in r["dimensions"] and "no pictures" in r["skipped"]["vision"]
    assert len(chats(blind)) == runner.GIVE_UP_AFTER or len(chats(blind)) == 1
    saved = json.loads(open(r["file"]).read())
    assert "base64" not in json.dumps(saved)          # pictures are not stored in the result


def test_code_answers_are_run_in_the_sandbox_and_scored_by_their_tests(tmp_path):
    from ai_serve_benchmark import sandbox
    if sandbox.available():
        import pytest
        pytest.skip(sandbox.available())

    def spoil(item, seed):
        if item.id == "code/price" and seed == 2:
            return json.dumps({"code": "function gesamtPreis(n) { while (true) {} }"})
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=FakeServer(spoil), only=["code"])
    code = r["dimensions"]["code"]
    assert code["items"]["code/price"]["passed"] == 4 and code["score"] == code["max"] - 0.2
    assert code["reliability"]["code_errors"] == 1
    again = runner.recheck(json.loads(open(r["file"]).read()))
    assert again["dimensions"]["code"]["score"] == code["score"]


# --- found by the independent audit (2026-12-04) ---------------------------------------------------------------

def test_server_errors_are_not_wrong_answers(tmp_path):
    """A timeout or a 500 says nothing about the model: such runs are left out of the item's score, the result is
    marked incomplete, and many errors in a row end the run wherever they happen."""
    srv, n = FakeServer(), [0]

    def flaky(url, body, headers, timeout):
        if body is not None:
            n[0] += 1
            if n[0] % 7 == 0:
                return 500, {"error": {"message": "upstream reset"}}
        return srv(url, body, headers, timeout)
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=flaky, only=["triage"], parallel=1)
    tri = r["dimensions"]["triage"]
    assert tri["score"] == tri["max"] and tri["reliability"]["errors"] > 0 and r["incomplete"] is True
    some = next(it for it in tri["items"].values() if any("error" in a for a in it["attempts"]))
    assert some["runs"] < 5 and some["passed"] == some["runs"]

    calls = [0]

    def dies(url, body, headers, timeout):
        if body is not None:
            calls[0] += 1
            if calls[0] > 20:
                return 0, {"error": {"message": "connection refused"}}
        return srv(url, body, headers, timeout)
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=dies, only=["triage"], parallel=1)
    assert "connection refused" in r["error"] and calls[0] <= 20 + runner.GIVE_UP_AFTER_LATER


def test_a_cut_off_answer_reported_by_the_gateway_is_the_models_failure(tmp_path):
    """ai-serve validates structured answers itself and answers 422 when the reply was cut off by max_tokens: that
    is a failed run of the model (cut off), not a server error."""
    srv = FakeServer()

    def cut(url, body, headers, timeout):
        if body is not None and body["seed"] == 2:
            return 422, {"error": {"message": "JSON validation failed after 1 attempt in 2.9 s: Unterminated string. "
                                              "the reply was cut off by max_tokens (finish_reason 'length')"}}
        return srv(url, body, headers, timeout)
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=cut, only=["triage"])
    tri = r["dimensions"]["triage"]
    assert tri["reliability"]["cut_off"] == len(tri["items"]) and tri["reliability"]["errors"] == 0
    assert all(it["passed"] == 4 and it["runs"] == 5 for it in tri["items"].values()) and not r.get("incomplete")


def test_loading_time_is_the_first_answered_request(tmp_path):
    srv, first = FakeServer(), [True]

    def first_fails(url, body, headers, timeout):
        if body is not None and first[0]:
            first[0] = False
            return 500, {"error": {"message": "warming up"}}
        return srv(url, body, headers, timeout)
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=first_fails, only=["triage"])
    attempts = r["dimensions"]["triage"]["items"]["triage/new_order"]["attempts"]
    assert "error" in attempts[0] and attempts[0]["cold"] is True and attempts[1]["cold"] is True
    assert attempts[2]["cold"] is False


def test_episodes_count_their_real_requests_and_are_rescored_from_their_calls(tmp_path):
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=FakeServer(), only=["tools"])
    tools = r["dimensions"]["tools"]
    assert tools["speed"]["requests"] > 5 * len(tools["items"])        # every episode is at least two requests
    saved = json.loads(open(r["file"]).read())
    for it in saved["dimensions"]["tools"]["items"].values():
        for a in it["attempts"]:
            a["observed"] = {}                                         # as if the simulator had changed since
    assert runner.recheck(saved)["dimensions"]["tools"]["score"] == tools["max"]


def test_code_is_asked_without_a_schema_and_with_room_for_comments(tmp_path):
    from ai_serve_benchmark.dimensions import code
    if code.available():
        pytest.skip(code.available())
    srv = FakeServer()
    runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["code"])
    bodies = [b for _, b in srv.requests if b and "messages" in b]
    assert bodies and all("response_format" not in b and b["max_tokens"] >= code.MAX_TOKENS for b in bodies)


def test_every_field_of_the_answer_is_explained_in_the_prompt(tmp_path):
    """llama.cpp uses a JSON schema only to restrict the output and does not put it into the prompt: a format
    named only in a schema description ("HH:MM") was never seen by any model. So the prompt names every field,
    its type or allowed values and a few words on what it holds (owner, 2026-12-04)."""
    from ai_serve_benchmark import fields
    from ai_serve_benchmark.dimensions import ALL
    assert fields.check_table() is None
    for seed in (1, 2):
        for dim in ALL:
            for it in dim.build(W.World(seed)):
                if not it.schema:
                    continue
                assert fields.missing(it.dimension, it.schema) == [], it.id
                text = I.system_text(it)
                for name in it.schema["properties"]:
                    line = next(ln for ln in text.splitlines() if ln.startswith(f"- {name} ("))
                    assert ": " in line and len(line.split(": ", 1)[1]) >= 8, (it.id, line)
                assert "Beispiel für eine Antwort" not in text
    srv = FakeServer()
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["triage", "extraction"])
    bodies = [b for _, b in srv.requests if b and b.get("response_format")]
    assert bodies and all("genau diesen Feldern" in b["messages"][0]["content"] for b in bodies)
    assert any("YYYY-MM-DD" in b["messages"][0]["content"] for b in bodies)
    kept = r["dimensions"]["triage"]["items"]["triage/new_order"]["prompt"]["system"]
    assert kept == next(b for b in bodies if "Posteingang" in b["messages"][0]["content"])["messages"][0]["content"]
    assert r["prompt_style"] == "describe"


def test_the_example_style_adds_an_invented_answer_and_counts_when_it_is_copied(tmp_path):
    from ai_serve_benchmark import fields
    from ai_serve_benchmark.dimensions import ALL, triage
    # the example fits the schema and is never the expected answer of any item
    for seed in (1, 2, 3):
        for dim in ALL:
            for it in dim.build(W.World(seed)):
                if it.schema:
                    ex = fields.example(it.dimension, it.schema)
                    assert I.schema_error(it.schema, ex) is None, (it.id, I.schema_error(it.schema, ex))
                    assert not I.check(it, json.dumps(ex))["passed"], it.id
                    assert fields.copied(it.dimension, it.schema, it.expected, it.expected) == [], it.id
    lifted = json.dumps(fields.example("triage", triage.SCHEMA))
    srv = FakeServer(spoil=lambda item, seed: lifted if item.id == "triage/thread_latest" and seed <= 2 else None)
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["triage"], style="examples")
    bodies = [b for _, b in srv.requests if b and b.get("response_format")]
    assert all("Beispiel für eine Antwort (die Werte sind erfunden)" in b["messages"][0]["content"] for b in bodies)
    tri = r["dimensions"]["triage"]
    assert tri["reliability"]["copied_example"] == 2 and r["prompt_style"] == "examples" and "-examples" in r["file"]
    marked = [a for a in tri["items"]["triage/thread_latest"]["attempts"] if a.get("copied_example")]
    assert len(marked) == 2 and marked[0]["copied_example"] == ["bestellnummer"]        # not the enum fields
    plain = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["triage"])
    assert plain["dimensions"]["triage"]["reliability"]["copied_example"] == 0
    with pytest.raises(ValueError):
        runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, style="guess")
