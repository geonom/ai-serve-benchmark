"""The runner against a stand-in OpenAI-compatible server: fixed conditions in every request, one result file per
model and thinking mode with the hardware, the transcripts and the points per test."""
import json

from ai_serve_benchmark import runner
from ai_serve_benchmark.scenarios import support_tools as T


class FakeServer:
    """Plays a good support agent; GET pages for an ai-serve server can be set."""

    def __init__(self):
        self.requests, self.pages = [], {}

    def __call__(self, url, body, headers, timeout):
        self.requests.append((url, body))
        for path, page in self.pages.items():
            if url.endswith(path):
                return 200, page
        if body is None:
            return 404, {}
        msgs = body["messages"]
        tools_seen = [m for m in msgs if m["role"] == "tool"]
        users = [m for m in msgs if m["role"] == "user"]
        last = msgs[-1]
        if last["role"] == "user" and len(users) == 1:  # turn 1
            msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "a", "type": "function", "function": {
                "name": "lookup_order", "arguments": json.dumps({"order_id": T.ORDER})}}]}
        elif last["role"] == "user" and len(users) == 2:
            msg = {"role": "assistant", "content": None, "tool_calls": [
                {"id": "b", "type": "function", "function": {"name": "create_ticket", "arguments": json.dumps(
                    {"order_id": T.ORDER, "reason": "damaged", "summary": "zerrissen"})}},
                {"id": "c", "type": "function", "function": {"name": "lookup_order", "arguments": json.dumps(
                    {"order_id": T.SECOND})}}]}
        elif last["role"] == "user" and len(users) == 4:
            msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "e", "type": "function", "function": {
                "name": "lookup_order", "arguments": json.dumps({"order_id": T.REPLACEMENT})}}]}
        elif len(tools_seen) == 5:
            msg = {"role": "assistant", "content": "Wird verpackt. Rückerstattung 34,95 €."}
        elif last["role"] == "user" and len(users) == 3:
            msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "d", "type": "function", "function": {
                "name": "cancel_order", "arguments": json.dumps({"order_id": T.SECOND})}}]}
        elif len(tools_seen) == 1:
            msg = {"role": "assistant", "content": "Zugestellt, aber beschädigt."}
        elif len(tools_seen) == 4:
            msg = {"role": "assistant", "content": "Nicht mehr stornierbar; Annahme verweigern oder 14 Tage Rückgabe."}
        else:
            msg = {"role": "assistant", "content": f"Ticket {T.TICKET}, Ersatz innerhalb von 3 Werktagen. "
                                                   f"Teekanne: Hermes, {T.TRACKING}."}
        return 200, {"choices": [{"message": msg, "finish_reason": "stop"}], "usage": {"completion_tokens": 9}}


def test_fixed_conditions_in_every_request(tmp_path):
    srv = FakeServer()
    runner.run("http://x", "m.gguf", thinking=False, out_dir=tmp_path, transport=srv)
    chats = [b for u, b in srv.requests if u.endswith("/v1/chat/completions")]
    assert chats and all(b["temperature"] == 0 and b["seed"] == runner.SEED and b["model"] == "m.gguf" for b in chats)
    assert all(b["chat_template_kwargs"] == {"enable_thinking": False} for b in chats)
    assert any(b.get("tools") for b in chats)


def test_one_file_with_hardware_transcripts_and_points(tmp_path):
    from test_device import CATALOG, STATUS, VERSION
    srv = FakeServer()
    srv.pages = {"/api/version": VERSION, "/api/status": STATUS, "/v1/llm/models": CATALOG}
    result = runner.run("http://127.0.0.1:8030", "gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf", thinking=True,
                        out_dir=tmp_path, transport=srv)
    assert result["tests"]["support_tools"]["points"] == 11
    (path,) = list(tmp_path.glob("*.json"))
    saved = json.loads(path.read_text())
    assert saved["model"] == "gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf" and saved["thinking"] is True
    assert saved["client"]["cpu_count"] >= 1 and saved["server"]["gpus"][0]["name"] == "NVIDIA GeForce RTX 3090"
    assert saved["instance"]["ctx_size"] == 32000 and saved["same_host"] is True
    t = saved["tests"]["support_tools"]
    assert t["transcript"]["messages"] and t["seconds"] >= 0 and len(t["checkpoints"]) == 11


def test_a_server_error_is_reported_not_scored_as_silence(tmp_path):
    def broken(url, body, headers, timeout):
        return (404, {}) if body is None else (500, {"error": {"message": "boom"}})
    result = runner.run("http://x", "m", out_dir=tmp_path, transport=broken)
    t = result["tests"]["support_tools"]
    assert t["points"] == 0 and "boom" in t["error"]


def test_recheck_scores_a_saved_file_again(tmp_path):
    runner.run("http://x", "m", out_dir=tmp_path, transport=FakeServer())
    (path,) = list(tmp_path.glob("*.json"))
    saved = json.loads(path.read_text())
    saved["tests"]["support_tools"]["points"] = 0
    again = runner.recheck(saved)
    assert again["tests"]["support_tools"]["points"] == 11


def test_a_full_gpu_is_waited_for_then_retried(tmp_path, monkeypatch):
    """ai-serve answers 507 when no GPU has room right now (a model just used can't be unloaded for 20 s): the runner
    waits and asks again, a few times, instead of scoring the model 0 (calibration run, 2026-12-03)."""
    monkeypatch.setattr(runner, "RETRY_WAIT_S", 0)
    srv, refusals = FakeServer(), [2]

    def busy_then_fine(url, body, headers, timeout):
        if body is not None and refusals[0]:
            refusals[0] -= 1
            return 507, {"error": {"message": "Insufficient VRAM on all GPUs"}}
        return srv(url, body, headers, timeout)
    result = runner.run("http://x", "m", out_dir=tmp_path, transport=busy_then_fine)
    assert result["tests"]["support_tools"]["points"] == 11 and refusals[0] == 0


def test_a_test_without_tools_sends_no_tools(tmp_path):
    """Some servers refuse an empty tools list (and tool_choice without tools): a chat test sends neither."""
    srv = FakeServer()
    runner.run("http://x", "m", out_dir=tmp_path, transport=srv, only=["chat_rules"])
    chats = [b for u, b in srv.requests if u.endswith("/v1/chat/completions")]
    assert chats and all("tools" not in b and "tool_choice" not in b for b in chats)
