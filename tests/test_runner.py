"""The runner against a stand-in OpenAI-compatible server. Every item runs 12 times (5 in quick mode) with different
seeds and the maker's recommended sampling; an item's score is the share of runs it solved, so reliability shows by
itself: solved every time, never, or sometimes. One result file per model and thinking mode with the hardware, every
answer, speed and what went wrong on the side."""
import base64
import json

import pytest

from ai_serve_benchmark import item as I
from ai_serve_benchmark import runner
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import ALL

def _key(v):
    """What tells one request's item from another's: its text, or its picture when the question is always the same."""
    if v.images:            # with the question: cases may show the same pages and ask different things
        kind, data = v.images[0]
        return f"data:{kind};base64,{base64.b64encode(data).decode()}|{v.user}"
    return v.user


GOLD = {_key(v): v for dim in ALL for it in dim.build(W.World(1))
        for v in ([I.for_run(it, s) for s in range(1, 13)] if it.variants else [it])}
N_ITEMS = sum(len(dim.build(W.World(1))) for dim in ALL)


@pytest.fixture(autouse=True)
def quick_page_checks(monkeypatch):
    """Opening every answered page in the browser takes seconds per answer; the runner's rules do not depend on
    it. Here a page passes its checks when it is the reference solution (tests/test_webpage.py uses the browser)."""
    from ai_serve_benchmark.dimensions import webpage

    def run_checks(html, case, depth, box):
        return [{"check": c[0], "ok": "novalidate" in (html or "")} for c in webpage.checks(depth)]
    monkeypatch.setattr(webpage, "run_checks", run_checks)
    from ai_serve_benchmark.dimensions import java

    def run_tests(files, case, depth):          # the same for Java: compiled for real in tests/test_java.py
        return {"results": [bool(files)] * len(java.tests(case, depth)), "error": None}
    monkeypatch.setattr(java, "run_tests", run_tests)
    monkeypatch.setattr(java, "changed", lambda raw: {"x": raw} if "Datei:" in (raw or "") else None)
    from ai_serve_benchmark.dimensions import game

    def play(html, meta, names, box):           # games are played for real in tests/test_cases.py
        return [{"check": n, "ok": "spielstand" in (html or "")} for n in names]
    monkeypatch.setattr(game, "play_isolated", lambda html, meta, names, deadline_s=0: play(html, meta, names, None))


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
            calls = item.reference if isinstance(item.reference, list) else []      # tools that only help: none used
            if done < len(calls):
                name, args = calls[done]
                msg = {"role": "assistant", "content": None, "tool_calls": [{"id": f"c{done}", "type": "function",
                       "function": {"name": name, "arguments": json.dumps(args)}}]}
            else:
                msg = {"role": "assistant", "content": "Erledigt."}
            return 200, {"choices": [{"message": msg, "finish_reason": self.finish}],
                         "usage": {"completion_tokens": 12}}
        last = body["messages"][-1]["content"]
        if "tools" not in body and len(body["messages"]) > 2:      # an episode's closing question: its case
            last = body["messages"][1]["content"]
        if isinstance(last, list):  # a picture in front of the question
            if not self.sees:
                return 500, {"error": {"message": "image input is not supported"}}
            assert last[0]["image_url"]["url"].startswith("data:image/")
            text = next((p["text"] for p in last if p.get("type") == "text"), "")
            last = last[0]["image_url"]["url"] + "|" + text
        item = GOLD[last]
        content = self.spoil(item, body["seed"])
        if content is None:
            content = json.dumps({"code": item.reference} if item.tests else
                                 item.reference if item.derive else item.expected)
            if item.runs and item.derive and isinstance(item.reference, str):       # a hand-written case's solution
                content = item.reference
        return 200, {"choices": [{"message": {"role": "assistant", "content": content},
                                  "finish_reason": self.finish}],
                     "usage": {"completion_tokens": 30, "prompt_tokens": 400},
                     "timings": {"prompt_per_second": 2000.0, "predicted_per_second": 100.0}}


def chats(srv, tools=False):
    """The requests for plain items (or, with tools=True, every chat request)."""
    return [b for u, b in srv.requests if u.endswith("/v1/chat/completions")
            and (tools or ("tools" not in b and not _closes(b)))]


def _closes(body):
    """True for the request that asks for the answer at the end of an episode whose tools only help."""
    last = body["messages"][1]["content"]
    return isinstance(last, str) and last in GOLD and bool(GOLD[last].tools)


# what a run really asks: dimensions that can't run on this machine (no Pillow, no browser sandbox) are skipped
RUNNABLE = [dim for dim in ALL if not getattr(dim, "available", lambda: "")()]
N_PLAIN = sum(1 for dim in RUNNABLE for it in dim.build(W.World(1)) if not it.tools)
N_PLAIN_RUNS = sum(it.runs or 12 for dim in RUNNABLE for it in dim.build(W.World(1)) if not it.tools)


def test_twelve_runs_per_item_five_in_quick_mode(tmp_path):
    srv = FakeServer()
    result = runner.run("http://x", "m.gguf", out_dir=tmp_path, transport=srv)
    # twelve runs per drawn item; a hand-written case has its own count (five)
    assert len(chats(srv)) == N_PLAIN_RUNS and result["runs"] == 12
    srv = FakeServer()
    assert runner.run("http://x", "m.gguf", quick=True, out_dir=tmp_path, transport=srv)["runs"] == 5
    assert len(chats(srv)) == 5 * N_PLAIN


def test_every_run_has_its_own_seed_the_schema_and_explicit_thinking(tmp_path):
    srv = FakeServer()
    runner.run("http://x", "m.gguf", quick=True, thinking=False, out_dir=tmp_path, transport=srv)
    one_item = [b for b in chats(srv) if "Bestellformular" in b["messages"][0]["content"]]
    assert sorted(b["seed"] for b in one_item) == sorted([1, 2, 3, 4, 5] * 3)     # three levels, five runs each
    ladder = [b for b in chats(srv) if "Posteingang" in b["messages"][0]["content"]]
    assert sorted(b["seed"] for b in ladder) == sorted([1, 2, 3, 4, 5] * 3)       # three levels, five runs each
    assert len({b["messages"][-1]["content"] for b in ladder}) == 15              # every run its own mail
    b = one_item[0]
    assert b["response_format"]["type"] == "json_schema" and b["response_format"]["json_schema"]["schema"]["required"]
    assert b["chat_template_kwargs"] == {"enable_thinking": False} and b["messages"][0]["role"] == "system"


def test_a_second_pass_asks_the_same_cases_with_other_sampling_seeds(tmp_path):
    """--first-seed: the same cases again (run k is still case k -- on a ladder the case drawn for k), only the
    sampling seed sent to the server moves; so two passes compare the same thing and show how stable a ranking is."""
    first, second = FakeServer(), FakeServer()
    runner.run("http://x", "m.gguf", quick=True, out_dir=tmp_path, transport=first, only=["triage", "tools"])
    r = runner.run("http://x", "m.gguf", quick=True, out_dir=tmp_path, transport=second, only=["triage", "tools"],
                   first_seed=6)
    asked = lambda srv: [(b["messages"][-1]["content"], b["seed"]) for b in chats(srv)          # noqa: E731
                         if "Posteingang" in b["messages"][0]["content"]]
    assert sorted(m for m, _ in asked(first)) == sorted(m for m, _ in asked(second))          # the same mails
    assert sorted(s for _, s in asked(second)) == sorted([6, 7, 8, 9, 10] * 3)
    att = r["dimensions"]["triage"]["items"]["triage/stufe_1"]["attempts"]
    assert sorted(a["seed"] for a in att) == [1, 2, 3, 4, 5] and sorted(a["sampling_seed"] for a in att) == [6, 7, 8, 9, 10]
    assert r["first_seed"] == 6 and r["dimensions"]["triage"]["score"] == 3.0


def test_sampling_is_the_makers_recommendation_and_never_greedy(tmp_path):
    srv = FakeServer()
    result = runner.run("http://x", "Qwen3.5-4B-Q8_0.gguf", quick=True, out_dir=tmp_path, transport=srv)
    assert all(b["temperature"] == 0.7 and b["top_k"] == 20 and b["presence_penalty"] == 1.5 for b in chats(srv))
    assert "huggingface.co/Qwen" in result["sampling"]["general"]["source"]
    srv = FakeServer()
    result = runner.run("http://x", "granite-4.2-8b-Q6_K.gguf", quick=True, out_dir=tmp_path, transport=srv)
    assert all("temperature" not in b and "top_k" not in b for b in chats(srv))     # the server's defaults apply
    assert "server default" in result["sampling"]["general"]["source"]


def test_an_items_score_is_the_share_of_runs_it_solved(tmp_path):
    flaky_id, never_id = "triage/stufe_1", "extraction/stufe_1"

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
    srv = FakeServer(spoil=lambda item, seed: "kein JSON" if item.id == "triage/stufe_1" and seed == 1 else None)
    srv.pages = {"/api/version": VERSION, "/api/status": STATUS, "/v1/llm/models": CATALOG}
    runner.run("http://127.0.0.1:8030", "gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf", quick=True, out_dir=tmp_path,
               transport=srv)
    (path,) = list(tmp_path.glob("*.json"))
    saved = json.loads(path.read_text())
    assert saved["server"]["gpus"][0]["name"] == "NVIDIA GeForce RTX 3090" and saved["instance"]["ctx_size"] == 32000
    assert saved["client"]["cpu_count"] >= 1 and saved["world_seed"] == 1 and "first_request_seconds" in saved
    tri = saved["dimensions"]["triage"]
    attempts = tri["items"]["triage/stufe_1"]["attempts"]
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
    a = tools["items"]["tools/stufe_2"]["attempts"][0]          # list the orders, the full day refused, then moved
    assert a["requests"] == 4 and len(a["calls"]) == 3 and "nicht genug Platz" in json.dumps(
        a["calls"][1]["result"], ensure_ascii=False)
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
        if item.id == "code/stufe_1" and seed == 2:
            return json.dumps({"code": "function rechnung(p) { while (true) {} }"})
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=FakeServer(spoil), only=["code"])
    code = r["dimensions"]["code"]
    assert code["items"]["code/stufe_1"]["passed"] == 4 and code["score"] == code["max"] - 0.2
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
            if calls[0] > 4:
                return 0, {"error": {"message": "connection refused"}}
        return srv(url, body, headers, timeout)
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=dies, only=["triage"], parallel=1)
    assert "connection refused" in r["error"] and calls[0] <= 4 + runner.GIVE_UP_AFTER_LATER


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
    attempts = r["dimensions"]["triage"]["items"]["triage/stufe_1"]["attempts"]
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
                if not it.schema or it.told:        # a hand-written case explains its fields in its own text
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
    kept = r["dimensions"]["triage"]["items"]["triage/stufe_1"]["prompt"]["system"]
    assert kept == next(b for b in bodies if "Posteingang" in b["messages"][0]["content"])["messages"][0]["content"]
    assert r["prompt_style"] == "describe"


def test_the_example_style_adds_an_invented_answer_and_counts_when_it_is_copied(tmp_path):
    from ai_serve_benchmark import fields
    from ai_serve_benchmark.dimensions import ALL, triage
    # the example fits the schema and is never the expected answer of any item
    for seed in (1, 2, 3):
        for dim in ALL:
            for it in dim.build(W.World(seed)):
                if it.schema and not it.told:       # hand-written cases have no example style
                    ex = fields.example(it.dimension, it.schema)
                    assert I.schema_error(it.schema, ex) is None, (it.id, I.schema_error(it.schema, ex))
                    assert not I.check(it, json.dumps(ex))["passed"], it.id
                    assert fields.copied(it.dimension, it.schema, it.expected, it.expected) == [], it.id
    lifted = json.dumps(fields.example("triage", triage.SCHEMA))
    srv = FakeServer(spoil=lambda item, seed: lifted if item.id == "triage/stufe_1" and seed <= 2 else None)
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["triage"], style="examples")
    bodies = [b for _, b in srv.requests if b and b.get("response_format")]
    assert all("Beispiel für eine Antwort (die Werte sind erfunden)" in b["messages"][0]["content"] for b in bodies)
    tri = r["dimensions"]["triage"]
    assert tri["reliability"]["copied_example"] == 2 and r["prompt_style"] == "examples" and "-examples" in r["file"]
    marked = [a for a in tri["items"]["triage/stufe_1"]["attempts"] if a.get("copied_example")]
    assert len(marked) == 2 and marked[0]["copied_example"] == ["bestellnummer"]        # not the enum fields
    plain = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["triage"])
    assert plain["dimensions"]["triage"]["reliability"]["copied_example"] == 0
    with pytest.raises(ValueError):
        runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, style="guess")


def test_an_answer_gets_the_same_room_with_and_without_thinking_and_the_context_to_hold_it(tmp_path):
    """Thoughts count against max_tokens, and a short limit cuts long answers without thinking too. So the limit
    is the same for both, and the model is asked for a context in which every slot holds a prompt plus it."""
    assert runner.MAX_TOKENS[False] == runner.MAX_TOKENS[True] >= 16384
    for thinking in (False, True):
        srv, bodies = FakeServer(), []

        def spy(url, body, headers, timeout):
            if body is not None:
                bodies.append(body)
            return srv(url, body, headers, timeout)
        r = runner.run("http://x", "m", thinking=thinking, quick=True, out_dir=tmp_path, transport=spy,
                       only=["triage"])
        assert r["max_tokens"] == runner.MAX_TOKENS[thinking] and bodies
        for b in bodies:
            assert b["max_tokens"] == runner.MAX_TOKENS[thinking]
            assert b["ctx_size"] / b["parallel"] >= runner.MAX_TOKENS[thinking] + 4000


def test_a_chosen_card_goes_out_with_every_request_and_into_the_result(tmp_path):
    import inspect
    from ai_serve_benchmark import runner as R
    src = inspect.getsource(R.run)
    assert 'common["gpu_id"]' in src and '"gpu_asked": gpu' in src
    assert inspect.signature(R.run).parameters["gpu"].default is None


def test_another_token_limit_goes_out_with_the_context_for_it_and_into_the_result(tmp_path):
    import inspect
    from ai_serve_benchmark import runner as R
    src = inspect.getsource(R.run)
    assert "max_tokens or MAX_TOKENS[thinking]" in src 
    assert inspect.signature(R.run).parameters["max_tokens"].default is None


class GemmaText(FakeServer):
    """Writes every tool call as Gemma 4 E4B does: in the text, without the opening token."""

    def __call__(self, url, body, headers, timeout):
        status, answer = super().__call__(url, body, headers, timeout)
        msg = ((answer.get("choices") or [{}])[0]).get("message") or {}
        if msg.get("tool_calls"):
            fn = msg.pop("tool_calls")[0]["function"]
            args = ",".join(f'{k}:<|"|>{v}<|"|>' if isinstance(v, str) else f"{k}:{json.dumps(v)}"
                            for k, v in json.loads(fn["arguments"]).items())
            msg["content"] = f"{fn['name']}{{{args}}}"
        return status, answer


def test_a_lenient_harness_reads_calls_the_server_left_in_the_text(tmp_path):
    strict = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=GemmaText(), only=["tools"])
    assert strict["lenient_tool_calls"] is False
    assert strict["dimensions"]["tools"]["score"] < strict["dimensions"]["tools"]["max"]
    lenient = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=GemmaText(), only=["tools"],
                         lenient_tool_calls=True)
    tools = lenient["dimensions"]["tools"]
    assert lenient["lenient_tool_calls"] is True and tools["score"] == tools["max"]
    a = tools["items"]["tools/stufe_2"]["attempts"][0]
    assert a["read_leniently"] == 3 and len(a["calls"]) == 3


def test_the_answer_form_comes_with_the_closing_question(tmp_path):
    srv = FakeServer()
    runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=srv, only=["tables_tools"])
    working = [b for b in chats(srv, tools=True) if "tools" in b]
    closing = [b for b in chats(srv, tools=True) if "response_format" in b]
    assert working and closing
    assert all("genau diesen Feldern" not in b["messages"][0]["content"] for b in working)
    assert all(b["messages"][-1]["role"] == "user" and "genau diesen Feldern" in b["messages"][-1]["content"]
               for b in closing)


def test_a_dropped_connection_is_tried_again_not_a_crash(monkeypatch):
    """2026-12-07: a run against a rented machine through an SSH tunnel crashed when the tunnel dropped
    (RemoteDisconnected was not caught). A connection that breaks is tried again a few times; if it stays broken,
    the request is an error (status 0) -- never an exception out of the run."""
    import http.server
    import threading
    seen = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            seen.append(1)
            if len(seen) < 3:                       # the first two: the line drops without an answer
                self.close_connection = True
                self.wfile.flush()
                self.connection.shutdown(2)
                return
            out = b'{"ok": true}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(runner, "CONNECT_WAIT_S", 0.05)
    url = f"http://127.0.0.1:{srv.server_address[1]}/v1/chat/completions"
    assert runner.http(url, {"x": 1}, {}, 5) == (200, {"ok": True}) and len(seen) == 3
    srv.shutdown()
    srv.server_close()
    status, answer = runner.http(url, {"x": 1}, {}, 5)          # nobody there any more
    assert status == 0 and "error" in answer


def test_an_answer_that_is_a_page_or_a_program_has_room_for_thinking(tmp_path):
    """2026-12-07: with thinking, 21 of 45 web page answers of Qwen4 were cut at 8192 tokens (median 7832): the
    thoughts left no room for the page. The dimensions whose answer is a whole page or program get 16384 -- with
    and without thinking alike, so the two runs still differ only in the thinking -- and each slot's context holds
    the prompt besides. The result file says each dimension's limit."""
    from ai_serve_benchmark import sandbox
    if sandbox.available():         # the answers are pages and programs: they run in the sandbox (Playwright)
        pytest.skip(sandbox.available())
    from ai_serve_benchmark.dimensions import code, java, webpage
    assert webpage.MAX_TOKENS == java.MAX_TOKENS == code.MAX_TOKENS == 16384
    for thinking in (False, True):
        srv = FakeServer()
        r = runner.run("http://x", "m.gguf", quick=True, thinking=thinking, out_dir=tmp_path, transport=srv,
                       only=["triage", "webpage"], parallel=2)
        asked = {b["messages"][0]["content"][:30]: (b["max_tokens"], b["ctx_size"]) for b in chats(srv)}
        page = next(v for k, v in asked.items() if "Webshop" in k)
        mail = next(v for k, v in asked.items() if "Webshop" not in k)
        assert page[0] == 16384 and page[1] >= 2 * (16384 + 8000)
        assert mail[0] == runner.MAX_TOKENS[thinking]
        assert r["dimensions"]["webpage"]["max_tokens"] == 16384 and r["dimensions"]["triage"]["max_tokens"] == runner.MAX_TOKENS[thinking]


def test_a_model_with_levels_instead_of_a_switch_gets_the_level_of_the_run(tmp_path):
    # gpt-oss reads reasoning_effort (low/medium/high) and ignores enable_thinking
    srv = FakeServer()
    r = runner.run("http://x", "gpt-oss.gguf", quick=True, thinking=True, out_dir=tmp_path, transport=srv,
                   only=["extraction"], effort="high")
    assert all(b["chat_template_kwargs"] == {"enable_thinking": True, "reasoning_effort": "high"} for b in chats(srv))
    assert r["reasoning_effort"] == "high"


def test_a_tool_call_the_server_cannot_read_fails_that_run_and_the_benchmark_goes_on(tmp_path):
    # llama.cpp answers 500 when a model's tool call arguments are no JSON (Prelude, 2026-12-08): the model's fault
    inner = FakeServer()

    def srv(url, body, headers, timeout):
        if body and "tools" in body:
            return 500, {"error": {"message": "Failed to parse tool call arguments as JSON: [json.exception.parse_error.101]"}}
        return inner(url, body, headers, timeout)
    r = runner.run("http://x", "m.gguf", quick=True, out_dir=tmp_path, transport=srv, only=["tools", "triage"])
    assert "error" not in r and "triage" in r["dimensions"]
    a = next(iter(r["dimensions"]["tools"]["items"].values()))["attempts"][0]
    assert a["passed"] is False and "error" not in a and "Failed to parse" in a["unreadable_tool_call"]
    for words in runner.UNREADABLE_CALL:            # gpt-oss: "The model produced output that does not match ..."
        assert words in "Failed to parse tool call arguments / The model produced output that does not match the expected parser"


def test_the_quick_test_takes_one_case_a_level_and_keeps_every_run(tmp_path):
    # owner 2026-12-08: the spread over runs matters -- fewer cases, not fewer runs
    inner = FakeServer()

    def srv(url, body, headers, timeout):       # any answer will do: what is counted is cases and runs
        if body and "messages" in body:
            return 200, {"choices": [{"message": {"role": "assistant", "content": "{}"}, "finish_reason": "stop"}],
                         "usage": {"completion_tokens": 3}}
        return inner(url, body, headers, timeout)
    r = runner.run("http://x", "m.gguf", out_dir=tmp_path, transport=srv, only=["documents"], per_level=1,
                   hand_written=True)
    items = r["dimensions"]["documents"]["items"].values()
    assert sorted(it["level"] for it in items) == [1, 2, 3] and r["per_level"] == 1
    assert all(len(it["attempts"]) == 5 for it in items)


def test_targeted_thinking_thinks_only_where_it_helps_and_says_so_per_task(tmp_path):
    seen = []
    inner = FakeServer()

    def srv(url, body, headers, timeout):
        if body and "messages" in body:
            seen.append((body["messages"][0]["content"][:40], body["chat_template_kwargs"]["enable_thinking"]))
            return 200, {"choices": [{"message": {"role": "assistant", "content": "{}"}, "finish_reason": "stop"}],
                         "usage": {"completion_tokens": 3}}
        return inner(url, body, headers, timeout)
    r = runner.run("http://x", "m.gguf", out_dir=tmp_path, transport=srv, only=["tables", "extraction"], per_level=1,
                   hand_written=True, think_dims=runner.THINK_HELPS)
    assert r["dimensions"]["tables"]["thinking"] is True and r["dimensions"]["extraction"]["thinking"] is False
    assert {t for _, t in seen} == {True, False} and r["think_dims"] == sorted(runner.THINK_HELPS)
    assert list(tmp_path.glob("*-targeted-quick1.json"))


def test_targeted_thinking_gives_a_model_with_levels_its_high_level_only_where_it_thinks(tmp_path):
    seen = {}
    inner = FakeServer()

    def srv(url, body, headers, timeout):
        if body and "messages" in body:
            k = body["chat_template_kwargs"]
            seen[k["enable_thinking"]] = k.get("reasoning_effort")
            return 200, {"choices": [{"message": {"role": "assistant", "content": "{}"}, "finish_reason": "stop"}],
                         "usage": {"completion_tokens": 3}}
        return inner(url, body, headers, timeout)
    runner.run("http://x", "gpt-oss.gguf", out_dir=tmp_path, transport=srv, only=["tables", "extraction"], per_level=1,
               hand_written=True, think_dims=runner.THINK_HELPS, effort="low", effort_on="high")
    assert seen == {True: "high", False: "low"}


def test_the_quick_test_takes_the_fixed_representative_case_of_each_level():
    from ai_serve_benchmark import cases
    chosen = runner.quick_cases()
    assert chosen["injection"][0] != "leicht-fusszeile"          # not simply the first one
    by_id = {d.ID: d for d in ALL}
    for dim, names in chosen.items():               # the cases as the runner builds them
        built = cases.load(dim) if cases.has(dim) else by_id[dim].build(W.World(1))
        have = {it.id.split("/", 1)[1]: it.level for it in built}
        want = [2] if dim == "game" else [1, 2, 3]                    # the game: one (the jump-and-run) is enough
        assert [have[n] for n in names] == want, dim                  # one existing case per level, in order


def test_a_task_whose_answers_are_checked_apart_checks_them_side_by_side(tmp_path, monkeypatch):
    from ai_serve_benchmark import sandbox
    if sandbox.available():         # the answers are pages and programs: they run in the sandbox (Playwright)
        pytest.skip(sandbox.available())
    # the game: each answer is played in a process of its own, so the five of a case are played at once
    import threading
    import time as _t
    from ai_serve_benchmark.dimensions import game
    at_once, now = [0], [0]
    lock = threading.Lock()

    def play(html, meta, names, deadline_s=0):
        with lock:
            now[0] += 1
            at_once[0] = max(at_once[0], now[0])
        _t.sleep(0.3)
        with lock:
            now[0] -= 1
        return [{"check": n, "ok": True} for n in names]
    monkeypatch.setattr(game, "play_isolated", play)
    inner = FakeServer()

    def srv(url, body, headers, timeout):
        if body and "messages" in body:
            return 200, {"choices": [{"message": {"role": "assistant", "content": "```html\\n<p>x</p>\\n```"},
                                      "finish_reason": "stop"}], "usage": {"completion_tokens": 3}}
        return inner(url, body, headers, timeout)
    r = runner.run("http://x", "m.gguf", out_dir=tmp_path, transport=srv, only=["game"], per_level=1, hand_written=True)
    assert at_once[0] >= 4 and all(a["passed"] for it in r["dimensions"]["game"]["items"].values() for a in it["attempts"])


def test_the_quick_test_runs_the_compared_tasks_unless_told_otherwise():
    # the results pages compare these 17; judging, the old anonymising and the side variants of the tool tasks
    # (fast, plain, shown, long) are run only when named
    from ai_serve_benchmark import dimensions
    ids = {d.ID for d in dimensions.ALL}
    assert set(runner.COMPARED) <= ids and len(runner.COMPARED) == 17
    assert not {"judging", "privacy", "tables_tools_fast", "privacy_tools_long"} & set(runner.COMPARED)
    assert runner.quick_test_tasks([]) == list(runner.COMPARED)
    assert runner.quick_test_tasks(["java"]) == ["java"]


def test_the_mini_test_is_the_quick_test_with_two_runs_a_case(tmp_path):
    # owner 2026-12-10: for new models that take hours (Prelude); 27 quick tests showed two runs a case keep the
    # overall rating within 2 points on average (6 at most) and the order of the models almost unchanged
    inner = FakeServer()

    def srv(url, body, headers, timeout):
        if body and "messages" in body:
            return 200, {"choices": [{"message": {"role": "assistant", "content": "{}"}, "finish_reason": "stop"}],
                         "usage": {"completion_tokens": 3}}
        return inner(url, body, headers, timeout)
    r = runner.run("http://x", "m.gguf", out_dir=tmp_path, transport=srv, only=["documents"], per_level=1,
                   hand_written=True, mini=runner.MINI_RUNS)
    items = r["dimensions"]["documents"]["items"].values()
    assert runner.MINI_RUNS == 2 and r["mini"] == 2 and r["per_level"] == 1
    assert sorted(it["level"] for it in items) == [1, 2, 3] and all(len(it["attempts"]) == 2 for it in items)
    assert list(tmp_path.glob("*-quick1-mini2.json"))


def test_a_run_is_saved_after_every_task_and_an_interruption_keeps_what_is_done(tmp_path):
    # owner 2026-12-10: a run of hours (Prelude) must not be lost when stopped -- the file is written after every
    # finished task, marked partial until the end; an interruption saves what is done before it goes
    inner = FakeServer()
    seen = {"documents": 0}

    def srv(url, body, headers, timeout):
        if body and "messages" in body:
            text = json.dumps(body["messages"], ensure_ascii=False)
            if "Tabelle" in text or "tables" in text:          # the second task: the run is stopped there
                files = list(tmp_path.glob("*.json"))
                assert len(files) == 1
                saved = json.loads(files[0].read_text(encoding="utf-8"))
                assert saved["partial"] is True and list(saved["dimensions"]) == ["documents"]
                raise KeyboardInterrupt
            return 200, {"choices": [{"message": {"role": "assistant", "content": "{}"}, "finish_reason": "stop"}],
                         "usage": {"completion_tokens": 3}}
        return inner(url, body, headers, timeout)
    with pytest.raises(KeyboardInterrupt):
        runner.run("http://x", "m.gguf", out_dir=tmp_path, transport=srv, only=["documents", "tables"], per_level=1,
                   hand_written=True, parallel=1)
    saved = json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8"))
    assert list(saved["dimensions"]) == ["documents"] and saved["partial"] is True and saved["incomplete"] is True
    assert "stopped" in saved["error"]


def test_quick_test_keeps_an_explicit_thinking_choice(monkeypatch, tmp_path):
    from ai_serve_benchmark import __main__ as cli
    seen = []
    def fake_run(base_url, model, thinking, *args, **kw):
        seen.append((thinking, kw["think_dims"]))
        return {"file": "x"}
    monkeypatch.setattr(runner, "run", fake_run)
    monkeypatch.setattr(cli, "_report", lambda r: "")
    for flags, want in ((["--thinking", "on"], (True, None)), ([], (False, runner.THINK_HELPS))):
        seen.clear()
        cli.main(["run", "--schnelltest", "--model", "m", "--out", str(tmp_path)] + flags)
        assert seen == [want]
    seen.clear()
    cli.main(["run", "--model", "m", "--out", str(tmp_path)])
    assert seen == [(False, None)]
