"""Comparing ways to the same fix: asked directly, or through a harness working in the agent box."""
import http.server
import json
import threading

import pytest

from ai_serve_benchmark import agentbox, harness, javabox
from ai_serve_benchmark import item as I
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import java

pytestmark = pytest.mark.skipif(bool(agentbox.available() or javabox.available()), reason="needs the boxes")


class _Model(http.server.BaseHTTPRequestHandler):
    """A stand-in model server: answers with the solution of the hard case it is shown -- except for the second,
    where it answers with a file that fixes nothing."""

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        shown = body["messages"][-1]["content"]
        hard = harness.hard_cases()
        reports = json.loads(shown)["MELDUNGEN.md"] if shown.startswith("{") else shown   # through the fake harness
        k = next(i for i, it in enumerate(hard) if it.user.split("Das wird gemeldet:", 1)[1].strip() in reports)
        text = hard[k].reference if k != 1 else "```java\n// Datei: Antwort.java\n" + java.changed(hard[k].user)["Antwort.java"] + "```"
        out = json.dumps({"choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
                          "usage": {"prompt_tokens": 1000, "completion_tokens": 200}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_GET(self):
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture()
def server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Model)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_the_task_is_a_folder_with_the_program_and_the_reports_of_the_fixed_hard_cases():
    hard = harness.hard_cases()
    assert len(hard) == 3 and all(it.level == 3 and it.id.startswith("java/schwer-") for it in hard)
    f = harness.folder(hard[0])
    assert {"Lager.java", "Bestellserver.java", "Shop.java", "MELDUNGEN.md"} <= set(f)
    assert f["MELDUNGEN.md"].startswith("# Was gemeldet wird") and "synchronized" not in f["MELDUNGEN.md"]
    assert "MELDUNGEN.md" in harness.ASK


def test_direct_and_a_harness_are_scored_by_the_same_hidden_tests(server, tmp_path):
    r = harness.compare(server, "m", ["direct", "fake", "missing"], tmp_path, runs=3,
                        extra={"fake": harness._fake, "missing": lambda model: None})
    assert r["ways"]["direct"]["passed"] == 2 and r["ways"]["fake"]["passed"] == 2      # run 2 gets a broken answer
    assert r["ways"]["missing"]["skipped"] == "not installed"
    a = r["ways"]["fake"]["attempts"][0]
    assert a["requests"] == 1 and a["exit"] == 0 and not a["timed_out"] and a["changed"]
    assert all(a["tests"]) and not r["ways"]["fake"]["attempts"][1]["passed"]
    # what each way cost: tokens of every answer, and how often a harness compacted its history
    assert a["tokens"] == {"prompt": 1000, "completion": 200, "cached": 0} and a["compactions"] == 0
    d = r["ways"]["direct"]["attempts"][0]
    assert d["tokens"] == {"prompt": 1000, "completion": 200, "cached": 0} and d["compactions"] == 0
    text = harness.report(r)
    assert "direct" in text and "solved 2/3" in text and "skipped" in text
    assert "1200 tokens" in text and "0.0 compactions" in text


def test_every_known_harness_gets_the_door_as_its_model_server():
    for name, make in harness.HARNESSES.items():
        spec = make("some-model.gguf")
        if spec is None:
            continue                                    # not installed here
        blob = json.dumps(spec)
        assert harness.DOOR in blob and "8030/v1" in blob and "some-model.gguf" in blob, name
        assert all(k.startswith("/tool") for k in spec["tools"]), name
