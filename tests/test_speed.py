"""Speed by filled context: what is sent, what is kept, and the page made of it."""
import json

from ai_serve_benchmark import charts, site, speed


def _server(sent, limit=40000, refuse_above=None):
    def transport(url, body, headers, timeout):
        if url.endswith("/api/version"):
            return 200, {"version": 1, "gpus": [{"index": 0, "name": "NVIDIA GeForce RTX 3090", "total": 24576}]}
        if url.endswith("/v1/llm/models"):
            return 200, {"models": [{"id": "m.gguf", "context_length": limit, "quant": "Q4"}]}
        if url.endswith("/api/status"):
            return 200, {"instances": [{"model": "/x/m.gguf", "gpu_ids": [0], "ctx_size": 31200, "parallel": 1}]}
        if url.endswith("/api/gpu/consumers"):
            return 200, {"gpus": [{"index": 0, "consumers": [{"label": "m.gguf", "mb": 5000 + len(sent) * 100},
                                                             {"label": "other.gguf", "mb": 9000}]},
                                  {"index": 1, "consumers": [{"label": "m.gguf", "mb": 700}]}]}
        sent.append(body)
        tokens = len(body["messages"][0]["content"]) // 4
        if refuse_above and tokens > refuse_above:
            return 400, {"error": {"message": "the request exceeds the available context size"}}
        return 200, {"choices": [{"message": {"role": "assistant", "content": "…"}, "finish_reason": "length"}],
                     "usage": {"prompt_tokens": tokens, "completion_tokens": 200},
                     "timings": {"prompt_n": tokens, "prompt_ms": tokens / 2.0, "prompt_per_second": 2000.0,
                                 "predicted_n": 200, "predicted_per_second": 50.0 - tokens / 1000}}
    return transport


def test_every_request_is_new_text_uncached_alone_and_without_thinking(tmp_path):
    sent = []
    r = speed.measure("http://x", "m.gguf", tmp_path, fills=(500, 2000), repeats=2, gpu="1", transport=_server(sent))
    assert len(sent) == 4
    assert len({b["messages"][0]["content"].splitlines()[0] for b in sent}) == 4       # no shared beginning
    for b in sent:
        assert b["cache_prompt"] is False and b["parallel"] == 1 and b["gpu_id"] == 1
        assert b["chat_template_kwargs"] == {"enable_thinking": False} and b["max_tokens"] == speed.WRITE
    assert [b["ctx_size"] for b in sent] == [500 + speed.ROOM] * 2 + [2000 + speed.ROOM] * 2
    assert r["gpu_asked"] == "1" and r["instance"]["gpu_ids"] == [0]


def test_the_size_kept_is_what_the_server_counted_and_the_aim_is_corrected(tmp_path):
    sent = []
    r = speed.measure("http://x", "m.gguf", tmp_path, fills=(2000,), repeats=3, transport=_server(sent))
    p = r["points"][0]
    assert p["aimed"] == 2000 and len(p["runs"]) == 3
    assert abs(p["runs"][0]["prompt_tokens"] - 1500) < 100         # first guess: 3 characters a token
    assert abs(p["runs"][2]["prompt_tokens"] - 2000) < 60          # then by what the server counted
    assert p["read_tps"] == 2000.0 and p["wait_s"] is not None and 47 < p["write_tps"] < 49
    saved = json.loads(open(r["file"], encoding="utf-8").read())
    assert saved["kind"] == "speed" and saved["points"][0]["runs"][0]["written"] == 200


def test_sizes_beyond_the_models_context_are_left_out_and_a_refusal_is_recorded(tmp_path):
    sent = []
    r = speed.measure("http://x", "m.gguf", tmp_path, fills=(500, 8000, 30000), repeats=1,
                      transport=_server(sent, limit=10000, refuse_above=4000))
    assert [p["aimed"] for p in r["points"]] == [500, 8000]         # 30000 does not fit 10000
    assert r["points"][1]["prompt_tokens"] is None and "context" in r["points"][1]["runs"][0]["error"]


def test_the_newest_file_per_model_and_cards_makes_a_page_with_the_card_named(tmp_path):
    for gpu in (0, 0):
        speed.measure("http://x", "m.gguf", tmp_path / "speed", fills=(500, 2000), repeats=1, transport=_server([]))
    speeds = speed.load(tmp_path)
    assert len(speeds) == 1
    out = site.build([], tmp_path / "site", speeds)
    page = (out / "speed.html").read_text(encoding="utf-8")
    assert "RTX 3090" in page and "Reading (prefill)" in page and "Writing (generation)" in page
    assert page.count("<polyline") == 4 and "Memory by context" in page and "speed.html" in (out / "index.html").read_text(encoding="utf-8")


def test_lines_name_every_line_and_start_at_zero():
    svg = charts.lines([("a", [(500, 10), (8000, 5)]), ("b", [(500, 9.5), (8000, 5.2)])], "prompt tokens", "t/s")
    assert svg.count("<polyline") == 2 and ">a<" in svg and ">b<" in svg and ">0<" in svg and "8.0k" in svg
    assert charts.lines([("a", [])], "x", "y") == ""


def test_every_size_gets_a_context_of_its_own_and_the_default_reaches_128k(tmp_path):
    assert speed.FILLS[-3:] == (64000, 92000, 128000)
    sent = []
    r = speed.measure("http://x", "m.gguf", tmp_path, fills=(500, 8000, 64000, 128000), repeats=1,
                      transport=_server(sent, limit=131072))
    assert [b["ctx_size"] for b in sent] == [f + speed.ROOM for f in (500, 8000, 64000, 128000)]
    assert [p["ctx_size"] for p in r["points"]] == [b["ctx_size"] for b in sent]
    r = speed.measure("http://x", "m.gguf", tmp_path, repeats=1, transport=_server([], limit=65536))
    assert [p["aimed"] for p in r["points"]][-1] == 64000          # 92k and 128k do not fit this model


def test_the_memory_the_model_takes_is_kept_per_size(tmp_path):
    sent = []
    r = speed.measure("http://x", "m.gguf", tmp_path, fills=(500, 8000), repeats=1, transport=_server(sent))
    assert [p["vram_mb"] for p in r["points"]] == [5800, 5900]             # this model's share on both cards
    assert r["points"][0]["vram_by_gpu"] == {"0": 5100, "1": 700} and "ram_mb" not in r["points"][0]
    other = lambda url, body, headers, timeout: (404, {}) if body is None else _server([])(url, body, headers, timeout)
    r = speed.measure("http://x", "m.gguf", tmp_path, fills=(500,), repeats=1, transport=other)
    assert "vram_mb" not in r["points"][0] and r["points"][0]["read_tps"] == 2000.0     # another server: no memory


def test_client_timing_streams_and_times_the_answer_here(tmp_path):
    """Ollama and LM Studio send no timings: the answer is streamed and timed here. A llama-server's own figures
    are kept beside them."""
    sent = []
    base = _server([])

    def transport(url, body, headers, timeout):
        if "/v1/chat/completions" not in url:
            return base(url, body, headers, timeout)
        sent.append(body)
        tokens = len(body["messages"][0]["content"]) // 4
        # 2 s until the first token, 4 s more for the other 199
        return 200, {"stream": {"first_s": 2.0, "total_s": 6.0, "chunks": 200},
                     "usage": {"prompt_tokens": tokens, "completion_tokens": 200},
                     "timings": {"prompt_n": tokens, "prompt_per_second": 2100.0, "predicted_per_second": 51.0}}
    r = speed.measure("http://x", "m.gguf", tmp_path, fills=(2000,), repeats=1, transport=transport,
                      client_timing=True)
    assert sent[0]["stream"] is True and sent[0]["stream_options"] == {"include_usage": True}
    run = r["points"][0]["runs"][0]
    assert r["timed"] == "client" and run["timed"] == "client"
    assert run["read_tps"] == round(run["prompt_tokens"] / 2.0, 2) and run["wait_s"] == 2.0
    assert run["write_tps"] == round(199 / 4.0, 2)
    assert run["server_read_tps"] == 2100.0 and run["server_write_tps"] == 51.0


def test_client_timing_without_usage_counts_the_chunks():
    run = speed.reading({"stream": {"first_s": 1.0, "total_s": 3.0, "chunks": 101}, "usage": {}, "timings": {}}, True)
    assert run["written"] == 101 and run["write_tps"] == 50.0 and run["read_tps"] is None


def test_stream_http_reads_a_real_stream():
    """A real loopback server sending OpenAI-style events, a reasoning chunk first."""
    import http.server
    import threading

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for ev in ({"choices": [{"delta": {"role": "assistant"}}]},
                       {"choices": [{"delta": {"reasoning_content": "hm"}}]},
                       {"choices": [{"delta": {"content": "Hallo"}}]},
                       {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 2}}):
                self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\n\n")
            self.wfile.write(b"data: [DONE]\n\n")

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        status, a = speed.stream_http(f"http://127.0.0.1:{srv.server_port}/v1/chat/completions", {"x": 1}, {}, 10)
    finally:
        srv.shutdown()
    assert status == 200 and a["stream"]["chunks"] == 2 and a["stream"]["first_s"] is not None
    assert a["usage"]["prompt_tokens"] == 12
